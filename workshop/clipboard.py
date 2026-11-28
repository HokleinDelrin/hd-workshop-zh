"""从剪贴板里认出工坊链接：Win32 剪贴板轮询 + 内容变化才检查 + 同一 ID 冷却期内不重复触发。

为什么用轮询而不是 `AddClipboardFormatListener`
- 监听要挂隐藏窗口收 `WM_CLIPBOARDUPDATE`，而本项目的消息窗口跑在另一个线程里、还兼着
  全局热键和托盘回调，多挂一个格式监听会把消息分派变复杂；
- 轮询一次 `OpenClipboard/GetClipboardData` 实测 < 0.1ms，200–500ms 一次的开销可忽略；
- 别人占着剪贴板时 `OpenClipboard` 会失败——轮询只是跳过这一轮，不会把程序卡死。

只认这两种形状（不认裸数字，避免复制个数字就弹窗）：
    steamcommunity.com/sharedfiles/filedetails/?id=123456789
    steamcommunity.com/workshop/filedetails/?id=123456789
从一大段带链接的文字里也能抠出 ID。
"""
from __future__ import annotations

import re
import sys
import threading
import time

CF_UNICODETEXT = 13
POLL_INTERVAL = 0.3           # 秒；需求给的是 200–500ms
DEDUPE_SECONDS = 600.0        # 同一个 ID 10 分钟内不重复触发
OPEN_TRIES = 3                # 剪贴板被别人占着时的尝试次数

# `?id=`、`?foo=1&id=`、`?id=123&foo` 都认；不要求带 http(s)://
WORKSHOP_URL = re.compile(
    r"steamcommunity\.com/(?:sharedfiles|workshop)/filedetails/?\?"
    r"(?:[^\s#]*?&)?id=(\d{5,})", re.I)


def extract_workshop_id(text) -> str | None:
    """从任意文本里取工坊 ID；不是工坊链接就返回 None（裸数字不算）。"""
    if not text:
        return None
    m = WORKSHOP_URL.search(str(text))
    return m.group(1) if m else None


class Throttle:
    """同一个 ID 在 seconds 秒内只放行一次；不同 ID 各算各的。"""

    def __init__(self, seconds: float = DEDUPE_SECONDS):
        self.seconds = float(seconds)
        self._seen: dict = {}

    def should_fire(self, pid, now: float | None = None) -> bool:
        pid = str(pid)
        now = time.monotonic() if now is None else float(now)
        last = self._seen.get(pid)
        if last is not None and now - last < self.seconds:
            return False
        self._seen[pid] = now
        return True

    def remaining(self, pid, now: float | None = None) -> float:
        """还有多少秒才允许再触发（调试/测试用）。"""
        last = self._seen.get(str(pid))
        if last is None:
            return 0.0
        now = time.monotonic() if now is None else float(now)
        return max(0.0, self.seconds - (now - last))


# ---------------------------------------------------------------- Win32 读剪贴板

_win = {}


def _win32():
    """懒加载 + 只设一次原型；在非 Windows 上返回 None，调用方自己兜住。"""
    if "mod" in _win:
        return _win["mod"]
    if sys.platform != "win32":
        _win["mod"] = None
        return None
    import ctypes
    from ctypes import wintypes as wt
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    try:
        user32.OpenClipboard.argtypes = [wt.HWND]
        user32.OpenClipboard.restype = wt.BOOL
        user32.GetClipboardData.argtypes = [wt.UINT]
        user32.GetClipboardData.restype = wt.HANDLE
        user32.CloseClipboard.restype = wt.BOOL
        kernel32.GlobalLock.argtypes = [wt.HGLOBAL]
        kernel32.GlobalLock.restype = wt.LPVOID
        kernel32.GlobalUnlock.argtypes = [wt.HGLOBAL]
        kernel32.GlobalUnlock.restype = wt.BOOL
    except (AttributeError, TypeError):        # 已经被别的模块设过，按原样用
        pass
    _win["mod"] = (ctypes, user32, kernel32)
    return _win["mod"]


def read_clipboard_text(retries: int = OPEN_TRIES) -> str:
    """读 CF_UNICODETEXT。剪贴板被占用/没有文本时返回空串，不抛异常。"""
    mod = _win32()
    if mod is None:
        return ""
    ctypes, user32, kernel32 = mod
    for _ in range(max(1, int(retries))):
        if not user32.OpenClipboard(None):
            time.sleep(0.05)
            continue
        try:
            handle = user32.GetClipboardData(CF_UNICODETEXT)
            if not handle:
                return ""
            ptr = kernel32.GlobalLock(handle)
            if not ptr:
                return ""
            try:
                return ctypes.wstring_at(ptr) or ""
            finally:
                kernel32.GlobalUnlock(handle)
        finally:
            user32.CloseClipboard()
    return ""


# ---------------------------------------------------------------- 轮询线程

class ClipboardWatcher(threading.Thread):
    """后台线程：剪贴板内容变了才检查，认出 ID 且过了冷却期就 callback(id)。"""

    def __init__(self, on_id, interval: float = POLL_INTERVAL, throttle: Throttle | None = None,
                 reader=None, log=None):
        super().__init__(name="workshop-clipboard", daemon=True)
        self.on_id = on_id
        self.interval = max(0.05, float(interval))
        self.throttle = throttle or Throttle()
        self.reader = reader or read_clipboard_text
        self.log = log or (lambda *_a, **_k: None)
        self.hits: list = []                     # 触发过的 ID，调试/验收用
        self._last = None
        self._stop = threading.Event()

    def poll_once(self) -> str | None:
        """跑一轮：返回这一轮触发的 ID（没触发返回 None）。测试直接调它，不用起线程。"""
        try:
            text = self.reader()
        except Exception as exc:                 # 剪贴板层任何异常都不该弄死线程
            self.log(f"读剪贴板失败：{exc!r}")
            return None
        if text == self._last:                   # 内容没变，什么都不做
            return None
        self._last = text
        pid = extract_workshop_id(text)
        if not pid:
            return None
        if not self.throttle.should_fire(pid):
            self.log(f"剪贴板认出 {pid}，但 10 分钟内已处理过，跳过")
            return None
        self.hits.append(pid)
        try:
            self.on_id(pid)
        except Exception as exc:
            self.log(f"剪贴板回调异常：{exc!r}")
            return None
        return pid

    def run(self) -> None:
        while not self._stop.is_set():
            self.poll_once()
            self._stop.wait(self.interval)

    def stop(self) -> None:
        self._stop.set()
