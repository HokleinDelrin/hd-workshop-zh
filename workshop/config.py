"""hotkey 模式的配置：%APPDATA%\\WorkshopZh\\config.json。

原则：文件坏了不许让程序起不来 —— 缺字段补默认、类型不对改回默认、整份 JSON 坏掉就用默认。
"""
from __future__ import annotations

import json
import os
from pathlib import Path

DEFAULTS = {
    "hotkey": "Ctrl+Alt+W",
    "fallback_hotkeys": ["Ctrl+Shift+W", "Ctrl+Alt+Shift+W"],
    "width": 520,
    "height": 360,
    "autostart": False,                # 默认不写开机自启；显式 autostart on 或配置 true 才尝试写
    "appid": "108600",
    "topmost": True,
    "clipboard": True,                 # 复制工坊链接就自动查（false = 退回手动粘）
    "clipboard_dedupe_seconds": 600,   # 同一 ID 在这段时间内不重复触发
    "clipboard_poll_ms": 300,          # 轮询间隔（需求给的区间是 200–500）
}

_SIZE_RANGE = {"width": (360, 1200), "height": (240, 900),
               "clipboard_dedupe_seconds": (0, 86400),
               "clipboard_poll_ms": (100, 2000)}


def config_dir() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
    return Path(base) / "WorkshopZh"


def config_path() -> Path:
    return config_dir() / "config.json"


def _clean_hotkeys(value, fallback):
    items = value if isinstance(value, list) else []
    out = [v.strip() for v in items if isinstance(v, str) and v.strip()]
    return out or list(fallback)


def _clean(data: dict) -> dict:
    """只认 DEFAULTS 里的键，类型不对就回落默认值。"""
    cfg = dict(DEFAULTS)
    cfg["fallback_hotkeys"] = list(DEFAULTS["fallback_hotkeys"])
    if not isinstance(data, dict):
        return cfg
    hotkey = data.get("hotkey")
    if isinstance(hotkey, str) and hotkey.strip():
        cfg["hotkey"] = hotkey.strip()
    cfg["fallback_hotkeys"] = _clean_hotkeys(data.get("fallback_hotkeys"),
                                              DEFAULTS["fallback_hotkeys"])
    for key, (low, high) in _SIZE_RANGE.items():
        try:
            value = int(data.get(key, DEFAULTS[key]))
        except (TypeError, ValueError):
            value = DEFAULTS[key]
        cfg[key] = max(low, min(high, value))
    for key in ("autostart", "topmost", "clipboard"):
        cfg[key] = bool(data.get(key, DEFAULTS[key]))
    appid = str(data.get("appid", DEFAULTS["appid"]) or DEFAULTS["appid"]).strip()
    cfg["appid"] = appid or DEFAULTS["appid"]
    return cfg


def load_config(path=None) -> dict:
    """读不到 / 解析失败 / 类型乱来，都返回一份能用的配置。"""
    target = Path(path) if path else config_path()
    try:
        raw = target.read_text("utf-8")
    except (OSError, UnicodeDecodeError):
        return dict(DEFAULTS)
    try:
        data = json.loads(raw)
    except (ValueError, TypeError):
        return dict(DEFAULTS)
    return _clean(data)


def save_config(cfg: dict, path=None) -> Path:
    target = Path(path) if path else config_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(_clean(cfg), ensure_ascii=False, indent=2), "utf-8")
    return target


def ensure_config(path=None) -> Path:
    """第一次跑时把默认配置落盘，方便用户手改热键。"""
    target = Path(path) if path else config_path()
    if not target.exists():
        save_config(load_config(target), target)
    return target
