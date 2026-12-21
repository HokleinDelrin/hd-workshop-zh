"""许愿：一句中文需求 → 3–5 个带「版本适配实测读数」的工坊模组。

流程（每一步都能单测、网络层可注入）：
  1. parse_request  中文需求 → 3–6 个英文检索词 + 意图类别。DeepSeek 优先，失败退 zh2en 表。
  2. recall         每个检索词查一次（key 模式 QueryFiles.search_text；无 key 用本地缓存/合集），
                    合并去重，按 subs 排序取 n×4 进候选池。
  3. gate           banned/visibility 过滤 → 读物品页拿前置 → 版本三档判定（逐条给读数）。
  4. render         表格 + 逐条读数 + 「最省事的装法」，落 out/wish-<appid>-<yyyyMMdd-HHmm>.md

硬约定：没读数就写「版本未标注 / 版本未取得」，不写「应该没问题」。
"""
from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path

from . import cache, net, steam, translate, version, zh2en
from .parse import truncate

OK_TIER = "适配"
WATCH_TIER = "待观察"
BAD_TIER = "可能不适配"
LOW_EVIDENCE = "少人验证"      # 无版本标签且订阅 < MIN_SUBS：不进主推荐，只进「参考」
TIER_ORDER = {OK_TIER: 0, WATCH_TIER: 1, BAD_TIER: 2, LOW_EVIDENCE: 9}
# GUI 三档配色（gui.py 与 hotkey.py 共用，别各写一份）
TIER_COLORS = {OK_TIER: "#0f7b3f", WATCH_TIER: "#8a6100", BAD_TIER: "#8c2f2f",
               LOW_EVIDENCE: "#5a5a8a"}
MIN_SUBS = 5000             # 无版本标签时的「有人验证过」下限
TIME_DAYS = 180             # 无版本标签时才用时间：模组停在游戏构建前多少天内不算异常
SOFT_DAYS = TIME_DAYS       # 旧名字，保留给外部引用
PAGE_DELAY = 1.2            # 两次物品页请求之间的间隔（Steam 连续读会 429）
PAGE_RETRY = 6.0            # 物品页被限流后，重试前多等一会儿
OUT_DIR = Path("out")
DAY = 86400.0

PROMPT = """你是 Steam 创意工坊的检索助手。用户用一句中文说他想要什么样的模组，\
你把它拆成 3–6 个**英文检索短语**（用 Steam 工坊的常见英文术语：sorting / storage / \
quality of life / minimap / weather / weapons / translation …），判断意图类别，\
并标出每个英文检索词对应的是用户原话里的哪一句。

只输出 JSON，不要解释，不要代码块围栏：
{"queries": ["排序短语1", "短语2", "短语3"], "intent": "QoL", "pairs": [{"zh": "用户原话片段", "en": "对应英文检索词"}]}

intent 只能取：QoL / 内容扩展 / 画面 / 工具 / 汉化
queries 必须是英文，2 个词以内一条，按重要性排序，第一条最重要。"""


# ---------------------------------------------------------------- 1. 需求解析

def _json_block(text: str) -> dict:
    text = (text or "").strip()
    text = re.sub(r"^\s*```[\w-]*\s*$", "", text, flags=re.M).strip()
    try:
        data = json.loads(text)
    except ValueError:
        m = re.search(r"\{.*\}", text, re.S)
        if not m:
            raise ValueError("返回里没有 JSON")
        data = json.loads(m.group(0))
    if not isinstance(data, dict):
        raise ValueError("JSON 不是对象")
    return data


def _normalize_plan(data: dict, text: str) -> dict:
    queries = []
    for q in data.get("queries") or []:
        q = str(q).strip()
        if q and q.lower() not in [x.lower() for x in queries]:
            queries.append(q)
    intent = str(data.get("intent") or "").strip()
    if intent not in zh2en.INTENTS:
        intent = zh2en.detect_intent(text)
    pairs = []
    for pair in data.get("pairs") or []:
        if isinstance(pair, dict) and pair.get("en"):
            pairs.append({"zh": str(pair.get("zh") or "").strip(),
                          "en": str(pair["en"]).strip(),
                          "via": "LLM"})
        elif isinstance(pair, (list, tuple)) and len(pair) >= 2:
            pairs.append({"zh": str(pair[0]).strip(), "en": str(pair[1]).strip(), "via": "LLM"})
    return {"queries": queries[:6], "intent": intent, "pairs": pairs}


def parse_request(text: str, *, key: str = "", chat=None, log=None) -> dict:
    """返回 {queries, intent, pairs, source, note}。source ∈ {"llm", "local"}。"""
    text = (text or "").strip()
    if not text:
        raise ValueError("需求是空的")

    key = key if key is not None else translate.find_api_key()
    if chat is None and key:
        chat = translate._chat
    errors = []
    if chat and key:
        payload = {
            "model": translate.DEFAULT_MODEL,
            "messages": [
                {"role": "system", "content": PROMPT},
                {"role": "user", "content": text},
            ],
            "temperature": 0.2,
        }
        try:
            plan = _normalize_plan(_json_block(chat(payload, key)), text)
            if len(plan["queries"]) >= 3:
                plan["source"] = "llm"
                plan["note"] = f"DeepSeek 解析（{translate.DEFAULT_MODEL}）"
                if log:
                    log(f"  需求解析：DeepSeek 给出 {len(plan['queries'])} 个检索词")
                return plan
            errors.append(f"模型只给了 {len(plan['queries'])} 个检索词（要求 3–6 个）")
        except Exception as exc:                     # 网络/解析/鉴权都算「这条路没通」
            errors.append(f"{type(exc).__name__}: {str(exc)[:120]}")
    elif not key:
        errors.append("没有 DeepSeek key（环境变量 DEEPSEEK_API_KEY 未设置）")

    local = zh2en.parse(text)
    local["source"] = "local"
    local["note"] = f"本地 zh2en 同义词表：{local['note']}（原因：{'；'.join(errors)}）"
    if log:
        log(f"  需求解析降级到本地表：{len(local['queries'])} 个检索词")
    return local


# ---------------------------------------------------------------- 2. 候选召回

def _matches(rec: dict, queries) -> bool:
    hay = " ".join([rec.get("title", ""), rec.get("desc", ""),
                    " ".join(rec.get("tags") or [])]).lower()
    for q in queries:
        for word in re.findall(r"[a-z0-9']{3,}", q.lower()):
            if word in hay:
                return True
    return False


def recall(appid, plan, *, n=5, key="", log=None, search_fn=None,
           cache_fn=None, collection_ids=()) -> dict:
    """返回 {records, source, note, gaps}。records 已按订阅量降序、截到 n×4。"""
    want = max(3, int(n)) * 4
    pool, gaps = {}, []
    source, note = "", ""

    if key:
        search_fn = search_fn or (lambda q: steam.query_files(
            appid, key, page=1, per_page=min(50, want), search_text=q, log=log)[0])
        for q in plan.get("queries") or []:
            try:
                items = search_fn(q)
            except net.NetError as exc:
                gaps.append(f"QueryFiles「{q}」失败：{exc}")
                continue
            for it in items:
                if it.get("appid") and int(it["appid"]) not in (0, int(appid)):
                    continue
                pool.setdefault(it["id"], it)
        source = ("Steam IPublishedFileService/QueryFiles（search_text 逐词召回，"
                  "query_type=10 按订阅量排序，要 key）")
        note = f"{len(plan.get('queries') or [])} 个检索词，合并去重后 {len(pool)} 条"

    if len(pool) < want:
        cache_fn = cache_fn or (lambda: cache.load(appid))
        local_recs = list(cache_fn() or [])
        for cid in collection_ids or []:
            try:
                ids = steam.expand_collection(cid, log=log)
            except net.NetError as exc:
                gaps.append(f"合集 {cid} 展开失败：{exc}")
                continue
            details, _missing = steam.fetch_details(ids, source="collection", log=log)
            local_recs.extend(details.values())
        picked = [r for r in local_recs
                  if r.get("id") and _matches(r, plan.get("queries") or [])]
        added = 0
        for rec in picked:
            if rec["id"] not in pool:
                pool[rec["id"]] = rec
                added += 1
        if added:
            degraded = (f"本次候选来自本地缓存/合集，不是实时全量（补入 {added} 条；"
                        f"缓存 {len(local_recs)} 条里按检索词筛出 {len(picked)} 条）")
            gaps.append(degraded)
            note = (note + "；" if note else "") + degraded
            source = (source + " ＋ 本地缓存/合集（降级）") if source else "本地缓存/合集（降级，非实时全量）"

    records = {pid: rec for pid, rec in sorted(
        pool.items(), key=lambda kv: -int(kv[1].get("subs") or 0))[:want]}
    return {"records": records, "source": source or "（无）", "note": note, "gaps": gaps}


# ---------------------------------------------------------------- 3. 适配闸

def _fmt_date(ts) -> str:
    if not ts:
        return "未知"
    return time.strftime("%Y-%m-%d", time.localtime(int(ts)))


def fit(rec: dict, page: dict | None, game: dict, now: float | None = None) -> dict:
    """版本三档判定 + 逐条读数（纯函数，不联网）。

    判定优先级（标签优先，时间只兜底；同一套顺序抄在 version.py 顶部）：
      1. 标签写了当前主版本（如 Build 42，当前 42）→ 适配；时间只作附注，不进判档
      2. 标签只有旧主版本（如只有 Build 41，当前 42）→ 可能不适配，理由写标签，不看时间
      3. 标签与当前版本矛盾（同时写了 42 和 43、或只写了 43）→ 待观察，两边读数都列
      4. 无版本标签 → 才用时间，阈值 TIME_DAYS=180 天；措辞「未标注版本；最近更新 X 天前」
    早期版本是「时间压过标签」，把订阅量最高的 QoL 基础包（Better Sorting，标签写着 42，
    只是 59 天没动）判成待观察，属于真错判。
    """
    now = time.time() if now is None else now
    readings = []

    # ---- 游戏侧读数
    game_ts = int(game.get("updated_at") or game.get("built_at") or 0) if game.get("ok") else 0
    if game.get("ok"):
        readings.append(
            f"游戏侧：{game.get('branch') or 'public'} 分支 buildid={game.get('build_id') or '无'}"
            f"，构建 {_fmt_date(game.get('built_at'))}，上线 {_fmt_date(game.get('updated_at'))}"
            f"；当前版本 {game.get('label') or '未标注'}")
    else:
        readings.append("游戏侧：版本未取得（steamcmd.net 与 UpToDateCheck 都没给出版本号）")

    # ---- 模组侧读数（附注：有标签时它不参与判档）
    updated = int(rec.get("updated") or 0)
    delta, days_ago = None, None
    if updated:
        days_ago = round((now - updated) / DAY)
    if updated and game_ts:
        delta = round((updated - game_ts) / DAY)
        readings.append(
            f"模组侧：最后更新 {_fmt_date(updated)}（{days_ago} 天前；"
            f"比游戏最近构建{'晚' if delta >= 0 else '早'} {abs(delta)} 天）")
    elif updated:
        readings.append(f"模组侧：最后更新 {_fmt_date(updated)}（{days_ago} 天前；"
                        f"没有游戏侧时间可对比）")
    else:
        readings.append("模组侧：接口没给 time_updated，更新日期未知")

    # ---- 标签版本读数
    tags = list(dict.fromkeys((rec.get("tags") or []) + ((page or {}).get("tags") or [])))
    tag_vers = version.tag_versions(tags)
    vers_int = [int(v) for v in tag_vers]
    major = int(game.get("major") or 0)
    tag_labels = "、".join(t for t in tags if version.tag_versions([t]))
    newer = [v for v in vers_int if major and v > major]
    older = [v for v in vers_int if major and v < major]

    if not tag_vers:
        tag_state = "unlabeled"
        readings.append("标签版本：版本未标注（tags 里没有 B41 / Build 42 这类标签）")
    elif not major:
        tag_state = "unlabeled"
        readings.append(f"标签版本：读出 {','.join(tag_vers)}，但游戏侧版本没拿到，无法对撞")
    elif major in vers_int and not newer:
        tag_state = "match"
        readings.append(f"标签版本：{tag_labels}（读出 {','.join(tag_vers)}）"
                        f"vs 当前主版本 {major} → 一致")
    elif major in vers_int and newer:
        tag_state = "conflict"
        readings.append(f"标签版本：{tag_labels}（读出 {','.join(tag_vers)}）vs 当前主版本 "
                        f"{major} → 同时写了当前版本和更新的 {','.join(map(str, newer))}，矛盾")
    elif newer and not older:
        tag_state = "conflict"
        readings.append(f"标签版本：{tag_labels}（读出 {','.join(tag_vers)}）vs 当前主版本 "
                        f"{major} → 标签比当前版本新，矛盾")
    else:
        tag_state = "mismatch"
        readings.append(f"标签版本：{tag_labels}（读出 {','.join(tag_vers)}）"
                        f"vs 当前主版本 {major} → 只有旧版本，对不上")

    # ---- 三档（顺序即优先级）
    label = game.get("label") or (str(major) if major else "")
    subs = int(rec.get("subs") or 0)
    if tag_state == "match":
        tier = OK_TIER
        why = f"标签写了当前主版本 {label}；最近更新 {days_ago if days_ago is not None else '未知'} 天前"
    elif tag_state == "mismatch":
        tier = BAD_TIER
        why = f"标签只有旧主版本 {','.join(tag_vers)}，当前是 {label}"
    elif tag_state == "conflict":
        tier = WATCH_TIER
        why = (f"标签 {','.join(tag_vers)} 与当前版本 {label} 互相矛盾，"
               f"按下表两边读数自己判断")
    elif subs < MIN_SUBS:
        tier = LOW_EVIDENCE
        why = f"少人验证（订阅 {subs:,}）：无版本标签，也没多少人订阅过"
        readings.append(f"订阅量：{subs:,} < {MIN_SUBS:,}，且无版本标签 → 不进主推荐，只进「参考」")
    elif updated and game_ts and delta is not None and delta < -TIME_DAYS:
        tier = BAD_TIER
        why = (f"未标注版本；最后更新停在游戏构建前 {abs(delta)} 天"
               f"（超过 {TIME_DAYS} 天）")
    elif updated and days_ago is not None:
        tier = OK_TIER
        why = f"未标注版本；最近更新 {days_ago} 天前"
    else:
        tier = WATCH_TIER
        why = "版本未标注，而且更新时间也没取到"

    if tag_state in ("match", "mismatch", "conflict"):
        readings.append("（时间读数只作附注，不参与判档）")

    return {"tier": tier, "why": why, "tier_text": f"{tier}（{why}）",
            "readings": readings, "tag_state": tag_state, "tag_versions": tag_vers,
            "delta_days": delta, "days_ago": days_ago, "game_ts": game_ts}


def gate(appid, records, *, n=5, game=None, now=None, log=None,
         page_fn=None, detail_fn=None) -> dict:
    """逐条过闸：封禁/可见性 → 物品页 → 前置补齐 → 版本三档。"""
    game = game if game is not None else version.probe(appid, log=log)
    real_pages = page_fn is None
    page_fn = page_fn or (lambda pid: steam.fetch_item_page(pid, log=log))
    detail_fn = detail_fn or (lambda ids: steam.fetch_details(ids, source="prereq", log=log))

    rows, reference, dropped, used, pages = [], [], [], set(), {}
    for pid, rec in records.items():
        if len(rows) >= int(n):
            break
        if pid in used:
            continue
        if rec.get("banned"):
            dropped.append(f"{pid} 已被封禁")
            continue
        vis = int(rec.get("visibility") or 0)
        if vis != 0:
            dropped.append(f"{pid} 非公开（visibility={vis}）")
            continue

        page = page_fn(pid)
        if page is None and real_pages:          # 物品页被限流时给一次长一点的缓冲
            time.sleep(PAGE_RETRY)
            page = page_fn(pid)
        if real_pages:
            time.sleep(PAGE_DELAY)
        pages[pid] = page
        used.add(pid)
        info = fit(rec, page, game, now=now)
        row = {
            "id": pid, "title": rec.get("title") or (page or {}).get("title") or pid,
            "subs": int(rec.get("subs") or 0), "updated": int(rec.get("updated") or 0),
            "prereq_of": "", "missing_pre": [], "page_ok": page is not None,
            "url": steam.ITEM_PAGE.format(pid),
            "show_cmd": f"python -m workshop show {pid}",
            "tags_ver": info["tag_versions"],
        }
        row.update(info)
        if page is None:
            row["readings"].append(
                "前置：物品页取不到（HTTP 429/限流），Required items 没读到 —— 这是「未读到」，不是「没有前置」")

        if row["tier"] == LOW_EVIDENCE:            # 少人验证：不进主推荐，只进「参考」段
            reference.append(row)
            continue

        # 前置：缺的要么补进来，要么明写缺哪个
        required = [str(i) for i in ((page or {}).get("required_ids") or []) if str(i).isdigit()]
        missing = [i for i in required if i not in records and i not in used]
        if missing:
            got, lost = {}, []
            try:
                got, _m = detail_fn(missing)
            except net.NetError as exc:
                lost = missing
                if log:
                    log(f"  前置详情拉取失败：{exc}")
            for req_id, req_rec in got.items():
                if req_id in used:
                    continue
                req_page = None
                req_info = fit(req_rec, req_page, game, now=now)
                rows.insert(len(rows), {
                    "id": req_id, "title": "（前置）" + (req_rec.get("title") or req_id),
                    "subs": int(req_rec.get("subs") or 0),
                    "updated": int(req_rec.get("updated") or 0),
                    "prereq_of": pid, "missing_pre": [], "page_ok": False,
                    "url": steam.ITEM_PAGE.format(req_id),
                    "show_cmd": f"python -m workshop show {req_id}",
                    "tags_ver": req_info["tag_versions"], **req_info,
                })
                used.add(req_id)
            row["missing_pre"] = [i for i in missing if i not in got] + lost
            if row["missing_pre"]:
                row["readings"].append("缺前置：" + "、".join(row["missing_pre"]))
        rows.append(row)

    rows.sort(key=lambda r: (TIER_ORDER.get(r["tier"], 3), -r["subs"]))
    reference.sort(key=lambda r: -r["subs"])
    return {"rows": rows, "reference": reference, "dropped": dropped,
            "game": game, "pages": pages}


# ---------------------------------------------------------------- 4. 输出

def _prereq_cell(row) -> str:
    """前置列：区分「没有前置」和「没读到」——不许把没读到写成无。"""
    if row.get("missing_pre"):
        return "缺 " + ", ".join(row["missing_pre"])
    if row.get("prereq_of"):
        return f"来自 {row['prereq_of']}"
    if row.get("page_ok") is False:
        return "未读到（物品页取不到）"
    return "无"


def _install_plan(rows) -> list:
    """最省事的装法：前置先装 → 适配档按订阅量排序 → 再说待观察的。"""
    pre = [r for r in rows if r["prereq_of"]]
    main = [r for r in rows if not r["prereq_of"]]
    good = [r for r in main if r["tier"] == OK_TIER]
    watch = [r for r in main if r["tier"] == WATCH_TIER]
    lines = []
    if pre:
        lines.append("先补前置（缺了目标模组根本加载不了）："
                     + "、".join(f"{r['title']}（{r['id']}）" for r in pre))
    if good:
        lines.append("只装这一个就够：" + f"{good[0]['title']}（{good[0]['id']}）"
                     f"—— {good[0]['subs']:,} 订阅，{good[0]['why']}")
        if len(good) > 1:
            lines.append("还能顺手加："
                         + "、".join(f"{r['title']}（{r['id']}）" for r in good[1:3]))
    elif watch:
        lines.append("没有一条能给出「模组晚于游戏构建」的读数，最省事的是先试："
                     + f"{watch[0]['title']}（{watch[0]['id']}）—— {watch[0]['why']}")
    else:
        lines.append("三条读数都不支持直接装，建议先看 `show` 里作者的兼容说明再决定。")
    conflict = [r for r in rows if r["missing_pre"]]
    if conflict:
        lines.append("注意："
                     + "；".join(f"{r['title']} 缺前置 {', '.join(r['missing_pre'])}"
                                 f"（接口里取不到，可能已删除或私有）" for r in conflict))
    unread = [r for r in rows if r.get("page_ok") is False and not r["prereq_of"]]
    if unread:
        lines.append(f"其中 {len(unread)} 条物品页取不到（Steam 限流 429），"
                     f"前置关系没读到——装前用 `show <id>` 再看一眼 Required items。")
    nothing = [r for r in rows if r["tag_state"] == "unlabeled"]
    if nothing:
        lines.append(f"其中 {len(nothing)} 条 tags 里没有版本标签（判档只靠更新时间这一个读数）。")
    return lines


def render_markdown(appid, text, plan, recalled, gated, meta=None) -> str:
    game = gated["game"]
    rows = gated["rows"]
    L = [f"# 许愿：{text}", ""]
    L.append(f"- 游戏 appid：`{appid}`｜生成时间：{(meta or {}).get('generated_at', '')}")
    L.append(f"- 需求解析：`{plan['source']}`｜意图：**{plan['intent']}**｜{plan['note']}")
    L.append(f"- 检索词：" + "、".join(f"`{q}`" for q in plan.get("queries") or []))
    L.append("")
    if plan.get("pairs"):
        L.append("| 用户原话 | 对应英文检索词 | 出处 |")
        L.append("|---|---|---|")
        for pair in plan["pairs"][:10]:
            L.append(f"| {pair['zh'] or '—'} | `{pair['en']}` | {pair.get('via', '')} |")
        L.append("")
    L.append(f"- 候选来源：{recalled['source']}")
    L.append(f"- 覆盖范围：{recalled['note']}")
    L.append("")

    L.append("## 游戏当前版本：实测读数")
    L.append("")
    L.append("| 通路 | 结果 | 读数 |")
    L.append("|---|---|---|")
    for route in game.get("routes") or []:
        L.append(f"| `{route['name']}` | {'通' if route['ok'] else '不通'} | {route['detail']} |")
    L.append("")
    if game.get("ok"):
        L.append(f"判定用的当前版本：**{game.get('label') or '未标注'}**"
                 f"（主版本 {game.get('major') or '未得'}，分支 `{game.get('branch')}`，"
                 f"public buildid `{game.get('build_id')}`，"
                 f"上线 {_fmt_date(game.get('updated_at'))}）。")
    else:
        L.append("**游戏版本没取到**：下面所有条目按「版本未标注」处理，只看模组更新时间。")
    for note in game.get("notes") or []:
        L.append(f"- 备注：{note}")
    L.append("")

    L.append("## 推荐（3–5 条，每条带读数）")
    L.append("")
    L.append("| # | 模组 | 订阅 | 最后更新 | 适配档 | 前置 |")
    L.append("|---|---|---|---|---|---|")
    for i, row in enumerate(rows, 1):
        pre = _prereq_cell(row)
        L.append(f"| {i} | {row['title']}（`{row['id']}`） | {row['subs']:,} | "
                 f"{_fmt_date(row['updated'])} | **{row['tier']}** | {pre} |")
    L.append("")

    L.append("### 逐条读数")
    L.append("")
    for i, row in enumerate(rows, 1):
        L.append(f"**{i}. {row['title']}**（`{row['id']}`）—— {row['tier_text']}")
        for reading in row["readings"]:
            L.append(f"- {reading}")
        if row["missing_pre"]:
            L.append(f"- 前置：缺 {', '.join(row['missing_pre'])}（接口取不到详情）")
        L.append(f"- 深看：`{row['show_cmd']}`")
        L.append("")

    L.append("## 最省事的装法")
    L.append("")
    for line in _install_plan(rows):
        L.append(f"- {line}")
    L.append("")
    reference = gated.get("reference") or []
    if reference:
        L.append("## 参考（少人验证，不进主推荐）")
        L.append("")
        L.append("无版本标签且订阅 < %s，判档写「少人验证（订阅 N）」，只列在这里：" % f"{MIN_SUBS:,}")
        L.append("")
        L.append("| # | 模组 | 订阅 | 最后更新 | 档位 | 读数 |")
        L.append("|---|---|---|---|---|---|")
        for i, row in enumerate(reference, 1):
            reading = "；".join(r.split("：", 1)[-1] for r in row["readings"][:3])
            L.append(f"| {i} | {row['title']}（`{row['id']}`） | {row['subs']:,} | "
                     f"{_fmt_date(row['updated'])} | {row['tier_text']} | {reading} |")
        L.append("")
    if gated.get("dropped"):
        L.append("已剔除：" + "；".join(gated["dropped"]))
        L.append("")
    gaps = list(recalled.get("gaps") or [])
    if gaps:
        L.append("## 这次的降级/缺口")
        L.append("")
        for gap in gaps:
            L.append(f"- {gap}")
        L.append("")
    L.append("---")
    L.append("读数口径：游戏侧 = `api.steamcmd.net/v1/info/<appid>` 的 `depots.branches.public`；"
             "模组侧 = `GetPublishedFileDetails.time_updated`；标签版本 = 物品 tags 里的 "
             "`B41` / `Build 42` 这类标签。哪一项没取到，正文里写「未标注 / 未取得」。")
    L.append("")
    return "\n".join(L)


def render_console(text, plan, recalled, gated) -> str:
    game = gated["game"]
    rows = gated["rows"]
    out = [f"需求：{text}",
           f"解析（{plan['source']}｜意图 {plan['intent']}）："
           + "、".join(plan.get("queries") or []) or "（无检索词）",
           f"候选来源：{recalled['source']}"]
    if game.get("ok"):
        out.append(f"游戏当前版本：{game.get('label') or '未标注'}（主版本 {game.get('major')}，"
                   f"public buildid {game.get('build_id')}，上线 {_fmt_date(game.get('updated_at'))}）")
    else:
        out.append("游戏当前版本：未取得（下面一律按「版本未标注」判）")
    out.append("")
    if not rows:
        out.append("（候选池里没有过闸的条目）")
        return "\n".join(out)
    for i, row in enumerate(rows, 1):
        pre = ""
        if row["prereq_of"]:
            pre = f"［{row['prereq_of']} 的前置］"
        elif row["missing_pre"]:
            pre = f"［缺前置 {', '.join(row['missing_pre'])}］"
        elif row.get("page_ok") is False:
            pre = "［前置未读到：物品页取不到］"
        out.append(f"{i}. {row['title']}（{row['id']}）{pre}")
        out.append(f"   {row['subs']:,} 订阅｜最后更新 {_fmt_date(row['updated'])}｜"
                   f"{row['tier_text']}")
        for reading in row["readings"]:
            out.append(f"   · {reading}")
        out.append(f"   · {row['show_cmd']}")
    out.append("")
    out.append("最省事的装法：")
    for line in _install_plan(rows):
        out.append("  - " + line)
    reference = gated.get("reference") or []
    if reference:
        out.append("")
        out.append(f"参考（少人验证，不进主推荐；订阅 < {MIN_SUBS:,} 且无版本标签）：")
        for row in reference[:5]:
            out.append(f"  · {row['title']}（{row['id']}）{row['subs']:,} 订阅｜{row['tier_text']}")
    return "\n".join(out)


def console_parts(text: str) -> list:
    """把 console 文本切成 [(行+换行, tag)]，给 tkinter 两个界面共用（gui / hotkey）。

    tag 只用 TIER_COLORS 的键加 "t:" 前缀，外加 "muted"；两个字面量别各写一份。
    """
    parts = []
    for line in (text or "").split("\n"):
        tag = ""
        for tier in (BAD_TIER, WATCH_TIER, OK_TIER, LOW_EVIDENCE):
            if tier and tier in line:
                tag = "t:" + tier
                break
        if not tag and (line.startswith("候选来源") or line.startswith("参考")
                        or line.startswith("（时间读数")):
            tag = "muted"
        parts.append((line + "\n", tag))
    return parts


def write_report(appid, text, plan, recalled, gated, meta=None) -> Path:
    OUT_DIR.mkdir(exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M")
    path = OUT_DIR / f"wish-{appid}-{stamp}.md"
    meta = dict(meta or {})
    meta.setdefault("generated_at", time.strftime("%Y-%m-%d %H:%M"))
    path.write_text(render_markdown(appid, text, plan, recalled, gated, meta), "utf-8")
    return path


# ---------------------------------------------------------------- 编排

def run(appid, text, *, n=5, key=None, model=None, chat=None, use_llm=True,
        save=True, log=None, search_fn=None, cache_fn=None, collection_ids=(),
        page_fn=None, detail_fn=None, game=None, now=None) -> dict:
    """CLI / GUI 共用的唯一后端。返回 {ok, console, path, plan, recalled, gated}。"""
    n = max(3, min(5, int(n)))
    # 两把 key 各走各的：Steam key 只给 recall 做在线召回；需求解析只用 DeepSeek key
    # （translate.find_api_key() 只读环境变量 DEEPSEEK_API_KEY，绝不拿 Steam key 顶替）。
    steam_key = key if key is not None else os.environ.get("STEAM_API_KEY", "")
    deepseek_key = "" if not use_llm else translate.find_api_key()
    plan = parse_request(text, key=deepseek_key,
                         chat=chat if use_llm else None, log=log)
    if not plan.get("queries"):
        return {"ok": False, "reason": "没能把需求拆成英文检索词。把需求说得更具体一点"
                                       "（要改什么、哪个系统），或配上 DEEPSEEK_API_KEY 让它来解析。",
                "plan": plan}

    recalled = recall(appid, plan, n=n, key=steam_key, log=log, search_fn=search_fn,
                      cache_fn=cache_fn, collection_ids=collection_ids)
    if not recalled["records"]:
        return {"ok": False, "reason": "候选池是空的：key 模式下没有命中，本地缓存也没有匹配条目。"
                                       "先在命令行跑一次 `top` 把缓存攒起来，或配 STEAM_API_KEY。",
                "plan": plan, "recalled": recalled}

    gated = gate(appid, recalled["records"], n=n, game=game, now=now, log=log,
                 page_fn=page_fn, detail_fn=detail_fn)
    console = render_console(text, plan, recalled, gated)
    path = write_report(appid, text, plan, recalled, gated) if save else None
    return {"ok": True, "console": console, "path": path, "plan": plan,
            "recalled": recalled, "gated": gated}
