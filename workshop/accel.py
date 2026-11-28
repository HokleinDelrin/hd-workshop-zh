"""热键字符串 ↔ Win32 修饰键 / 虚拟键码。纯函数，不碰 Win32 API，方便离线测试。

对外三件事：
  parse_accel("Ctrl+Alt+W")   -> (MOD_CONTROL|MOD_ALT, 0x57)
  format_accel(mods, vk)      -> "Ctrl+Alt+W"
  pick_registration(...)      -> 依次试「热键组合 × HotKey ID」，返回第一个注册成功的组合
"""
from __future__ import annotations

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000

# RegisterHotKey 的 id 是 0x0000–0xBFFF 的整数；同一进程内不能重复，
# 两个实例抢同一个组合会返回 ERROR_HOTKEY_ALREADY_REGISTERED(1409)。
HOTKEY_BASE_ID = 0x5753            # 'W''S'，认得出是我们的
HOTKEY_ID_COUNT = 8                # 最多往后顺延 8 个 id

MOD_ORDER = ((MOD_CONTROL, "Ctrl"), (MOD_ALT, "Alt"), (MOD_SHIFT, "Shift"), (MOD_WIN, "Win"))

_MOD_ALIASES = {
    "ctrl": MOD_CONTROL, "control": MOD_CONTROL, "ctl": MOD_CONTROL,
    "控制": MOD_CONTROL, "控制键": MOD_CONTROL,
    "alt": MOD_ALT, "option": MOD_ALT, "opt": MOD_ALT, "menu": MOD_ALT, "换挡": MOD_ALT,
    "shift": MOD_SHIFT, "shft": MOD_SHIFT, "上档": MOD_SHIFT,
    "win": MOD_WIN, "windows": MOD_WIN, "super": MOD_WIN, "meta": MOD_WIN, "cmd": MOD_WIN,
}

_VK_NAMES = {
    "space": 0x20, "spacebar": 0x20, "tab": 0x09,
    "esc": 0x1B, "escape": 0x1B, "enter": 0x0D, "return": 0x0D,
    "insert": 0x2D, "ins": 0x2D, "delete": 0x2E, "del": 0x2E,
    "home": 0x24, "end": 0x23, "pageup": 0x21, "pgup": 0x21,
    "pagedown": 0x22, "pgdn": 0x22,
    "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27,
    "minus": 0xBD, "equals": 0xBB, "comma": 0xBC, "period": 0xBE,
    "semicolon": 0xBA, "slash": 0xBF, "backslash": 0xDC, "grave": 0xC0,
}


class AccelError(ValueError):
    """热键字符串写得不对（配置里手改坏了就走这里）。"""


def _vk_from_token(token: str):
    token = token.strip()
    if not token:
        return None
    upper = token.upper()
    if len(upper) == 1 and (upper.isalpha() or upper.isdigit()):
        return ord(upper)
    if upper.startswith("F") and upper[1:].isdigit():
        n = int(upper[1:])
        return 0x70 + n - 1 if 1 <= n <= 24 else None
    return _VK_NAMES.get(token.lower())


def parse_accel(text) -> tuple:
    """'Ctrl+Alt+W' -> (mods, vk)。任意大小写、允许空格、中文修饰名。"""
    if not isinstance(text, str) or not text.strip():
        raise AccelError("热键不能为空")
    mods, vk = 0, None
    for raw in text.replace(" ", "").replace("－", "-").split("+"):
        if not raw:
            continue
        key = raw.strip().lower()
        if key in _MOD_ALIASES:
            mods |= _MOD_ALIASES[key]
            continue
        found = _vk_from_token(raw)
        if not found:
            raise AccelError(f"认不出这个键：{raw!r}（可用 A-Z、0-9、F1-F24、Space、Esc、Enter 等）")
        if vk is not None:
            raise AccelError(f"一个热键只能有一个主键，这里给了两个：{text!r}")
        vk = found
    if vk is None:
        raise AccelError(f"缺少主键（只有修饰键）：{text!r}")
    return mods, vk


def _vk_name(vk: int) -> str:
    if 0x41 <= vk <= 0x5A:
        return chr(vk)
    if 0x30 <= vk <= 0x39:
        return chr(vk)
    if 0x70 <= vk <= 0x87:
        return f"F{vk - 0x70 + 1}"
    for name, code in _VK_NAMES.items():
        if code == vk:
            return name.capitalize()
    return f"0x{vk:02X}"


def format_accel(mods: int, vk: int) -> str:
    """(mods, vk) -> 'Ctrl+Alt+W'，顺序固定，方便回显和比较。"""
    parts = [name for flag, name in MOD_ORDER if mods & flag]
    parts.append(_vk_name(int(vk)))
    return "+".join(parts)


def candidate_ids(base: int = HOTKEY_BASE_ID, count: int = HOTKEY_ID_COUNT) -> list:
    """id 冲突时的顺延序列；0x0000 和 0xBFFF 以上不能用，这里只做常规区间裁剪。"""
    count = max(1, int(count))
    return [i for i in range(base, base + count) if 0 < i <= 0xBFFF]


def pick_registration(accels, register_fn, base_id: int = HOTKEY_BASE_ID,
                      count: int = HOTKEY_ID_COUNT):
    """逐个试 (热键组合 × id)，返回第一个注册成功的 (accel_text, hotkey_id, mods, vk)。

    register_fn(mods, vk, hotkey_id) -> bool。全失败返回 None（交给调用方提示）。
    """
    ids = candidate_ids(base_id, count)
    for text in accels:
        text = (text or "").strip() if isinstance(text, str) else ""
        if not text:
            continue
        try:
            mods, vk = parse_accel(text)
        except AccelError:
            continue
        for hotkey_id in ids:
            if register_fn(mods, vk, hotkey_id):
                return text, hotkey_id, mods, vk
    return None


def accel_list(cfg: dict) -> list:
    """配置里的主热键 + 备选热键，去重保序，坏条目跳过。"""
    out = []
    for text in [cfg.get("hotkey")] + list(cfg.get("fallback_hotkeys") or []):
        if not isinstance(text, str) or not text.strip() or text in out:
            continue
        try:
            parse_accel(text)
        except AccelError:
            continue
        out.append(text)
    return out or ["Ctrl+Alt+W"]
