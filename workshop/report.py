"""报告输出：一份 Markdown（带内嵌样式块）+ 一份同名单文件 HTML（双击即看）。

两个渲染器吃同一份数据结构，避免两边内容不一致。
"""
from __future__ import annotations

import html as htmllib
import time

from . import summarize

GROUP_ORDER = ["推荐装", "可选", "跳过"]
GROUP_STYLE = {
    "推荐装": ("#0f7b3f", "#e8f6ee"),
    "可选": ("#8a6100", "#fdf3dd"),
    "跳过": ("#8c2f2f", "#fbecec"),
}

VERDICT_DOC = """\
| 档位 | 判据（全部可核对） |
|---|---|
| 必装 | 订阅 ≥ 100,000；最后更新在 548 天内；不依赖别的前置模组；不要求 DLC |
| 可选 | 订阅 ≥ 20,000 且 548 天内更新（有前置或要 DLC 也落这档）；或订阅 ≥ 20,000 且三年内更新 |
| 看口味 | 订阅 < 20,000 或更新太久，数据不足以判断，看你自己想不想要 |
| 别装 | 被封禁/隐藏；或描述写明不兼容且两年未更新；或四年以上没更新 |
"""


def _fmt_subs(n) -> str:
    try:
        return f"{int(n):,}"
    except (TypeError, ValueError):
        return "0"


def _fmt_date(ts) -> str:
    if not ts:
        return "未知"
    return time.strftime("%Y-%m-%d", time.localtime(int(ts)))


def _esc(text) -> str:
    return htmllib.escape(str(text or ""), quote=True)


def grouped(rows: list) -> dict:
    buckets = {name: [] for name in GROUP_ORDER}
    for row in rows:
        buckets.setdefault(summarize.group_of(row["verdict"]), []).append(row)
    return buckets


def build_markdown(appid, game_name, rows, meta: dict) -> str:
    now = meta.get("generated_at") or time.strftime("%Y-%m-%d %H:%M")
    title = game_name or f"appid {appid}"
    buckets = grouped(rows)

    out = [
        "<style>",
        "body{font-family:'Segoe UI','Microsoft YaHei',sans-serif;line-height:1.6;}"
        "table{border-collapse:collapse;}td,th{border:1px solid #ddd;padding:4px 8px;}"
        "</style>",
        "",
        f"# {title} · 创意工坊速览（appid {appid}）",
        "",
        f"- 生成时间：{now}",
        f"- 取数来源：{meta.get('source_note', '未注明')}",
        f"- 候选范围：{meta.get('coverage_note', '未注明')}",
        "- 说明：标题与描述是**原文照抄**，中文只出现在「这是什么 / 改了哪部分 / 值不值得装」三行里；"
        "凡是中文标不出来的内容，一律保留原文并标 `[原文]`，不猜意思。",
        "",
        "## 怎么判「值不值得装」",
        "",
        VERDICT_DOC,
        "",
        "## 一眼看完",
        "",
        "| 订阅数 | 最后更新 | 标题 | 一句话它改了什么 | 结论 |",
        "|---|---|---|---|---|",
    ]
    for row in rows:
        out.append("| {subs} | {date} | {title} | {one} | **{verdict}** |".format(
            subs=_fmt_subs(row["subs"]),
            date=_fmt_date(row["updated"]),
            title=str(row["title"]).replace("|", "\\|"),
            one=str(row["oneline"]).replace("|", "\\|"),
            verdict=row["verdict"],
        ))

    for group in GROUP_ORDER:
        items = buckets.get(group, [])
        out += ["", f"## {group}（{len(items)} 个）", ""]
        if not items:
            out.append("_这一档没有模组。_")
            continue
        for row in items:
            out.append(f"### {row['title']} · {row['verdict']}")
            out.append("")
            out.append(f"- 订阅 **{_fmt_subs(row['subs'])}**（{row['subs_tier']}）"
                       f"｜最后更新 {_fmt_date(row['updated'])}（{row['fresh']}）")
            for line in row["lines"]:
                out.append(f"- {line}")
            out.append(f"- 追问详情：`{row['show_cmd']}`")
            out.append("")

    out += [
        "", "## 数据来源与缺口（照实写）", "",
        f"- {meta.get('source_note', '未注明')}",
        f"- {meta.get('coverage_note', '未注明')}",
    ]
    for note in meta.get("gaps") or []:
        out.append(f"- {note}")
    out.append("- 本工具不登录 Steam、不下载任何模组、不读写游戏目录。")
    return "\n".join(out) + "\n"


def build_html(appid, game_name, rows, meta: dict) -> str:
    now = meta.get("generated_at") or time.strftime("%Y-%m-%d %H:%M")
    title = game_name or f"appid {appid}"
    buckets = grouped(rows)

    def card(row):
        color, bg = GROUP_STYLE.get(row["verdict"], ("#333", "#f5f5f5"))
        lines = "".join(f"<li>{_esc(line)}</li>" for line in row["lines"])
        return f"""
    <article class="card" style="border-left-color:{color}">
      <header>
        <h3>{_esc(row['title'])}</h3>
        <span class="badge" style="color:{color};background:{bg}">{_esc(row['verdict'])}</span>
      </header>
      <p class="meta">订阅 {_fmt_subs(row['subs'])}（{_esc(row['subs_tier'])}） ·
         最后更新 {_fmt_date(row['updated'])}（{_esc(row['fresh'])}）</p>
      <ul>{lines}</ul>
      <code class="cmd">{_esc(row['show_cmd'])}</code>
    </article>"""

    sections = []
    for group in GROUP_ORDER:
        items = buckets.get(group, [])
        color = GROUP_STYLE[group][0]
        body = "".join(card(r) for r in items) or "<p class='empty'>这一档没有模组。</p>"
        sections.append(f"<section><h2 style='color:{color}'>{group}（{len(items)} 个）</h2>{body}</section>")

    table_rows = "".join(
        "<tr><td>{}</td><td>{}</td><td>{}</td><td>{}</td><td><b>{}</b></td></tr>".format(
            _fmt_subs(r["subs"]), _fmt_date(r["updated"]), _esc(r["title"]),
            _esc(r["oneline"]), _esc(r["verdict"]))
        for r in rows)

    gaps = "".join(f"<li>{_esc(n)}</li>" for n in meta.get("gaps") or [])

    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>{_esc(title)} · 创意工坊速览</title>
<style>
  :root {{ color-scheme: light; }}
  body {{ margin:0; padding:24px 28px 60px; font:16px/1.65 'Segoe UI','Microsoft YaHei',sans-serif;
         background:#fafafa; color:#1c1c1c; }}
  h1 {{ font-size:26px; margin:0 0 6px; }}
  .sub {{ color:#666; margin:0 0 20px; }}
  table {{ border-collapse:collapse; width:100%; margin:12px 0 26px; background:#fff; }}
  th,td {{ border:1px solid #e3e3e3; padding:7px 10px; text-align:left; font-size:14px; }}
  th {{ background:#f2f2f2; }}
  section {{ margin:26px 0; }}
  h2 {{ font-size:20px; margin:22px 0 10px; }}
  .card {{ background:#fff; border:1px solid #e6e6e6; border-left:5px solid #999; border-radius:10px;
           padding:14px 18px; margin:12px 0; box-shadow:0 1px 2px rgba(0,0,0,.04); }}
  .card header {{ display:flex; align-items:baseline; gap:12px; }}
  .card h3 {{ font-size:17px; margin:0; }}
  .badge {{ font-size:12px; padding:2px 8px; border-radius:99px; white-space:nowrap; }}
  .meta {{ color:#666; font-size:13px; margin:6px 0; }}
  .card ul {{ margin:8px 0; padding-left:20px; }}
  .cmd {{ display:block; background:#f4f4f4; border:1px solid #e6e6e6; border-radius:6px;
          padding:6px 8px; font-size:13px; color:#333; overflow-x:auto; }}
  .empty {{ color:#888; }}
  footer {{ margin-top:34px; color:#555; font-size:14px; }}
  footer li {{ margin:4px 0; }}
</style></head>
<body>
  <h1>{_esc(title)} · 创意工坊速览</h1>
  <p class="sub">appid {appid} · 生成时间 {now}</p>
  <p class="sub">取数来源：{_esc(meta.get('source_note','未注明'))}<br>
     候选范围：{_esc(meta.get('coverage_note','未注明'))}</p>

  <h2>一眼看完</h2>
  <table><thead><tr><th>订阅数</th><th>最后更新</th><th>标题</th>
  <th>一句话它改了什么</th><th>结论</th></tr></thead><tbody>{table_rows}</tbody></table>

  {''.join(sections)}

  <footer>
    <h2>判据与缺口</h2>
    <p>必装：订阅 ≥ 100,000、548 天内更新、无前置、不要 DLC；可选：订阅 ≥ 20,000 且三年内更新；
       看口味：数据不足以判断；别装：被封禁、明确不兼容且两年未更新、或四年以上没更新。</p>
    <ul>{gaps}</ul>
    <p>本工具不登录 Steam、不下载任何模组、不读写游戏目录；标题与描述为原文照抄，中文不对内容做翻译猜测。</p>
  </footer>
</body></html>
"""
