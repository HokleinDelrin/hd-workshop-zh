"""中文需求 → 英文检索词 + 意图类别（离线兜底表）。

用途：`wish` 命令的 DeepSeek 通路不可用时（没 key / 超时 / 模型抽风），
退回这张表把「想要能自动分类整理仓库物品的」拆成
`sorting / storage / automation ...` 这样的英文检索词。

设计约束：
- 纯静态表，不联网、不猜。表里没有的中文一律不产出检索词（宁可少，不编）。
- 顺序敏感：长词优先匹配（「小地图」不能被「地图」抢走）。
- 表项 = (中文关键词, [英文检索词...], 意图类别)；英文第一个是首选查询词。
"""
from __future__ import annotations

import re

INTENT_QOL = "QoL"
INTENT_CONTENT = "内容扩展"
INTENT_VISUAL = "画面"
INTENT_TOOL = "工具"
INTENT_I18N = "汉化"
INTENTS = (INTENT_QOL, INTENT_CONTENT, INTENT_VISUAL, INTENT_TOOL, INTENT_I18N)

# (中文, [英文检索词], 意图)
TABLE = [
    # ---- 整理 / 界面 / 便利（QoL）
    ("整理", ["sorting", "organize"], INTENT_QOL),
    ("分类", ["sorting", "categorize"], INTENT_QOL),
    ("归类", ["sorting", "categories"], INTENT_QOL),
    ("排序", ["sorting", "sort"], INTENT_QOL),
    ("仓库", ["storage", "stash"], INTENT_QOL),
    ("储物", ["storage", "containers"], INTENT_QOL),
    ("背包", ["inventory"], INTENT_QOL),
    ("物品栏", ["inventory", "items"], INTENT_QOL),
    ("物品", ["items"], INTENT_QOL),
    ("自动", ["automation", "auto"], INTENT_QOL),
    ("一键", ["one click", "quick"], INTENT_QOL),
    ("快捷", ["hotkey", "quick"], INTENT_QOL),
    ("快捷键", ["hotkey", "keybind"], INTENT_QOL),
    ("界面", ["UI", "interface"], INTENT_QOL),
    ("提示", ["tooltip", "HUD"], INTENT_QOL),
    ("信息栏", ["HUD", "info"], INTENT_QOL),
    ("小地图", ["minimap"], INTENT_QOL),
    ("省事", ["quality of life"], INTENT_QOL),
    ("好用", ["quality of life"], INTENT_QOL),
    ("方便", ["quality of life"], INTENT_QOL),
    ("优化", ["optimization", "performance"], INTENT_QOL),
    ("性能", ["performance", "FPS"], INTENT_QOL),
    ("卡顿", ["performance", "FPS"], INTENT_QOL),
    ("存档", ["save"], INTENT_QOL),
    ("教程", ["tutorial", "guide"], INTENT_QOL),
    ("统计", ["statistics", "stats"], INTENT_QOL),
    # ---- 汉化
    ("汉化", ["translation", "chinese"], INTENT_I18N),
    ("中文", ["chinese", "translation"], INTENT_I18N),
    ("翻译", ["translation", "localization"], INTENT_I18N),
    ("字体", ["font"], INTENT_I18N),
    ("本地化", ["localization", "translation"], INTENT_I18N),
    # ---- 画面
    ("画面", ["graphics", "visual"], INTENT_VISUAL),
    ("画质", ["graphics", "visual"], INTENT_VISUAL),
    ("光影", ["shaders", "lighting"], INTENT_VISUAL),
    ("材质", ["textures", "retexture"], INTENT_VISUAL),
    ("贴图", ["textures", "retexture"], INTENT_VISUAL),
    ("模型", ["models"], INTENT_VISUAL),
    ("天气", ["weather"], INTENT_VISUAL),
    ("季节", ["seasons", "weather"], INTENT_VISUAL),
    ("写实", ["realistic", "realism"], INTENT_VISUAL),
    ("真实", ["realistic", "realism"], INTENT_VISUAL),
    ("沉浸", ["immersive", "immersion"], INTENT_VISUAL),
    # ---- 工具
    ("工具", ["tool", "utility"], INTENT_TOOL),
    ("管理器", ["manager", "tool"], INTENT_TOOL),
    ("编辑器", ["editor", "tool"], INTENT_TOOL),
    ("修改器", ["cheat", "editor"], INTENT_TOOL),
    ("调试", ["debug", "tool"], INTENT_TOOL),
    ("备份", ["backup", "tool"], INTENT_TOOL),
    ("日志", ["log", "debug"], INTENT_TOOL),
    # ---- 内容扩展
    ("武器", ["weapons", "guns"], INTENT_CONTENT),
    ("枪械", ["firearms", "guns"], INTENT_CONTENT),
    ("枪", ["guns"], INTENT_CONTENT),
    ("近战", ["melee"], INTENT_CONTENT),
    ("弹药", ["ammo", "ammunition"], INTENT_CONTENT),
    ("护甲", ["armor"], INTENT_CONTENT),
    ("装备", ["gear", "equipment"], INTENT_CONTENT),
    ("载具", ["vehicles", "cars"], INTENT_CONTENT),
    ("车辆", ["vehicles"], INTENT_CONTENT),
    ("汽车", ["cars", "vehicles"], INTENT_CONTENT),
    ("地图", ["map"], INTENT_CONTENT),
    ("城市", ["city", "town"], INTENT_CONTENT),
    ("建筑", ["building", "construction"], INTENT_CONTENT),
    ("建造", ["building", "construction"], INTENT_CONTENT),
    ("基地", ["base", "safehouse"], INTENT_CONTENT),
    ("安全屋", ["safehouse"], INTENT_CONTENT),
    ("僵尸", ["zombies"], INTENT_CONTENT),
    ("丧尸", ["zombies"], INTENT_CONTENT),
    ("怪物", ["monsters", "creatures"], INTENT_CONTENT),
    ("敌人", ["enemies", "NPC"], INTENT_CONTENT),
    ("同伴", ["companions", "followers"], INTENT_CONTENT),
    ("队友", ["companions", "followers"], INTENT_CONTENT),
    ("宠物", ["pets", "animals"], INTENT_CONTENT),
    ("动物", ["animals"], INTENT_CONTENT),
    ("食物", ["food", "cooking"], INTENT_CONTENT),
    ("烹饪", ["cooking"], INTENT_CONTENT),
    ("农业", ["farming", "crops"], INTENT_CONTENT),
    ("种植", ["farming", "crops"], INTENT_CONTENT),
    ("钓鱼", ["fishing"], INTENT_CONTENT),
    ("制作", ["crafting"], INTENT_CONTENT),
    ("合成", ["crafting", "recipes"], INTENT_CONTENT),
    ("配方", ["recipes"], INTENT_CONTENT),
    ("技能", ["skills"], INTENT_CONTENT),
    ("等级", ["levels", "progression"], INTENT_CONTENT),
    ("医疗", ["medical", "health"], INTENT_CONTENT),
    ("电力", ["electricity", "power"], INTENT_CONTENT),
    ("供水", ["plumbing", "water"], INTENT_CONTENT),
    ("衣物", ["clothing"], INTENT_CONTENT),
    ("剧情", ["story", "quest"], INTENT_CONTENT),
    ("任务", ["quest", "missions"], INTENT_CONTENT),
    ("多人", ["multiplayer", "co-op"], INTENT_CONTENT),
    ("联机", ["multiplayer"], INTENT_CONTENT),
    ("音效", ["sound", "audio"], INTENT_CONTENT),
    ("音乐", ["music"], INTENT_CONTENT),
]

# 意图优先级：词命中时按这个顺序判（越靠前越「具体」）
_INTENT_ORDER = (INTENT_I18N, INTENT_VISUAL, INTENT_TOOL, INTENT_QOL, INTENT_CONTENT)
_CLAUSE_SPLIT = re.compile(r"[，,。；;、！!？?\n]+")
_ASCII_WORD = re.compile(r"[A-Za-z][A-Za-z0-9'\-]*")


def lookup(text: str) -> list:
    """在表里找出出现在 text 里的所有词条，长词优先。返回 [(zh, [en], intent), ...]。"""
    text = text or ""
    hits, taken = [], []
    for zh, ens, intent in sorted(TABLE, key=lambda row: -len(row[0])):
        start = 0
        while True:
            idx = text.find(zh, start)
            if idx < 0:
                break
            span = range(idx, idx + len(zh))
            if not any(pos in taken for pos in span):
                hits.append((zh, list(ens), intent))
                taken.extend(span)
            start = idx + len(zh)
    # 按在原文里出现的先后排序，让「首要需求」排在前面
    order = {}
    for zh, _ens, _intent in hits:
        order.setdefault(zh, (text.find(zh), len(order)))
    hits.sort(key=lambda row: order[row[0]])
    return hits


def _clause_of(text: str, word: str) -> str:
    """取出包含 word 的那一小句原文，用作「用户原话对应哪一句」。"""
    for clause in _CLAUSE_SPLIT.split(text or ""):
        if word in clause.strip():
            return clause.strip()
    return (text or "").strip()


def detect_intent(text: str, hits=None) -> str:
    hits = lookup(text) if hits is None else hits
    found = {intent for _zh, _ens, intent in hits}
    for intent in _INTENT_ORDER:
        if intent in found:
            return intent
    return INTENT_CONTENT


def ascii_terms(text: str) -> list:
    """用户原话里本来就有的英文词（如「想要 EUP 那种」「中文补全 localization」）。"""
    out = []
    for word in _ASCII_WORD.findall(text or ""):
        low = word.lower()
        if len(low) >= 3 and low not in {"the", "and", "for", "with", "mod", "mods"}:
            if low not in out:
                out.append(low)
    return out


def parse(text: str, limit: int = 6) -> dict:
    """本地降级解析：中文需求 → {queries, intent, pairs, source, note}。"""
    hits = lookup(text or "")
    queries, pairs, seen = [], [], set()

    for zh, ens, _intent in hits:
        prim = ens[0]
        if prim.lower() not in seen:
            seen.add(prim.lower())
            queries.append(prim)
        pairs.append({"zh": _clause_of(text, zh), "en": prim, "via": zh})

    for word in ascii_terms(text):
        if word not in seen:
            seen.add(word)
            queries.append(word)
            pairs.append({"zh": (text or "").strip(), "en": word, "via": "原文英文词"})

    queries = queries[:limit]
    intent = detect_intent(text, hits)
    note = (f"本地 zh2en 同义词表命中 {len(hits)} 个词"
            + ("、".join(zh for zh, _e, _i in hits) if hits else ""))
    if not queries:
        # 一个都没命中：不瞎猜，直接用原句当检索词（英文场景才有意义，中文会空）
        note = "本地 zh2en 表没命中任何词，检索词为空"
    return {"queries": queries, "intent": intent, "pairs": pairs,
            "source": "local", "note": note, "hits": [zh for zh, _e, _i in hits]}


def table_size() -> int:
    return len(TABLE)
