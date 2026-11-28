"""本地缓存：把抓到过的物品记录落盘，下次无网/无 key 也能查。"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

CACHE_DIR = Path("out") / ".cache"


def _path(appid) -> Path:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    return CACHE_DIR / f"appid-{appid}.json"


def load(appid) -> list:
    path = _path(appid)
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text("utf-8"))
    except (OSError, ValueError):
        return []
    return data.get("records") or []


def save(appid, records) -> Path:
    old = {r["id"]: r for r in load(appid)}
    seq = records.values() if isinstance(records, dict) else records
    for rec in seq:
        old[rec["id"]] = rec
    payload = {"appid": str(appid), "saved_at": int(time.time()),
               "records": sorted(old.values(), key=lambda r: -int(r.get("subs") or 0))}
    path = _path(appid)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=1), "utf-8")
    os.replace(tmp, path)
    return path
