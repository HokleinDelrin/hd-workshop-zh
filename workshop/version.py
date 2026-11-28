"""游戏当前版本从哪来：三条通路实测 + 把工坊标签里的版本号读出来。

2026-11-22 从本机直连实测（appid 108600 / Project Zomboid）：

  1) api.steamcmd.net/v1/info/<appid>            HTTP 200，10 KB
     → data.<appid>.depots.branches.{public,42.19,42.21,legacy41,pre-release}
       每个分支有 buildid / timebuildupdated / timeupdated，多数带 description（"Build 42.19.2"）
       这是唯一能同时拿到「版本号」和「最近构建时间」的通路 → 主通路
  2) ISteamApps/UpToDateCheck/v1?appid=&version=0  HTTP 200，167 B
     → {"success":true,"up_to_date":false,"version_is_listable":false,
        "required_version":1000,"message":"Client or server has uses outdated version of the game"}
       version=0 是故意传的假版本，所以 up_to_date 必为 false；
       返回里只有 required_version（整型，不是语义版本）→ **拿不到"42.x"这种版本号**，
       只当成「appid 有效 + 接口连通」的读数，不参与适配判定
  3) 工坊物品 tags 里的版本标签（"B41" / "Build 42" / "42.x"）→ 模组侧读数，不是游戏侧读数

结论：游戏侧用 1)；2) 只做连通性读数；3) 用来和 1) 的主版本号对撞。
任一路失败都原样写进 routes，不在报告里猜。

判定优先级（`wish.fit` 实现，2026-11-22 更正：早期版本让时间压过标签，把订阅量最高、
标签又写着当前版本的 QoL 基础包判成「待观察」，是错判）：

  1. 标签写了当前主版本（如 Build 42，当前 42）→ **适配**；时间只作附注，不进判档
  2. 标签只有旧主版本（只有 Build 41，当前 42）→ **可能不适配**，理由写标签，不看时间
  3. 标签与当前版本互相矛盾（同时有 42 和 43、或只有 43）→ **待观察**，两边读数都列出
  4. 没有版本标签 → 才用时间，阈值 180 天，措辞「未标注版本；最近更新 X 天前」
     —— 只是「早于游戏构建」不算异常（59 天这种照旧适配）
  5. 缺前置单独一行「缺前置：X」，不混进适配档
"""
from __future__ import annotations

import re

from . import net

STEAMCMD = "https://api.steamcmd.net/v1/info/{appid}"
UPTODATE = ("https://api.steampowered.com/ISteamApps/UpToDateCheck/v1/"
            "?appid={appid}&version=0")

_VERSION_IN_TEXT = re.compile(r"(\d{1,2}\.\d{1,2}(?:\.\d{1,2})?)")
_TAG_B = re.compile(r"(?i)\bb\s*(\d{1,2})\b")
_TAG_BUILD = re.compile(r"(?i)\bbuild\s*(\d{1,2})")
_TAG_NUM = re.compile(r"^\s*(\d{1,2})(?:\.[0-9x]+)?\s*$")


def _branches(depots) -> list:
    out = []
    for name, body in ((depots or {}).get("branches") or {}).items():
        body = body if isinstance(body, dict) else {}
        desc = str(body.get("description") or "")
        label = ""
        m = _VERSION_IN_TEXT.search(desc)
        if m:
            label = m.group(1)
        else:
            m = _VERSION_IN_TEXT.search(name)
            if m:
                label = m.group(1)
        out.append({
            "name": name,
            "label": label,
            "desc": desc,
            "build_id": str(body.get("buildid") or ""),
            "built_at": int(body.get("timebuildupdated") or 0),
            "updated_at": int(body.get("timeupdated") or 0),
        })
    return out


def _pick_current(branches: list) -> dict:
    """选「当前版本」：public 分支同 buildid 的带号分支 > 带号分支里构建最晚的。"""
    if not branches:
        return {}
    public = next((b for b in branches if b["name"] == "public"), {})
    labeled = [b for b in branches if b["label"]]
    same = [b for b in labeled if b["build_id"] and b["build_id"] == public.get("build_id")]
    if same:
        return max(same, key=lambda b: (b["built_at"], b["updated_at"]))
    if labeled:
        return max(labeled, key=lambda b: (b["built_at"], b["updated_at"]))
    return public


def major_of(label: str) -> int:
    m = re.match(r"(\d{1,2})", label or "")
    return int(m.group(1)) if m else 0


def probe(appid, *, log=None) -> dict:
    """实测两条版本通路，返回读数（不抛异常：失败也把原因写进 routes）。"""
    result = {
        "ok": False,
        "label": "", "major": 0, "branch": "",
        "build_id": "", "built_at": 0, "updated_at": 0,
        "branches": [], "routes": [], "notes": [],
    }

    # ---- 通路 1：steamcmd.net
    try:
        data = net.get_json(STEAMCMD.format(appid=appid), what="steamcmd.net", retries=2, log=log)
        app = ((data or {}).get("data") or {}).get(str(appid)) or {}
        branches = _branches(app.get("depots"))
        current = _pick_current(branches)
        if current:
            public = next((b for b in branches if b["name"] == "public"), current)
            result.update({
                "ok": True,
                "branches": branches,
                "label": current["label"],
                "major": major_of(current["label"]),
                "branch": current["name"],
                "build_id": public.get("build_id") or current["build_id"],
                "built_at": public.get("built_at") or current["built_at"],
                "updated_at": public.get("updated_at") or current["updated_at"],
            })
            result["routes"].append({
                "name": "api.steamcmd.net/v1/info",
                "ok": True,
                "detail": (f"HTTP 200；{len(branches)} 个分支；"
                           f"public buildid={public.get('build_id') or '无'}"
                           f"（构建 {public.get('built_at') or 0} / 上线 {public.get('updated_at') or 0}）；"
                           f"带版本号分支 {len([b for b in branches if b['label']])} 个"),
            })
            if not public.get("label") and current["label"]:
                result["notes"].append(
                    f"public 分支本身没写版本号，按同仓最新带号分支 {current['name']}"
                    f"（{current['label']}）判当前版本")
        else:
            result["routes"].append({"name": "api.steamcmd.net/v1/info", "ok": False,
                                     "detail": "HTTP 200 但 depots.branches 为空"})
    except net.NetError as exc:
        result["routes"].append({"name": "api.steamcmd.net/v1/info", "ok": False,
                                 "detail": f"失败：{exc}"})
    except (ValueError, TypeError, AttributeError) as exc:
        result["routes"].append({"name": "api.steamcmd.net/v1/info", "ok": False,
                                 "detail": f"返回结构不对：{type(exc).__name__}: {exc}"})

    # ---- 通路 2：UpToDateCheck（只当连通性读数）
    try:
        data = net.get_json(UPTODATE.format(appid=appid), what="UpToDateCheck", retries=2, log=log)
        resp = (data or {}).get("response") or {}
        result["routes"].append({
            "name": "ISteamApps/UpToDateCheck",
            "ok": bool(resp.get("success")),
            "detail": (f"success={resp.get('success')} up_to_date={resp.get('up_to_date')} "
                       f"required_version={resp.get('required_version')} "
                       f"message={resp.get('message')!r}"
                       f"（version=0 是故意传的假版本，只有整型 required_version，拿不到语义版本号）"),
        })
    except net.NetError as exc:
        result["routes"].append({"name": "ISteamApps/UpToDateCheck", "ok": False,
                                 "detail": f"失败：{exc}"})

    return result


def tag_versions(tags) -> list:
    """从工坊标签里读版本标签：B41 / Build 42 / "42" → ['41'] / ['42']。"""
    out = []
    for tag in tags or []:
        tag = str(tag).strip()
        for pat in (_TAG_B, _TAG_BUILD, _TAG_NUM):
            m = pat.search(tag)
            if m:
                val = m.group(1)
                if val not in out:
                    out.append(val)
                break
    return out
