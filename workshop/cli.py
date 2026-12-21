"""命令行入口：top / show / search / gui / cache。"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

from . import __version__, cache, net, report, show_build, steam, summarize, translate, wish
from .parse import extract_id

DEFAULT_N = 20
OUT_DIR = Path("out")
PAGE_DELAY = 0.35          # 物品页之间的间隔，别把人家页面打爆
SOURCE_QUERY = ("Steam 官方 IPublishedFileService/QueryFiles（query_type=10，"
                "按总订阅量排序，免登录、要 key）")
SOURCE_COLLECTION = "合集展开 ISteamRemoteStorage/GetCollectionDetails（免 key）+ 详情接口"


def log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def _fmt_subs(n) -> str:
    try:
        return f"{int(n):,}"
    except (TypeError, ValueError):
        return "0"


def _fmt_date(ts) -> str:
    if not ts:
        return "未知"
    return time.strftime("%Y-%m-%d", time.localtime(int(ts)))


def _detail(pid: str, log_=None) -> dict:
    return steam.fetch_item_page(pid, log=log_)


# ---------------------------------------------------------------- 取数

def _ids_from_args(args) -> list:
    ids = []
    for raw in args.ids or []:
        for piece in str(raw).replace(" ", ",").split(","):
            found = extract_id(piece)
            if found:
                ids.append(found)
    if args.ids_file:
        path = Path(args.ids_file)
        if not path.exists():
            raise SystemExit(f"找不到 ID 文件：{path}")
        for line in path.read_text("utf-8").splitlines():
            found = extract_id(line)
            if found:
                ids.append(found)
    return list(dict.fromkeys(ids))


def collect(appid, args, key, log_): 
    """返回 (records, source_note, coverage_note, gaps)。"""
    recs: dict = {}
    gaps: list = []
    source_note, coverage = "", ""

    if key:
        try:
            if args.all:
                items = steam.query_all(appid, key, log=log_)
            else:
                items, total = steam.query_files(appid, key, page=1,
                                                 per_page=max(30, min(int(args.n * 2), 100)),
                                                 log=log_)
                log_(f"  QueryFiles 返回 {len(items)}/{total} 条")
            for it in items:
                recs[it["id"]] = it
            source_note = SOURCE_QUERY
            coverage = f"QueryFiles 这个 appid 共 {len(items)} 条候选（key 模式按订阅量排序）"
        except steam.ApiKeyMissing as exc:
            log_(f"  {exc}，改用免 key 路径")
            key = ""
        except net.NetError as exc:
            gaps.append(f"QueryFiles 调用失败，已降级：{exc}")
            log_(f"  {exc}")

    if not recs:
        ids = _ids_from_args(args)
        for cid in args.collection or []:
            try:
                ids += steam.expand_collection(cid, log=log_)
            except net.NetError as exc:
                gaps.append(f"合集 {cid} 展开失败：{exc}")
        cached = cache.load(appid)
        if cached:
            for rec in cached:
                recs[rec["id"]] = rec
            gaps.append(f"混入本地缓存 {len(cached)} 条（可能是以前抓过的）")
        ids = list(dict.fromkeys(ids))

        if not ids and not recs:
            ok, why = steam.browse_available(appid, log=log_)
            gaps.append(why or "工坊列表页不可匿名访问")
            if not ok:
                raise SystemExit(
                    "拿不到候选物品。三条路任选：\n"
                    "  1) 配 key（推荐，能真按订阅量排行）：set STEAM_API_KEY=xxxx\n"
                    "  2) 给合集 ID：python -m workshop top "
                    f"{appid} --collection <工坊合集ID>\n"
                    "  3) 直接给物品：python -m workshop top "
                    f"{appid} --ids 123456789,987654321\n"
                    f"（原因：{why}）")

        details, missing = steam.fetch_details(ids, source="collection", log=log_)
        recs.update(details)
        if missing:
            gaps.append(f"{len(missing)} 个 ID 取不到详情：{', '.join(missing[:5])}"
                        + ("…" if len(missing) > 5 else ""))
        source_note = source_note or SOURCE_COLLECTION
        coverage = coverage or f"候选来自合集/指定 ID，共 {len(recs)} 条（**不是该游戏的全量工坊**）"

    # 只留这个游戏的
    filtered = {pid: r for pid, r in recs.items() if not r.get("appid") or int(r["appid"]) == int(appid)}
    dropped = len(recs) - len(filtered)
    if dropped:
        gaps.append(f"{dropped} 条属于别的游戏，已剔除")
    return filtered, source_note, coverage, gaps


def enrich(records, log_, limit=None, use_page=True):
    """补物品页信息（前置模组 / DLC / 不兼容 / 截图数）。"""
    infos = {}
    if not use_page:
        return infos
    targets = list(records)[:limit] if limit else list(records)
    for n, pid in enumerate(targets, 1):
        info = steam.fetch_item_page(pid)
        if info:
            infos[pid] = info
        if n % 5 == 0:
            log_(f"  已读物品页 {n}/{len(targets)}")
        time.sleep(PAGE_DELAY)
    return infos


def analyze_all(records, pages, appid) -> list:
    rows = []
    for pid, rec in records.items():
        info = pages.get(pid)
        if info and info.get("title") and not rec.get("title"):
            rec["title"] = info["title"]
        if info and info.get("description") and not rec.get("desc"):
            rec["desc"] = info["description"]
        if info and info.get("tags"):
            rec["tags"] = list(dict.fromkeys((rec.get("tags") or []) + info["tags"]))
        rows.append(summarize.analyze(rec, info))
    rows.sort(key=lambda r: (-r["subs"], -int(r.get("updated") or 0)))
    return rows


# ---------------------------------------------------------------- 输出

def print_table(rows) -> None:
    if not rows:
        print("（没有可显示的东西）")
        return
    headers = ("订阅数", "最后更新", "标题", "一句话它改了什么", "结论")
    widths = [10, 10, 38, 26, 6]
    print("  ".join(h.ljust(w) for h, w in zip(headers, widths)))
    print("-" * 96)
    for row in rows:
        title = row["title"][:36].replace("\n", " ")
        one = row["oneline"][:24]
        print("  ".join([
            _fmt_subs(row["subs"]).rjust(widths[0]),
            _fmt_date(row["updated"]).ljust(widths[1]),
            title.ljust(widths[2]),
            one.ljust(widths[3]),
            row["verdict"],
        ]))


def write_report(appid, game_name, rows, meta) -> tuple:
    OUT_DIR.mkdir(exist_ok=True)
    stamp = time.strftime("%Y%m%d")
    base = OUT_DIR / f"workshop-{appid}-{stamp}"
    md = base.with_suffix(".md")
    html = base.with_suffix(".html")
    md.write_text(report.build_markdown(appid, game_name, rows, meta), "utf-8")
    html.write_text(report.build_html(appid, game_name, rows, meta), "utf-8")
    return md, html


def meta_for(source_note, coverage, gaps) -> dict:
    return {
        "generated_at": time.strftime("%Y-%m-%d %H:%M"),
        "source_note": source_note,
        "coverage_note": coverage,
        "gaps": gaps,
    }


# ---------------------------------------------------------------- 子命令

def cmd_top(args) -> int:
    appid = str(args.appid).strip()
    key = args.key or os.environ.get("STEAM_API_KEY", "")
    game = steam.store_app_name(appid, log=log)
    log(f"游戏：{game or '(没拿到名字)'}（appid {appid}）")
    log("取数中…" if key else "取数中…（没有 STEAM_API_KEY，走免 key 路径）")

    records, source_note, coverage, gaps = collect(appid, args, key, log)
    if not records:
        print("没有拿到任何模组。")
        return 2

    n = None if args.all else max(1, int(args.n))
    ordered = sorted(records.values(), key=lambda r: -int(r.get("subs") or 0))
    top = ordered if n is None else ordered[:n]
    pages = enrich({r["id"]: r for r in top}, log, use_page=not args.no_page)
    rows = analyze_all({r["id"]: r for r in top}, pages, appid)

    print()
    print(f"{game or appid} · 按订阅量排序前 {len(rows)} 个")
    print_table(rows)
    print()

    cache_path = cache.save(appid, records)
    log(f"缓存写入 {cache_path}")

    if not args.no_report:
        meta = meta_for(source_note, coverage, gaps)
        md, html = write_report(appid, game, rows, meta)
        print(f"报告：{md}")
        print(f"网页版（双击可看）：{html}")
    for gap in gaps:
        log(f"注意：{gap}")
    return 0


def cmd_show(args) -> int:
    pid = extract_id(str(args.target))
    if not pid:
        print(f"没能从 `{args.target}` 里认出工坊 ID，给数字编号或整条链接都行。")
        return 2

    result = show_build.collect(pid, model=args.model,
                               do_translate=not args.no_translate, log=log)
    if not result["ok"]:
        if result.get("reason") == "missing":
            print(f"物品 {pid} 取不到：接口没返回详情，页面也读不到（可能已删除或设为私有）。")
            return 2
        print(f"取数失败了：{result.get('trans_error') or '未知原因'}")
        return 3

    info, page, trans = result["info"], result["page"], result["trans"]
    print()
    print(f"=== {info['title'] or '(无标题)'} ===")
    print(f"工坊 ID：{pid}｜订阅 {_fmt_subs(info['subs'])}｜最后更新 {_fmt_date(info['updated'])}"
          f"｜标签：{'、'.join((result['rec'].get('tags')) or []) or '无'}")
    if page:
        print(f"作者：{page.get('author') or '未解析'}｜页面截图/预览：{page.get('preview_count', 0)} 张")
    print()

    if trans and trans.get("blocks"):
        print(f"中文翻译（{trans['model']}｜{len(trans['blocks'])} 段｜"
              f"{show_build.translate_how(trans)}）：")
        print(translate.render_console(trans["blocks"], show_raw=args.raw))
        print()
    else:
        desc = result["desc"]
        if not desc:
            print("（原文没有描述，只有标题）")
            print()
        else:
            why = result.get("trans_error") or ("未翻译（--no-translate）" if args.no_translate else "")
            print(f"原文（{len(desc)} 字）" + (f"—— {why}" if why else "") + "：")
            print("  " + desc.replace("\n", "\n  "))
            print()

    verdict_lines = [] if args.no_verdict else show_build.verdict_lines(info)
    if verdict_lines:
        print("· 结论（判据见括号）：")
        for line in verdict_lines:
            print("  " + line)
        print()

    if args.save_demo:
        path = _write_demo(pid, info, trans, verdict_lines, page)
        log(f"已写：{path}")
        print(f"逐段对照文件：{path}")

    print(f"追问命令：{info['show_cmd']}")
    return 0


def _write_demo(pid, info, trans, verdict_lines, page) -> Path:
    """写 out/translate-demo-<id>.md：`## 原文` 段落 + `## 中文` 对应段落。"""
    OUT_DIR.mkdir(exist_ok=True)
    path = OUT_DIR / f"translate-demo-{pid}.md"
    blocks = (trans or {}).get("blocks") or []
    meta = {
        "订阅": _fmt_subs(info["subs"]),
        "最后更新": _fmt_date(info["updated"]),
        "标签": "、".join(info["tags_zh"] + info["tags_raw"]) or "无",
        "作者": (page or {}).get("author", "") or "未解析",
        "翻译": f"{trans['model']}｜{show_build.translate_how(trans)}" if trans else "未翻译",
        "缓存": (trans or {}).get("cache_file", ""),
    }
    md = translate.render_markdown(
        pid, info["title"], blocks, meta=meta, verdict_lines=verdict_lines,
        source_url=steam.ITEM_PAGE.format(pid),
        generated_at=time.strftime("%Y-%m-%d %H:%M"))
    path.write_text(md, "utf-8")
    return path


def cmd_search(args) -> int:
    appid = str(args.appid).strip()
    keyword = args.keyword
    key = args.key or os.environ.get("STEAM_API_KEY", "")
    game = steam.store_app_name(appid, log=log)
    log(f"在 {game or appid} 的工坊里搜「{keyword}」（{'key 模式' if key else '免 key 模式'}）")

    if key:
        try:
            items, total = steam.query_files(appid, key, page=1, per_page=50,
                                             search_text=keyword, log=log)
        except net.NetError as exc:
            log(f"  QueryFiles 搜索失败：{exc}，退回本地候选集")
            items, total = [], 0
        subset = {it["id"]: it for it in items}
        source_note = SOURCE_QUERY + f"；search_text={keyword}"
        coverage = f"服务端搜索返回 {len(subset)}/{total} 条"
        gaps = []
        if not subset:
            recs, source_note, coverage, gaps = collect(appid, args, "", log)
            subset = {pid: r for pid, r in recs.items()
                      if keyword.lower() in (r.get("title", "") + " " + r.get("desc", "")).lower()}
    else:
        recs, source_note, coverage, gaps = collect(appid, args, "", log)
        subset = {pid: r for pid, r in recs.items()
                  if keyword.lower() in (r.get("title", "") + " " + r.get("desc", "")
                                         + " " + " ".join(r.get("tags") or [])).lower()}
        coverage += f"；在候选集里按「标题/描述/标签含 {keyword}」过滤"

    if not subset:
        print(f"没有匹配「{keyword}」的物品。")
        for gap in gaps:
            print("注意：" + gap)
        return 2

    ordered = sorted(subset.values(), key=lambda r: -int(r.get("subs") or 0))[:max(1, int(args.n))]
    pages = enrich({r["id"]: r for r in ordered}, log, use_page=not args.no_page)
    rows = analyze_all({r["id"]: r for r in ordered}, pages, appid)

    print()
    print(f"{game or appid} · 搜索「{keyword}」命中 {len(rows)} 个")
    print_table(rows)
    print()
    if not args.no_report:
        meta = meta_for(source_note, coverage, gaps)
        md, html = write_report(appid, game, rows, meta)
        print(f"报告：{md}")
        print(f"网页版（双击可看）：{html}")
    return 0


def cmd_wish(args) -> int:
    """一句中文需求 → 3–5 个带版本适配读数的模组。"""
    appid = str(args.appid).strip()
    key = args.key if args.key is not None else os.environ.get("STEAM_API_KEY", "")
    log(f"许愿：{args.text}（appid {appid}）")
    result = wish.run(appid, args.text, n=args.n, key=key,
                      use_llm=not args.no_llm, save=not args.no_report, log=log,
                      collection_ids=args.collection or ())
    if not result["ok"]:
        print(result.get("reason") or "没跑出结果。")
        return 2
    print()
    print(result["console"])
    print()
    if result.get("path"):
        print(f"报告：{result['path']}")
    return 0


def cmd_gui(_args) -> int:
    from .gui import run
    return run()


def cmd_hotkey(args) -> int:
    """全局热键常驻小窗（pythonw 起）：Ctrl+Alt+W 唤出，再按隐藏，Esc 隐藏到托盘。

    默认还挂一个剪贴板监听：复制工坊链接就自动查，不用再切回小窗粘贴。
    """
    from . import config as config_mod
    from . import hotkey as hotkey_mod
    cfg = config_mod.load_config()
    if args.check:
        return hotkey_mod.check(cfg)
    if getattr(args, "no_clipboard", False):
        cfg["clipboard"] = False
    # 默认不碰开机自启：只有配置里显式 autostart=true 才尝试写；--no-autostart 强制本次不写。
    return hotkey_mod.run(cfg, show=args.show,
                          autostart_enabled=False if args.no_autostart else None)


def cmd_autostart(args) -> int:
    """开机自启的增删查：写 HKCU Run 项，命令是 pythonw + hotkey-launcher.pyw。"""
    from . import autostart as auto
    if args.action == "on":
        cmd = auto.write_autostart()
        if cmd:
            print(f"已写入 Run 项 {auto.VALUE_NAME}：{cmd}")
        else:
            print("未写入：当前运行方式没有可用的自启命令。开机自启只支持源码运行"
                  "（pythonw.exe + 仓库里的 hotkey-launcher.pyw），打包版不支持。")
    elif args.action == "off":
        print("已删除 Run 项。" if auto.remove_autostart() else "Run 项本来就没有。")
    else:
        print(f"Run 项 {auto.VALUE_NAME}：{auto.read_autostart() or '（未写）'}")
    print(f"路径应为：{auto.build_command() or '（无：当前运行方式不支持源码自启）'}")
    print(f"状态：{'已自启' if auto.is_installed() else '未生效'}")
    return 0


def cmd_cache(args) -> int:
    records = cache.load(args.appid)
    if not records:
        print(f"appid {args.appid} 还没有缓存。")
        return 1
    print(f"appid {args.appid} 缓存 {len(records)} 条：")
    for rec in records[:20]:
        print(f"  {rec['id']}  {_fmt_subs(rec.get('subs'))}  {rec.get('title','')[:50]}")
    return 0


# ---------------------------------------------------------------- 入口

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m workshop",
        description="Steam 创意工坊中文速览：按订阅量看热门、按链接查单个、按关键词搜。")
    parser.add_argument("--version", action="version", version=f"workshop-zh {__version__}")
    sub = parser.add_subparsers(dest="cmd", required=True)

    def add_common(p):
        p.add_argument("--key", default="", help="Steam Web API key（默认读环境变量 STEAM_API_KEY）")
        p.add_argument("--ids", nargs="*", default=[], help="直接给工坊物品 ID 或链接")
        p.add_argument("--ids-file", default="", help="一行一个 ID/链接的文件")
        p.add_argument("--collection", nargs="*", default=[], help="工坊合集 ID（免 key 时用来找候选）")
        p.add_argument("--no-page", action="store_true", help="不读物品页（省请求，但拿不到前置/DLC 信息）")
        p.add_argument("--no-report", action="store_true", help="只打印，不写报告文件")

    p_top = sub.add_parser("top", help="按订阅量看热门")
    p_top.add_argument("appid")
    p_top.add_argument("--n", type=int, default=DEFAULT_N, help=f"看前 N 个（默认 {DEFAULT_N}）")
    p_top.add_argument("--all", action="store_true", help="翻页到底（需要 key）")
    add_common(p_top)
    p_top.set_defaults(func=cmd_top)

    p_show = sub.add_parser("show", help="查单个物品（ID 或整条链接）：输出描述全文中文翻译")
    p_show.add_argument("target")
    p_show.add_argument("--key", default="")
    p_show.add_argument("--model", default=translate.DEFAULT_MODEL,
                        help=f"翻译模型（默认 {translate.DEFAULT_MODEL}）")
    p_show.add_argument("--no-translate", action="store_true",
                        help="不翻译，只按原文输出（省 token）")
    p_show.add_argument("--raw", action="store_true",
                        help="中文之外并排显示对应原文段落")
    p_show.add_argument("--no-verdict", action="store_true",
                        help="不打印末尾那几行结论，只看翻译")
    p_show.add_argument("--save-demo", action="store_true",
                        help="另存 out/translate-demo-<id>.md（原文段落 + 中文段落）")
    p_show.set_defaults(func=cmd_show)

    p_search = sub.add_parser("search", help="按关键词搜工坊")
    p_search.add_argument("appid")
    p_search.add_argument("keyword")
    p_search.add_argument("--n", type=int, default=DEFAULT_N)
    add_common(p_search)
    p_search.set_defaults(func=cmd_search)

    p_gui = sub.add_parser("gui", help="起常驻小窗（可置顶）")
    p_gui.set_defaults(func=cmd_gui)

    p_wish = sub.add_parser("wish", help="许愿：一句中文需求 → 3–5 个带版本读数的模组")
    p_wish.add_argument("text", help='中文需求，例如 "想要能自动分类整理仓库物品的"')
    p_wish.add_argument("--appid", default="108600", help="游戏 appid（默认 108600）")
    p_wish.add_argument("-n", "--n", type=int, default=5, help="要几个推荐（3–5，默认 5）")
    p_wish.add_argument("--key", default=None, help="Steam Web API key（默认读环境变量 STEAM_API_KEY）")
    p_wish.add_argument("--collection", nargs="*", default=[],
                        help="无 key 时用来扩候选池的工坊合集 ID")
    p_wish.add_argument("--no-llm", action="store_true",
                        help="不调 DeepSeek，直接用本地 zh2en 同义词表拆需求")
    p_wish.add_argument("--no-report", action="store_true", help="只打印，不写 out/wish-*.md")
    p_wish.set_defaults(func=cmd_wish)

    p_hot = sub.add_parser("hotkey", help="全局热键常驻小窗（Ctrl+Alt+W 唤出 / 再按隐藏）")
    p_hot.add_argument("--show", action="store_true", help="启动就显示（默认隐藏，等热键）")
    p_hot.add_argument("--check", action="store_true", help="只验热键能否注册，不常驻")
    p_hot.add_argument("--no-autostart", action="store_true",
                       help="本次不写开机自启（默认就不写；保留兼容）")
    p_hot.add_argument("--no-clipboard", action="store_true",
                       help="关掉剪贴板监听，退回「按热键 → 手动粘链接」")
    p_hot.set_defaults(func=cmd_hotkey)

    p_auto = sub.add_parser("autostart", help="开机自启：on / off / status")
    p_auto.add_argument("action", nargs="?", default="status", choices=["on", "off", "status"])
    p_auto.set_defaults(func=cmd_autostart)

    p_cache = sub.add_parser("cache", help="看看本地缓存")
    p_cache.add_argument("appid")
    p_cache.set_defaults(func=cmd_cache)
    return parser


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except KeyboardInterrupt:
        print("\n已中断。")
        return 130
    except net.NetError as exc:
        print(f"网络层失败：{exc}\n（可重试；连不上就把 HTTPS_PROXY 指到能通的地方）")
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
