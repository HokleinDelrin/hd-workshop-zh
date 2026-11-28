"""解析层：从工坊物品页 HTML 里抽「能用事实」，不做任何翻译猜测。

只抽这些字段（都存在页面上，抽不到就是抽不到，调用方必须明说）：
  title / description / tags / author / required_ids / requires_dlc /
  incompatible_hits / preview_count / updated_label
"""
from __future__ import annotations

import html as htmllib
import re
import urllib.parse

TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"[ \t\u00a0]+")
BLANK_RE = re.compile(r"\n{3,}")
# Steam 描述里混着 BBCode，不剥掉会把 [url=...] 一起喷到报告里
BBCODE_RE = re.compile(
    r"\[/?(?:b|i|u|s|strike|h1|h2|h3|list|olist|\*|quote|code|pre|noparse|url|img|hr|table|tr|td|th)\b[^\]]*\]",
    re.I)


def clean_bbcode(text: str) -> str:
    return BBCODE_RE.sub("", text or "")

_ID_PATTERNS = [
    re.compile(r"filedetails/?\?id=(\d{5,})", re.I),
    re.compile(r"filedetails(?:%2F|\/)%3Fid(?:%3D|=)(\d{5,})", re.I),
    re.compile(r"/changelog/(\d{5,})"),
    re.compile(r"/comments/(\d{5,})"),
    re.compile(r"\b(\d{8,})\b"),
]


def extract_id(text: str) -> str | None:
    """从编号 / 完整链接 / 搜索结果里的一串字里取出工坊物品 ID。"""
    if not text:
        return None
    text = text.strip()
    for pat in _ID_PATTERNS:
        m = pat.search(text)
        if m:
            return m.group(1)
    return None


def strip_tags(raw: str) -> str:
    if not raw:
        return ""
    raw = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", raw)
    raw = re.sub(r"(?i)<br\s*/?>", "\n", raw)
    raw = re.sub(r"(?i)</p>", "\n", raw)
    raw = TAG_RE.sub(" ", raw)
    raw = htmllib.unescape(raw)
    raw = clean_bbcode(raw)
    raw = raw.replace("\r\n", "\n").replace("\r", "\n")
    lines = [WS_RE.sub(" ", ln).strip() for ln in raw.split("\n")]
    return BLANK_RE.sub("\n\n", "\n".join(ln for ln in lines if ln != "")).strip()


def truncate(text: str, limit: int = 500) -> str:
    text = (text or "").strip()
    if len(text) <= limit:
        return text
    return text[:limit].rstrip() + "…"


def _first(pattern: str, raw: str, group: int = 1, flags=re.S | re.I) -> str:
    m = re.search(pattern, raw, flags)
    return strip_tags(m.group(group)) if m else ""


def parse_item_page(raw: str) -> dict:
    """解析工坊物品页。抽不到的字段返回空值，不编。"""
    if not raw:
        return {}

    title = _first(r'<div[^>]*class="[^"]*workshopItemTitle[^"]*"[^>]*>(.*?)</div>', raw)
    if not title:
        title = _first(r"<title>(.*?)</title>", raw)
        title = re.sub(r"^\s*Steam (?:Community|Workshop)\s*::\s*", "", title).strip()

    desc = _first(r'<div[^>]*class="[^"]*workshopItemDescription[^"]*"[^>]*>(.*?)</div>\s*</div>', raw)
    if not desc:
        desc = _first(r'<div[^>]*id="highlightContent"[^>]*>(.*?)</div>', raw)

    author = _first(r'<div[^>]*class="[^"]*workshopItemAuthorName[^"]*"[^>]*>(.*?)</div>', raw)
    if not author:
        m = re.search(r'(?is)workshopItemAuthorName.{0,400}?<a[^>]*>([^<]{1,60})</a>', raw)
        author = strip_tags(m.group(1)) if m else ""

    tags = []
    for m in re.finditer(r"requiredtags(?:%5B%5D|\[\])=([^\"&']+)", raw, re.I):
        name = urllib.parse.unquote_plus(m.group(1))
        if name and name not in tags:
            tags.append(name)

    # 前置模组：页面「Required items」区块里列出的其它工坊物品
    required_ids: list[str] = []
    m = re.search(r"(?is)(required items.{0,4000}?)(?:</div>\s*</div>\s*</div>|$)", raw)
    if m:
        for hit in re.findall(r"filedetails/?\?id=(\d{5,})", m.group(1)):
            if hit not in required_ids:
                required_ids.append(hit)
    elif re.search(r"(?i)this item requires all of the following", raw):
        required_ids = []

    requires_dlc = bool(re.search(
        r"(?i)requires? (?:the )?(?:following )?dlc|required dlc|associated dlc", raw))
    dlc_titles = []
    for m in re.finditer(r'(?i)data-ds-appid="(\d+)"[^>]*>([^<]{2,80})<', raw):
        name = strip_tags(m.group(2))
        if name and name not in dlc_titles:
            dlc_titles.append(name)

    hits = []
    for m in re.finditer(
            r"(?i)(incompatible with[^.<\n]{0,80}|not compatible with[^.<\n]{0,80}|"
            r"no longer (?:works?|supported)[^.<\n]{0,60}|broken (?:after|since)[^.<\n]{0,60}|"
            r"does not work with[^.<\n]{0,60})", desc or ""):
        snippet = strip_tags(m.group(1))
        if snippet and snippet not in hits:
            hits.append(snippet)

    preview_count = len(set(re.findall(r"(?i)sharedfiles/previewimages/[^\"'\s)]+", raw)))
    if not preview_count:
        preview_count = len(set(re.findall(r"(?i)steamusercontent[^\"'\s]+ugc/[^\"'\s]+", raw)))

    updated_label = ""
    m = re.search(r"(?is)<td[^>]*>\s*(?:Updated|更新日期)\s*</td>\s*<td[^>]*>(.*?)</td>", raw)
    if m:
        updated_label = strip_tags(m.group(1))

    posted_label = ""
    m = re.search(r"(?is)<td[^>]*>\s*(?:Posted|创建日期)\s*</td>\s*<td[^>]*>(.*?)</td>", raw)
    if m:
        posted_label = strip_tags(m.group(1))

    return {
        "title": title,
        "description": desc,
        "author": author,
        "tags": tags,
        "required_ids": required_ids,
        "requires_dlc": requires_dlc,
        "dlc_titles": dlc_titles,
        "incompatible_hits": hits,
        "preview_count": preview_count,
        "updated_label": updated_label,
        "posted_label": posted_label,
    }
