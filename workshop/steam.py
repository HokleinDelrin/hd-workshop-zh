"""Steam 侧取数：只用官方接口 + 工坊页面 HTML。

接口情况（2026-11 实测，从日本出口 IP 匿名测过）：
- GetPublishedFileDetails  : 免 key，批量 20 个/次，字段含 subscriptions / tags / description ✔
- GetCollectionDetails     : 免 key，拿合集里的成员 ID ✔
- IPublishedFileService/QueryFiles : 必须带 key（不带就 403），可「按订阅量排序」并翻页
- 工坊列表页 /workshop/browse/ : 匿名会被 302 到 /workshop（登录墙），不可用作免 key 发现
- 单个物品页 /sharedfiles/filedetails/?id= : 匿名可读，用来补「要求前置模组 / 不兼容」等页面信息

因此取数策略固定为三条，按可用性依次降级：
  1) 有 STEAM_API_KEY -> QueryFiles 真·按订阅量排行（支持 --all 翻到底）
  2) 无 key          -> 合集展开（--collection）+ 指定 ID（--ids/--ids-file）+ 本地缓存
  3) 页面兜底        -> 对每个 ID 拉物品页，补前置/兼容性字段
"""
from __future__ import annotations

import time
import urllib.parse

from . import net
from .parse import parse_item_page, strip_tags

DETAILS_API = "https://api.steampowered.com/ISteamRemoteStorage/GetPublishedFileDetails/v1/"
COLLECTION_API = "https://api.steampowered.com/ISteamRemoteStorage/GetCollectionDetails/v1/"
QUERY_API = "https://api.steampowered.com/IPublishedFileService/QueryFiles/v1/"
ITEM_PAGE = "https://steamcommunity.com/sharedfiles/filedetails/?id={}"
BROWSE_PAGE = ("https://steamcommunity.com/workshop/browse/?appid={appid}"
               "&browsesort=toprated&section=readytouseitems&p={page}")
STORE_APP = "https://store.steampowered.com/api/appdetails?appids={appid}&filters=basic&l=english"
# 物品页 429 时的备用 UA（实测 curl UA 不会被限流，Chrome UA 会被）
PAGE_UA_FALLBACK = {"User-Agent": "curl/8.4.0"}

BATCH_SIZE = 20          # 官方建议的上限，保持 20 一批
QUERY_TYPE_TOP_SUBS = 10  # EPublishedFileQueryType.RankedByTotalUniqueSubscriptions


class ApiKeyMissing(RuntimeError):
    """需要 key 的接口但没有 key —— 交给调用方降级，不当失败处理。"""


def _chunks(seq, size):
    for i in range(0, len(seq), size):
        yield seq[i:i + size]


def normalize_detail(raw: dict, source: str = "") -> dict:
    """把接口返回的一条 publishedfiledetails 归一成内部记录。"""
    tags = []
    for t in raw.get("tags") or []:
        name = (t.get("tag") or "").strip()
        if name and name not in tags:
            tags.append(name)
    return {
        "id": str(raw.get("publishedfileid", "")),
        "title": (raw.get("title") or "").strip(),
        "desc": strip_tags(raw.get("description") or raw.get("file_description") or ""),
        "tags": tags,
        "subs": int(raw.get("subscriptions") or 0),
        "lifetime_subs": int(raw.get("lifetime_subscriptions") or 0),
        "favs": int(raw.get("favorited") or 0),
        "views": int(raw.get("views") or 0),
        "updated": int(raw.get("time_updated") or 0),
        "created": int(raw.get("time_created") or 0),
        "size": int(raw.get("file_size") or 0),
        "appid": int(raw.get("consumer_app_id") or 0),
        "creator": str(raw.get("creator") or ""),
        "banned": bool(raw.get("banned")),
        "visibility": int(raw.get("visibility") or 0),
        "preview": raw.get("preview_url") or "",
        "source": source,
        "page": None,
    }


def fetch_details(ids, source: str = "api", log=None) -> tuple[dict, list]:
    """批量取物品详情（20 个一批）。返回 ({id: 记录}, [取不到的 id])。"""
    ids = [str(i) for i in ids if str(i).isdigit()]
    out, missing = {}, []
    for chunk in _chunks(ids, BATCH_SIZE):
        fields = {"itemcount": str(len(chunk))}
        for n, pid in enumerate(chunk):
            fields[f"publishedfileids[{n}]"] = pid
        data = net.post_form_json(DETAILS_API, fields, what="GetPublishedFileDetails", log=log)
        details = (data.get("response") or {}).get("publishedfiledetails") or []
        seen = set()
        for raw in details:
            pid = str(raw.get("publishedfileid", ""))
            seen.add(pid)
            if raw.get("result") == 1:
                out[pid] = normalize_detail(raw, source)
            else:
                missing.append(pid)
        for pid in chunk:
            if pid not in seen:
                missing.append(pid)
        if log:
            log(f"  详情批次 {len(chunk)} 条，成功 {sum(1 for p in chunk if p in out)} 条")
    return out, missing


def expand_collection(cid: str, log=None) -> list:
    """展开一个工坊合集，返回成员 ID 列表。"""
    fields = {"collectioncount": "1", "publishedfileids[0]": str(cid)}
    data = net.post_form_json(COLLECTION_API, fields, what="GetCollectionDetails", log=log)
    details = (data.get("response") or {}).get("collectiondetails") or []
    if not details:
        return []
    children = details[0].get("children") or []
    ids = [str(c.get("publishedfileid")) for c in children if c.get("publishedfileid")]
    if log:
        log(f"  合集 {cid} 展开出 {len(ids)} 个成员")
    return ids


def query_files(appid, key, page=1, per_page=30, search_text="", log=None) -> tuple[list, int]:
    """按订阅量排序查询工坊物品（需要 key）。返回 (记录列表, 总数)。"""
    if not key:
        raise ApiKeyMissing("QueryFiles 需要 STEAM_API_KEY")
    params = {
        "key": key,
        "appid": str(appid),
        "query_type": str(QUERY_TYPE_TOP_SUBS),
        "page": str(page),
        "numperpage": str(per_page),
        "return_short_description": "true",
        "return_tags": "true",
        "return_vote_data": "true",
        "strip_description_bbcode": "true",
    }
    if search_text:
        params["search_text"] = search_text
    url = QUERY_API + "?" + urllib.parse.urlencode(params)
    data = net.get_json(url, what="QueryFiles", log=log)
    resp = data.get("response") or {}
    items = []
    for raw in resp.get("publishedfiledetails") or []:
        rec = normalize_detail(raw, "query")
        rec["title"] = (raw.get("title") or "").strip()
        rec["desc"] = strip_tags(raw.get("short_description") or raw.get("file_description") or "")
        items.append(rec)
    return items, int(resp.get("total") or len(items))


def query_all(appid, key, per_page=30, limit=None, log=None) -> list:
    """翻页拉到底（--all），limit 为 None 表示不限。"""
    page, collected = 1, []
    while True:
        batch, total = query_files(appid, key, page=page, per_page=per_page, log=log)
        if not batch:
            break
        collected.extend(batch)
        if log:
            log(f"  第 {page} 页：{len(batch)} 条（累计 {len(collected)}/{total}）")
        if len(collected) >= total:
            break
        if limit and len(collected) >= limit:
            break
        page += 1
        time.sleep(0.4)
    return collected


def fetch_item_page(pid, log=None) -> dict | None:
    """拉物品页并解析；失败返回 None（页面只是补充信息，不阻断主流程）。

    2026-11-22 实测：默认那个 Chrome UA 从本机请求 `/sharedfiles/filedetails/` 会稳定
    429 Too Many Requests（连试 3 次、间隔 8 秒仍然 429），而 `curl/8.4.0` 的 UA 同一时刻
    直接 200。所以 429 时自动换 UA 再试一次，别再拿同一个 UA 白等。
    """
    url = ITEM_PAGE.format(pid)
    try:
        raw = net.get_text(url, what=f"物品页 {pid}", retries=2, log=log)
    except net.NetError as exc:
        if "429" not in str(exc):
            return None
        if log:
            log(f"  物品页 {pid} 被 429 限流，换 UA 再试一次")
        try:
            raw = net.get_text(url, headers=PAGE_UA_FALLBACK,
                               what=f"物品页 {pid}（备用 UA）", retries=1, log=log)
        except net.NetError:
            return None
    info = parse_item_page(raw)
    info["id"] = str(pid)
    return info


def browse_available(appid, log=None) -> tuple[bool, str]:
    """工坊列表页能不能匿名读。返回 (可用?, 说明)。"""
    url = BROWSE_PAGE.format(appid=appid, page=1)
    try:
        final, _status, raw = net.fetch(url, what="工坊列表页", retries=1, log=log)
    except net.NetError as exc:
        return False, f"列表页请求失败：{exc}"
    if "/workshop/browse" not in final:
        return False, ("创意工坊列表页现在匿名会被重定向到 /workshop（在 2026-11 用日本出口 IP "
                       "直连与代理都复现过），也就是说没有登录就拿不到整页列表。")
    if "filedetails/?id=" not in raw:
        return False, "列表页返回里没有物品链接（可能是空板块或页面改版）。"
    return True, ""


def store_app_name(appid, log=None) -> str:
    try:
        data = net.get_json(STORE_APP.format(appid=appid), what="商店接口", retries=2, log=log)
    except net.NetError:
        return ""
    entry = (data or {}).get(str(appid)) or {}
    if entry.get("success"):
        return (entry.get("data") or {}).get("name", "") or ""
    return ""
