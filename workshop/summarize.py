"""中文摘要与「装不装」判定：全部规则化，只用抓到的字段，不做机器翻译。

原则
- 不编造中文意思：英文原文一律保留，放进反引号并标 [原文]。
- 只做两件事：(1) 把工坊常见套话映射成中文短语；(2) 用订阅量 / 更新日期 / 前置 / 兼容性给四档结论。
- 拿不到描述就说「没有描述，只有标题」，不用标题反推内容。
"""
from __future__ import annotations

import re
import time

VERDICT_SURE = "必装"
VERDICT_OPT = "可选"
VERDICT_TASTE = "看口味"
VERDICT_NO = "别装"

CJK = re.compile(r"[\u4e00-\u9fff]")

# 类别：先看标签、再看标题、最后才看描述；一律按整词匹配（\b），避免 "ui" 命 middle of words
CATEGORY_RULES = [
    ("前置框架/库", r"\b(librar(?:y|ies)|framework|api|core mod|dependency|mod options|common library|prerequisite)\b|前置"),
    ("翻译/汉化", r"\b(translation|translations|translate|translated|localization|localisation|language pack|language)\b|汉化"),
    ("界面/UI", r"\b(ui|hud|interface|menu|menus|tooltip|tooltips|overlay|sorting|panel)\b"),
    ("载具", r"\b(vehicle|vehicles|car|cars|truck|trucks|trailer|trailers|bike|boat|aircraft|tank)\b"),
    ("武器/装备", r"\b(weapon|weapons|gun|guns|rifle|pistol|melee|armor|armour|gear|ammo)\b"),
    ("地图/新区域", r"\b(map|maps|world|region|location|zone|biome|town|city|suburb)\b"),
    ("职业/技能", r"\b(occupation|profession|class|classes|perk|perks|skill|skills|trait|traits)\b"),
    ("生物/NPC/敌人", r"\b(zombie|zombies|npc|npcs|creature|monster|animal|animals|enemy|enemies)\b"),
    ("平衡/难度", r"\b(balance|balanced|difficulty|hardcore|nerf|nerfs|buff|buffs|rebalance)\b"),
    ("性能/优化", r"\b(performance|optimization|optimisation|fps|memory leak|lag|stutter)\b"),
    ("修复/补丁", r"\b(fix|fixes|fixed|patch|hotfix|bug|bugs|crash)\b"),
    ("动作/动画", r"\b(animation|animations|anim|action|actions|pose|poses)\b"),
    ("美术/贴图", r"\b(texture|textures|retexture|model|models|skin|skins|shader|hair|haircut)\b"),
    ("音频", r"\b(sound|sounds|music|audio|voice|sfx)\b"),
    ("玩法整合/大修", r"\b(overhaul|rework|expansion|gameplay|conversion|revamp)\b"),
    ("工具/管理器", r"\b(manager|loader|tool|tools|config|configuration|utility|editor)\b"),
    ("建造/物品", r"\b(building|craft|crafting|item|items|food|storage|furniture)\b"),
]

# 英文套话 -> 中文短语（只映射动作，不映射内容）
VERB_RULES = [
    (r"this (?:mod|addon|add-on|modification|pack)\s+(?:adds|add|introduces|brings)", "新增内容", "adds"),
    (r"\boverhaul(?:s|ing|ed)?\b", "整体重做", "overhaul"),
    (r"\brework(?:s|ed|ing)?\b", "重写机制", "rework"),
    (r"\breplac(?:e|es|ing|ed)\b|\bswap(?:s|ped)? out\b", "替换原版内容", "replace"),
    (r"\badds?\b|\badd(?:ing|ed)?\b", "新增", "add"),
    (r"\brebalanc(?:e|es|ed|ing)\b|\bbalance\b", "调整数值平衡", "balance"),
    (r"\bfix(?:es|ed|ing)?\b|\bbug ?fix", "修问题", "fix"),
    (r"\brequires?\b|\bdependenc(?:y|ies)\b|\bprerequisite\b", "需要前置/依赖", "requires"),
    (r"\bload order\b", "涉及加载顺序", "load order"),
    (r"\btranslat(?:e|ion|ed)\b|\blocali[sz](?:e|ation|ed)\b", "翻译/本地化", "translation"),
    (r"\bconfigur(?:e|able|ation)\b|\bsettings?\b", "带可配置项", "config"),
    (r"\bcompatib(?:le|ility)\b", "提到兼容性", "compatible"),
]

TAG_MAP = {
    "interface": "界面", "ui": "界面", "hud": "HUD 界面",
    "qol": "体验优化", "quality of life": "体验优化", "utility": "实用工具",
    "map": "地图", "maps": "地图", "building": "建造", "crafting": "制作",
    "items": "物品", "item": "物品", "food": "食物", "weapons": "武器", "weapon": "武器",
    "vehicle": "载具", "vehicles": "载具", "animation": "动作动画", "graphics": "画面",
    "textures": "贴图", "sound": "音效", "music": "音乐",
    "translation": "翻译", "translations": "翻译", "localization": "本地化",
    "library": "前置库", "framework": "框架", "tools": "工具", "management": "管理",
    "balance": "平衡", "difficulty": "难度", "zombies": "僵尸", "zombie": "僵尸",
    "npc": "NPC", "characters": "角色", "occupation": "职业", "profession": "职业",
    "gameplay": "玩法", "mechanics": "机制", "server": "服务器", "multiplayer": "联机",
    "performance": "性能", "optimization": "优化", "standalone": "可单独使用",
    "build 42": "版本 Build 42", "build 41": "版本 Build 41", "b42": "版本 B42", "b41": "版本 B41",
    "realism": "拟真", "immersion": "沉浸感", "overhaul": "大修", "retexture": "重绘贴图",
    "weapons and items": "武器与物品", "miscellaneous": "杂项", "models": "模型",
}

PREREQ_TEXT = re.compile(
    r"(?i)\b(?:requires?|required|depends on|needs?)\b[^.\n]{0,80}"
    r"\b(?:mod|workshop|mods?|item|pack)\b")
PREREQ_API = re.compile(r"(?i)\brequired items?\b")


def _fmt_int(n) -> str:
    try:
        return f"{int(n):,}"
    except (TypeError, ValueError):
        return "0"


def _fmt_date(ts, now=None) -> str:
    if not ts:
        return "未知"
    return time.strftime("%Y-%m-%d", time.localtime(int(ts)))


def _days_since(ts, now=None) -> int | None:
    if not ts:
        return None
    now = now or time.time()
    return max(0, int((now - int(ts)) // 86400))


def detect_category(rec) -> tuple[str, list]:
    """命中类别 + 依据。顺序固定：标签 > 标题 > 描述，先命中的算数。"""
    groups = [
        ("标签", " ".join(t.lower() for t in rec.get("tags") or [])),
        ("标题", (rec.get("title") or "").lower()),
        ("描述", (rec.get("desc") or "").lower()),
    ]
    for where, text in groups:
        if not text.strip():
            continue
        for name, pattern in CATEGORY_RULES:
            m = re.search(pattern, text, re.I)
            if m:
                return name, [f"{where}命中 `{m.group(0)}`"]
    return "未分类", ["标题/标签/描述里没有命中任何类别关键词"]


def detect_verbs(rec) -> list:
    blob = (rec.get("title") or "") + "\n" + (rec.get("desc") or "")
    hits, seen = [], set()
    for pattern, zh, key in VERB_RULES:
        if key in seen:
            continue
        if re.search(pattern, blob, re.I):
            hits.append(zh)
            seen.add(key)
    return hits


def map_tags(tags) -> tuple[list, list]:
    zh, raw = [], []
    for tag in tags or []:
        key = tag.strip().lower()
        if key in TAG_MAP:
            if TAG_MAP[key] not in zh:
                zh.append(TAG_MAP[key])
        else:
            raw.append(tag)
    return zh, raw


def first_readable_line(desc: str, limit: int = 120) -> str:
    """描述开头常常是图片/链接；挑第一条有实词的行，挑不到就返回空。"""
    for raw_line in (desc or "").split("\n"):
        line = re.sub(r"\s+", " ", raw_line).strip()
        if not line:
            continue
        if re.match(r"^https?://", line, re.I):
            continue
        if len(re.findall(r"[A-Za-z\u4e00-\u9fff]{3,}", line)) >= 3:
            return line[:limit]
    return ""


def analyze(rec: dict, page: dict | None = None, now: float | None = None) -> dict:
    """生成三行摘要 + 四档结论。rec 来自 steam.normalize_detail，page 来自 parse.parse_item_page。"""
    now = now or time.time()
    page = page or {}
    title = (rec.get("title") or "").strip()
    desc = (rec.get("desc") or "").strip()
    subs = int(rec.get("subs") or 0)
    days = _days_since(rec.get("updated"), now)
    tags = rec.get("tags") or []
    zh_tags, raw_tags = map_tags(tags)
    category, cat_evidence = detect_category(rec)
    verbs = detect_verbs(rec)

    required_ids = page.get("required_ids") or []
    requires_dlc = bool(page.get("requires_dlc"))
    incompatible = page.get("incompatible_hits") or []
    prereq_by_text = bool(PREREQ_TEXT.search(desc)) or bool(PREREQ_API.search(desc))

    # ①这是什么
    if not desc:
        line1 = f"①这是什么：{category}；**没有描述，只有标题**（抓到的原文标题：`{title}` [原文]）"
    else:
        head = first_readable_line(desc)
        if not head:
            line1 = (f"①这是什么：{category}（依据：{'；'.join(cat_evidence)}）；"
                     f"描述里只有图片/链接，没有可读文字")
        else:
            line1 = (f"①这是什么：{category}（依据：{'；'.join(cat_evidence)}）；"
                     f"描述开头原文 `{head}` [原文]")

    # ②改了哪部分
    bits = []
    if zh_tags:
        bits.append("标签指向 " + "、".join(zh_tags))
    if verbs:
        bits.append("描述里的动作词 → " + "、".join(verbs))
    if raw_tags:
        bits.append("未收录标签保留原文：" + "、".join(f"`{t}`" for t in raw_tags[:4]))
    if required_ids:
        bits.append(f"页面列了 {len(required_ids)} 个前置物品")
    if requires_dlc:
        bits.append("标注需要 DLC")
    if not bits:
        bits.append("没有标签也没有可识别的动作词，只能按标题判断" if title else "无可用字段")
    line2 = "②改了游戏的哪部分：" + "；".join(bits)

    # ③值不值得装
    subs_tier = ("高" if subs >= 100_000 else
                 "中" if subs >= 20_000 else
                 "偏低" if subs >= 5_000 else "低")
    if days is None:
        fresh = "更新日期未知"
    elif days <= 180:
        fresh = "半年内更新"
    elif days <= 365:
        fresh = "一年内更新"
    elif days <= 1095:
        fresh = "三年内更新"
    elif days <= 1460:
        fresh = "四年内更新"
    else:
        fresh = "四年以上没更新"

    verdict, why = _classify(subs, subs_tier, days, fresh, required_ids, requires_dlc,
                             incompatible, prereq_by_text, rec, page)
    reasons = [f"订阅 {_fmt_int(subs)}（{subs_tier}）",
               f"最后更新 {_fmt_date(rec.get('updated'))}（{fresh}）",
               "无前置模组" if not required_ids else f"要求 {len(required_ids)} 个前置模组",
               "未标注不兼容" if not incompatible else "描述里提到不兼容：" + "；".join(incompatible[:2])]
    if requires_dlc:
        names = page.get("dlc_titles") or []
        reasons.append("要求 DLC" + (f"：{'、'.join(names[:2])}" if names else ""))
    line3 = f"③值不值得装：**{verdict}** —— 判据：{'；'.join(reasons)}"

    return {
        "id": rec.get("id", ""),
        "title": title,
        "category": category,
        "lines": [line1, line2, line3],
        "verdict": verdict,
        "verdict_reason": why,
        "reasons": reasons,
        "subs": subs,
        "subs_tier": subs_tier,
        "updated": rec.get("updated", 0),
        "days": days,
        "fresh": fresh,
        "tags_zh": zh_tags,
        "tags_raw": raw_tags,
        "required_ids": required_ids,
        "requires_dlc": requires_dlc,
        "incompatible": incompatible,
        "oneline": _oneline(category, verbs, zh_tags, desc),
        "show_cmd": f"python -m workshop show {rec.get('id','')}",
    }


def _classify(subs, subs_tier, days, fresh, required_ids, requires_dlc, incompatible,
              prereq_by_text, rec, page) -> tuple[str, str]:
    """四档判定。每条判据都要能一句话说清，避免"感觉不错所以推荐"。"""
    if rec.get("banned"):
        return VERDICT_NO, "已被 Steam 封禁"
    if rec.get("visibility", 0) != 0:
        return VERDICT_NO, "作者设成了隐藏/私有，订不到"
    if incompatible and (days or 0) > 730:
        return VERDICT_NO, "描述里写明不兼容，且两年以上没更新"
    if days is not None and days > 2555:
        return VERDICT_NO, "七年以上没更新，基本跟不上现在的游戏版本"
    if days is not None and days > 1460:
        return VERDICT_TASTE, "四年以上没更新：还能不能用取决于你玩的是哪个版本"

    has_prereq = bool(required_ids) or prereq_by_text
    if subs_tier == "高" and days is not None and days <= 548 and not has_prereq and not requires_dlc:
        return VERDICT_SURE, "订阅高、一年半内更新过、不依赖别的前置"
    if subs_tier in ("高", "中") and days is not None and days <= 548:
        if has_prereq:
            return VERDICT_OPT, "订阅和更新都够，但要先装前置模组"
        if requires_dlc:
            return VERDICT_OPT, "订阅够，但要求 DLC"
        return VERDICT_OPT, "订阅与更新都在中上，但不是非装不可"
    if subs_tier in ("高", "中") and days is not None and days <= 1095:
        return VERDICT_OPT, "订阅够高，但更新不算新"
    if has_prereq and subs >= 5_000:
        return VERDICT_OPT, "需要前置，但订阅量说明有人在用"
    return VERDICT_TASTE, "订阅量或更新频率都不足以判断，属于口味问题"


def _oneline(category, verbs, zh_tags, desc) -> str:
    """表格里那列「一句话它改了什么」：类别打头，动作词跟后面。"""
    if category != "未分类":
        return f"{category}·{verbs[0]}" if verbs else category
    if verbs:
        return verbs[0]
    if zh_tags:
        return zh_tags[0]
    return "只有标题，描述没抓到" if not desc else "描述里没有可识别的动作词，需看原文"


def group_of(verdict: str) -> str:
    return {VERDICT_SURE: "推荐装", VERDICT_NO: "跳过"}.get(verdict, "可选")
