"""纯函数层：把一次查询变成「能在小窗里直接显示的东西」+ 要复制的命令行。

和 Tk 完全解耦，所以离线测试能直接跑。渲染结果是一串 (文本, tag)，tag 由界面映射颜色。
"""
from __future__ import annotations

import time

from . import show_build
from .parse import extract_id

COLORS = {"必装": "#0f7b3f", "可选": "#8a6100", "看口味": "#5a5a8a", "别装": "#8c2f2f"}


def copy_command(pid) -> str:
    """「复制」按钮写进剪贴板的内容。"""
    return f"python -m workshop show {str(pid).strip()}"


def _fmt_date(ts) -> str:
    if not ts:
        return "未知"
    return time.strftime("%Y-%m-%d", time.localtime(int(ts)))


def _fmt_subs(subs) -> str:
    try:
        return f"{int(subs):,}"
    except (TypeError, ValueError):
        return "0"


def render_no_id(target="") -> list:
    head = (str(target or "").strip()[:60] or "（空）")
    return [
        ("没能从这串内容里认出工坊 ID。\n", "muted"),
        (f"粘的内容：{head}\n", "muted"),
        ("支持：1234567890 或整条 sharedfiles/filedetails/?id=... 链接", "muted"),
    ]


def render_error(msg) -> list:
    return [
        ("出错了：", "h1"),
        (str(msg) + "\n", "muted"),
        ("（网络没通也不会把窗口弄崩，重试即可）", "muted"),
    ]


def render_missing(pid) -> list:
    return [
        (f"物品 {pid} 什么都没取到\n", "h1"),
        ("接口没返回详情，页面也读不开 —— 可能已删除或作者设成了私有。", "muted"),
    ]


def render_result(rec: dict, info: dict, page=None, trans=None, source="") -> list:
    """小窗正文。

    - 有 trans（译文块）时：标题 →（剪贴板来源）→ 元信息 → 逐段中文 → ≤3 行结论 → 复制命令；
    - 没有 trans 时退回旧格式（三行摘要），保证离线/翻译失败时也有话说。
    """
    parts = [((info.get("title") or "(无标题)") + "\n", "h1")]
    if source == "clipboard":
        parts.append((f"已从剪贴板识别：{info.get('title') or '(无标题)'}\n", "clip"))
    parts.append((f"ID {rec.get('id','')}｜订阅 {_fmt_subs(info.get('subs'))}"
                  f"｜更新 {_fmt_date(info.get('updated'))}\n", "muted"))
    tags = rec.get("tags") or []
    if tags:
        parts.append(("标签：" + "、".join(tags[:8]) + "\n", "muted"))

    blocks = (trans or {}).get("blocks") or []
    verdict = info.get("verdict", "")
    if blocks:
        parts.append((f"\n中文翻译（{trans.get('model', '')}｜{len(blocks)} 段｜"
                      f"{show_build.translate_how(trans)}）\n", "muted"))
        for n, pair in enumerate(blocks, 1):
            parts.append((f"[{n}] {pair['zh']}\n", None))
        parts.append(("\n结论 ", "muted"))
        parts.append((f"{verdict}\n", verdict))
        reasons = info.get("reasons") or []
        if reasons:
            parts.append(("判据：" + "；".join(reasons[:4]) + "\n", "muted"))
    else:
        parts.append(("\n结论 ", "muted"))
        parts.append((f"{verdict}\n", verdict))
        parts.append(("\n", None))
        for line in info.get("lines") or []:
            parts.append((line.replace("**", "") + "\n", None))

    if info.get("incompatible"):
        parts.append(("\n不兼容提示（原文）：" + "；".join(info["incompatible"][:2]) + "\n",
                      "muted"))
    if info.get("required_ids"):
        parts.append((f"前置物品：{len(info['required_ids'])} 个"
                      f"（{', '.join(info['required_ids'][:4])}）\n", "muted"))
    parts.append(("\n" + copy_command(rec.get("id", "")) + "\n", "cmd"))
    return parts


def _from_show_build(target, source="", model=None) -> dict:
    """生产路径：抓 + 判 + 翻全交给 show_build，小窗和终端因此完全一致。"""
    pid = extract_id(str(target or ""))
    if not pid:
        return {"ok": False, "pid": None, "parts": render_no_id(target),
                "copy": None, "status": "没认出 ID"}
    try:
        result = show_build.collect(pid, model=model or translate_default_model())
    except Exception as exc:
        msg = str(exc) or exc.__class__.__name__
        return {"ok": False, "pid": pid, "parts": render_error(msg), "copy": copy_command(pid),
                "status": "失败，可重试"}
    if not result.get("ok"):
        return {"ok": False, "pid": pid, "parts": show_build.console_lines(result),
                "copy": copy_command(pid), "status": "没取到"}
    info = result.get("info") or {}
    return {"ok": True, "pid": pid,
            "parts": show_build.console_lines(result, source=source, with_command=True),
            "copy": copy_command(pid),
            "status": _status_for(info)}


def translate_default_model() -> str:
    from . import translate
    return translate.DEFAULT_MODEL


def _status_for(info) -> str:
    return f"{info.get('verdict', '')}｜订阅 {_fmt_subs(info.get('subs'))}"


def safe_lookup(target, fetch_details=None, fetch_page=None, analyze=None,
                translate_fn=None, source="", model=None) -> dict:
    """查一个 ID/链接，任何异常都变成可显示的文字。

    返回 {"ok", "pid", "parts", "copy", "status"}；ok=False 时 parts 里一定有话说。
    不传 fetchers = 生产路径（走 show_build，含中文翻译）；
    传了 fetchers = 离线/测试路径（只回三行摘要，可选再挂 translate_fn）。
    """
    if fetch_details is None and fetch_page is None and analyze is None:
        return _from_show_build(target, source=source, model=model)

    if fetch_details is None or fetch_page is None or analyze is None:
        from . import steam, summarize
        fetch_details = fetch_details or steam.fetch_details
        fetch_page = fetch_page or steam.fetch_item_page
        analyze = analyze or summarize.analyze

    pid = extract_id(str(target or ""))
    if not pid:
        return {"ok": False, "pid": None, "parts": render_no_id(target),
                "copy": None, "status": "没认出 ID"}
    try:
        details, _missing = fetch_details([pid])
        page = fetch_page(pid)
    except Exception as exc:                       # 网络层/解析层都收回成文字
        msg = str(exc) or exc.__class__.__name__
        return {"ok": False, "pid": pid, "parts": render_error(msg),
                "copy": copy_command(pid), "status": "失败，可重试"}

    rec = (details or {}).get(pid)
    if not rec and page:
        rec = {"id": pid, "title": page.get("title", ""),
               "desc": page.get("description", ""), "tags": page.get("tags") or [],
               "subs": 0, "updated": 0, "appid": 0, "banned": False, "visibility": 0}
    if not rec:
        return {"ok": False, "pid": pid, "parts": render_missing(pid),
                "copy": copy_command(pid), "status": "没取到"}

    info = analyze(rec, page)
    trans = None
    if translate_fn is not None and (rec.get("desc") or "").strip():
        try:
            trans = translate_fn(pid, rec.get("desc"))
        except Exception:                          # 翻译失败不影响主内容
            trans = None
    return {"ok": True, "pid": pid,
            "parts": render_result(rec, info, page, trans=trans, source=source),
            "copy": copy_command(pid),
            "status": _status_for(info)}


def hotkey_hint(accel_text: str) -> str:
    return f"{accel_text} 唤出/隐藏 · 复制工坊链接自动查 · Esc 隐藏 · 托盘退出"
