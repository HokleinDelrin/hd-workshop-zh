"""托盘图标：ctypes + Shell_NotifyIcon（纯标准库，不装 pystray）。

菜单内容单独用纯函数描述（menu_model / action_for），这样映射关系可以离线测试。
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import os

WM_APP = 0x8000
TRAY_CALLBACK = WM_APP + 20        # 托盘回调消息号

WM_LBUTTONUP = 0x0202
WM_LBUTTONDBLCLK = 0x0203
WM_RBUTTONUP = 0x0205

NIM_ADD, NIM_MODIFY, NIM_DELETE = 0, 1, 2
NIF_MESSAGE, NIF_ICON, NIF_TIP = 0x1, 0x2, 0x4

MF_STRING = 0x0000
TPM_RIGHTBUTTON = 0x0002
TPM_RETURNCMD = 0x0100

IMAGE_ICON = 1
LR_LOADFROMFILE = 0x0010
LR_DEFAULTSIZE = 0x0040
IDI_APPLICATION = 32512
SW_HIDE = 0

MENU_ITEMS = (
    {"id": 1, "label": "显示小窗", "action": "show"},
    {"id": 2, "label": "退出", "action": "quit"},
)


def menu_model() -> list:
    """托盘右键菜单的内容（纯数据，测试直接比这个）。"""
    return [dict(item) for item in MENU_ITEMS]


def action_for(cmd_id):
    """TrackPopupMenu 返回的命令 id -> 动作名；未知返回 None。"""
    for item in MENU_ITEMS:
        if int(cmd_id or 0) == item["id"]:
            return item["action"]
    return None


class GUID(ctypes.Structure):
    _fields_ = [("Data1", wt.DWORD), ("Data2", wt.WORD), ("Data3", wt.WORD),
                ("Data4", ctypes.c_ubyte * 8)]


class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wt.DWORD), ("hWnd", wt.HWND), ("uID", wt.UINT),
        ("uFlags", wt.UINT), ("uCallbackMessage", wt.UINT), ("hIcon", wt.HICON),
        ("szTip", wt.WCHAR * 128), ("dwState", wt.DWORD), ("dwStateMask", wt.DWORD),
        ("szInfo", wt.WCHAR * 256), ("uVersion", wt.UINT), ("szInfoTitle", wt.WCHAR * 64),
        ("dwInfoFlags", wt.DWORD), ("guidItem", GUID), ("hBalloonIcon", wt.HICON),
    ]


def _user32():
    return ctypes.WinDLL("user32", use_last_error=True)


def load_icon(path=None):
    """优先用项目自带的 .ico；没有就退回系统默认图标（绝不因为缺图标起不来）。"""
    user32 = _user32()
    user32.LoadImageW.restype = wt.HICON
    user32.LoadImageW.argtypes = [wt.HINSTANCE, wt.LPCWSTR, wt.UINT,
                                  ctypes.c_int, ctypes.c_int, wt.UINT]
    if path and os.path.exists(path):
        icon = user32.LoadImageW(None, str(path), IMAGE_ICON, 0, 0,
                                 LR_LOADFROMFILE | LR_DEFAULTSIZE)
        if icon:
            return icon
    user32.LoadIconW.restype = wt.HICON
    user32.LoadIconW.argtypes = [wt.HINSTANCE, ctypes.c_void_p]
    return user32.LoadIconW(None, ctypes.c_void_p(IDI_APPLICATION))


class Tray:
    """一个进程只能有一个托盘图标；add/remove 成对调用。"""

    def __init__(self, tooltip="工坊助手", ico_path=None, uid=1):
        self.tooltip = (tooltip or "工坊助手")[:120]
        self.ico_path = ico_path
        self.uid = uid
        self.hwnd = None
        self.hicon = None
        self._added = False

    def _nid(self) -> NOTIFYICONDATAW:
        nid = NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        nid.hWnd = self.hwnd
        nid.uID = self.uid
        nid.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP
        nid.uCallbackMessage = TRAY_CALLBACK
        nid.hIcon = self.hicon
        nid.szTip = self.tooltip
        return nid

    def add(self, hwnd) -> bool:
        if not hwnd:
            return False
        self.hwnd = hwnd
        if self.hicon is None:
            self.hicon = load_icon(self.ico_path)
        shell32 = ctypes.WinDLL("shell32", use_last_error=True)
        nid = self._nid()
        self._added = bool(shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid)))
        return self._added

    def update_tip(self, tooltip) -> bool:
        if not self._added:
            return False
        self.tooltip = (tooltip or self.tooltip)[:120]
        shell32 = ctypes.WinDLL("shell32", use_last_error=True)
        nid = self._nid()
        nid.uFlags = NIF_TIP
        return bool(shell32.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(nid)))

    def remove(self) -> None:
        if not self._added or not self.hwnd:
            return
        shell32 = ctypes.WinDLL("shell32", use_last_error=True)
        nid = self._nid()
        shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(nid))
        self._added = False

    def popup(self, hwnd=None, x=None, y=None):
        """弹右键菜单，返回动作名（"show"/"quit"）或 None。"""
        hwnd = hwnd or self.hwnd
        if not hwnd:
            return None
        user32 = _user32()
        if x is None or y is None:
            point = wt.POINT()
            user32.GetCursorPos(ctypes.byref(point))
            x, y = point.x, point.y
        menu = user32.CreatePopupMenu()
        if not menu:
            return None
        try:
            for item in MENU_ITEMS:
                user32.AppendMenuW(menu, MF_STRING, item["id"], item["label"])
            user32.SetForegroundWindow(hwnd)
            user32.TrackPopupMenu.restype = ctypes.c_int
            chosen = user32.TrackPopupMenu(menu, TPM_RIGHTBUTTON | TPM_RETURNCMD,
                                           int(x), int(y), 0, hwnd, None)
            user32.PostMessageW(hwnd, 0x0000, 0, 0)      # WM_NULL，收掉菜单残留
        finally:
            user32.DestroyMenu(menu)
        return action_for(chosen)
