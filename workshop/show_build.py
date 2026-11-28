"""一条工坊物品 → 「原文 + 中文翻译 + ≤3 行结论」的展示材料。

`cli.cmd_show`、`hotkey_view`（热键小窗）、剪贴板自动识别都调这里，
所以「终端里看到的」和「小窗里看到的」永远是同一份东西，不会各写一套。
"""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor

from . import summarize, translate


def _pick_desc(rec, page) -> str:
    """页面描述通常比详情接口全（作者改过 / 接口只给短描述），取更长的那个。"""
    api = ((rec or {}).get("desc") or "").strip()
    web = ((page or {}).get("description") or "").strip()
    return web if len(web) > len(api) else api


def collect(pid, *, model: str = translate.DEFAULT_MODEL, do_translate: bool = True,
            log=None, fetch_details=None, fetch_page=None) -> dict:
    """抓 + 判 + 翻。返回 {"ok", "pid", "rec", "page", "info", "desc", "trans", "trans_error"}。

    ok=False 时 reason ∈ {"missing"（接口和页面都没有）, "net"（网络层报错）}。
    """
    if fetch_details is None or fetch_page is None:
        from . import steam
        fetch_details = fetch_details or steam.fetch_details
        fetch_page = fetch_page or steam.fetch_item_page

    # 详情接口和物品页互不依赖，并发抓：剪贴板自动查时这段是主要耗时（≈2s → ≈1s）
    err = ""
    with ThreadPoolExecutor(max_workers=2) as pool:
        details_f = pool.submit(fetch_details, [pid], log=log)
        page_f = pool.submit(fetch_page, pid, log=log)
        try:
            details, _missing = details_f.result()
        except Exception as exc:
            details, _missing, err = {}, [], str(exc) or exc.__class__.__name__
        try:
            page = page_f.result()
        except Exception as exc:
            page = None
            err = err or (str(exc) or exc.__class__.__name__)
    rec = (details or {}).get(pid)
    if not rec and page:
        rec = {"id": str(pid), "title": page.get("title", ""),
               "desc": page.get("description", ""), "tags": page.get("tags") or [],
               "subs": 0, "updated": 0, "appid": 0, "banned": False, "visibility": 0}
    if not rec:
        return {"ok": False, "pid": str(pid), "reason": "missing" if not err else "net",
                "rec": None, "page": page, "info": None, "desc": "", "trans": None,
                "trans_error": err}

    info = summarize.analyze(rec, page)
    desc = _pick_desc(rec, page)
    trans, trans_error = None, ""
    if desc and do_translate:
        try:
            trans = translate.translate(pid, desc, model=model, log=log)
        except translate.TranslateError as exc:
            trans_error = str(exc)
    return {"ok": True, "pid": str(pid), "rec": rec, "page": page, "info": info,
            "desc": desc, "trans": trans, "trans_error": trans_error}


def verdict_lines(info) -> list:
    """结论压到 ≤3 行：一句判定 + 一句判据，前置/不兼容挤进剩下的行。"""
    if not info:
        return []
    lines = [f"{info.get('verdict', '')} —— 判据：{'；'.join(info.get('reasons', [])[:4])}"]
    required = info.get("required_ids") or []
    if required:
        lines.append(f"前置物品：{', '.join(required)}（逐个看：python -m workshop show {required[0]}）")
    if info.get("incompatible"):
        lines.append("原有不兼容提示：" + "；".join(info["incompatible"][:2]))
    return lines[:3]


def meta_line(info) -> str:
    if not info:
        return ""
    subs = info.get("subs") or 0
    try:
        subs_text = f"{int(subs):,}"
    except (TypeError, ValueError):
        subs_text = "0"
    updated = info.get("updated")
    date = time.strftime("%Y-%m-%d", time.localtime(int(updated))) if updated else "未知"
    return f"ID {info.get('id', '')}｜订阅 {subs_text}｜更新 {date}"


def translate_how(trans) -> str:
    if not trans:
        return "未翻译"
    if trans.get("cached"):
        return "命中缓存"
    if trans.get("skipped") == "already-zh":
        return "原文已是中文，未调模型"
    if trans.get("skipped") == "empty":
        return "没有描述"
    return f"新译 {trans.get('calls', 0)} 次请求"


def console_lines(result: dict, *, show_raw: bool = False, with_verdict: bool = True,
                  source: str = "", with_command: bool = False) -> list:
    """统一渲染成 [(文本, tag)]。tag 给 Tk 上色用，终端里忽略。"""
    if not result.get("ok"):
        if result.get("reason") == "missing":
            return [(f"物品 {result.get('pid')} 什么都没取到\n", "h1"),
                    ("接口没返回详情，页面也读不开 —— 可能已删除或作者设成了私有。", "muted")]
        return [("出错了：", "h1"), (str(result.get("trans_error") or "未知错误") + "\n", "muted")]

    info, trans = result.get("info") or {}, result.get("trans")
    title = info.get("title") or "(无标题)"
    parts = [(title + "\n", "h1")]
    if source == "clipboard":
        parts.append((f"已从剪贴板识别：{title}\n", "clip"))
    parts.append((meta_line(info) + "\n", "muted"))

    desc = result.get("desc") or ""
    if not desc:
        parts.append(("（原文没有描述，只有标题）\n", "muted"))
    elif trans:
        parts.append((f"中文翻译（{trans.get('model', '')}｜{len(trans.get('blocks') or [])} 段｜"
                      f"{translate_how(trans)}）\n", "muted"))
        for n, pair in enumerate(trans.get("blocks") or [], 1):
            if show_raw:
                parts.append((f"[{n}] 原文：{pair['src']}\n", "muted"))
                parts.append((f"[{n}] 中文：{pair['zh']}\n", None))
            else:
                parts.append((f"[{n}] {pair['zh']}\n", None))
    else:
        why = result.get("trans_error") or "未翻译"
        parts.append((f"翻译没跑通：{why}\n先把原文完整给你：\n", "muted"))
        parts.append((desc + "\n", None))

    if with_verdict:
        lines = verdict_lines(info)
        if lines:
            parts.append(("\n结论：", "muted"))
            parts.append((lines[0] + "\n", info.get("verdict", "")))
            for extra in lines[1:]:
                parts.append((extra + "\n", "muted"))

    if with_command:
        parts.append((f"\npython -m workshop show {result.get('pid')}\n", "cmd"))
    return parts
