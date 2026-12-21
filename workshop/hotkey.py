"""全局热键唤出置顶小窗：`python -m workshop hotkey`（pythonw 起，不闪控制台）。

行为（用户定的折中版，不做 Steam 内嵌）：
- Ctrl+Alt+W（配置可改）唤出 / 再按一次隐藏；
- Esc 隐藏到托盘（不是退出），失焦**不**自动隐藏，方便先复制结果；
- 托盘图标右键 → 显示小窗 / 退出；
- 开机自启默认不写；显式启用且源码运行（pythonw.exe + hotkey-launcher.pyw 存在）才写 HKCU Run 项。

实现：tkinter 画界面（主线程），RegisterHotKey + Shell_NotifyIcon 挂在自建隐藏消息窗口上
（独立线程跑 GetMessage 循环），两者用 queue 把动作丢回主线程，避免跨线程碰 Tk。
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import os
import queue
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import ttk

from . import accel, autostart, config, hotkey_view, tray, wish

BG = "#fbfbfb"
FG = "#1c1c1c"
MUTED = "#666"
ASSETS = Path(__file__).resolve().parent.parent / "assets"
ICO = ASSETS / "workshop.ico"
MUTEX_NAME = "WorkshopZhHotkeyInstance"

WM_CLOSE = 0x0010
WM_DESTROY = 0x0002
WM_HOTKEY = 0x0312
HWND_TOPMOST = -1
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_SHOWWINDOW = 0x0040
SW_RESTORE = 9
ERROR_ALREADY_EXISTS = 183
ERROR_CLASS_ALREADY_EXISTS = 1410

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)


def _init_prototypes() -> None:
    """64 位下必须显式声明指针返回/参数，不然 HWND 被截成 int 就会悄悄失败。"""
    u, k = user32, kernel32
    k.GetModuleHandleW.restype = wt.HINSTANCE
    k.CreateMutexW.restype = wt.HANDLE
    k.CreateMutexW.argtypes = [wt.LPVOID, wt.BOOL, wt.LPCWSTR]
    u.CreateWindowExW.restype = wt.HWND
    u.CreateWindowExW.argtypes = [wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD,
                                  ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                  wt.HWND, wt.HMENU, wt.HINSTANCE, wt.LPVOID]
    u.RegisterClassW.argtypes = [ctypes.c_void_p]
    u.GetParent.argtypes = [wt.HWND]
    u.GetParent.restype = wt.HWND
    u.ShowWindow.argtypes = [wt.HWND, ctypes.c_int]
    u.SetWindowPos.argtypes = [wt.HWND, wt.HWND, ctypes.c_int, ctypes.c_int,
                               ctypes.c_int, ctypes.c_int, wt.UINT]
    u.SetForegroundWindow.argtypes = [wt.HWND]
    u.RegisterHotKey.argtypes = [wt.HWND, ctypes.c_int, wt.UINT, wt.UINT]
    u.UnregisterHotKey.argtypes = [wt.HWND, ctypes.c_int]
    u.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
    u.PostQuitMessage.argtypes = [ctypes.c_int]
    u.DefWindowProcW.restype = ctypes.c_ssize_t
    u.DefWindowProcW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
    u.GetMessageW.argtypes = [ctypes.c_void_p, wt.HWND, wt.UINT, wt.UINT]
    u.TranslateMessage.argtypes = [ctypes.c_void_p]
    u.DispatchMessageW.argtypes = [ctypes.c_void_p]
    u.GetForegroundWindow.restype = wt.HWND
    u.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.c_void_p]
    u.GetWindowThreadProcessId.restype = wt.DWORD
    u.AttachThreadInput.argtypes = [wt.DWORD, wt.DWORD, wt.BOOL]
    u.BringWindowToTop.argtypes = [wt.HWND]
    u.SwitchToThisWindow.argtypes = [wt.HWND, wt.BOOL]
    k.GetCurrentThreadId.restype = wt.DWORD


_init_prototypes()


def log(msg: str) -> None:
    """没有控制台，写一行到 %LOCALAPPDATA%\\WorkshopZh\\hotkey.log；出错就闭嘴。"""
    try:
        base = os.environ.get("LOCALAPPDATA") or os.environ.get("TEMP") or "."
        path = Path(base) / "WorkshopZh" / "hotkey.log"
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}\n")
    except OSError:
        pass


class WNDCLASSW(ctypes.Structure):
    _fields_ = [
        ("style", wt.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int), ("hInstance", wt.HINSTANCE), ("hIcon", wt.HICON),
        ("hCursor", wt.HANDLE), ("hbrBackground", wt.HANDLE),
        ("lpszMenuName", wt.LPCWSTR), ("lpszClassName", wt.LPCWSTR),
    ]


class MessageWindow:
    """隐藏的消息窗口：热键和托盘回调都挂在它身上。"""

    CLASS_NAME = "WorkshopZhHotkeySink"

    def __init__(self, on_ready, on_hotkey, on_action):
        self.on_ready = on_ready
        self.on_hotkey = on_hotkey
        self.on_action = on_action
        self.tray = None
        self.hwnd = None
        self.thread = None
        self._ready = threading.Event()
        self._wndproc = WNDPROC(self._handle)      # 必须保引用，否则回调被 GC 掉

    def start(self, timeout=5.0) -> bool:
        self.thread = threading.Thread(target=self._run, name="workshop-hotkey-pump",
                                       daemon=True)
        self.thread.start()
        self._ready.wait(timeout)
        return bool(self.hwnd)

    def _run(self) -> None:
        hinst = kernel32.GetModuleHandleW(None)
        wc = WNDCLASSW()
        wc.lpfnWndProc = self._wndproc
        wc.hInstance = hinst
        wc.lpszClassName = self.CLASS_NAME
        if not user32.RegisterClassW(ctypes.byref(wc)):
            if ctypes.get_last_error() != ERROR_CLASS_ALREADY_EXISTS:
                log("RegisterClassW 失败")
        self.hwnd = user32.CreateWindowExW(0, self.CLASS_NAME, "WorkshopZhHotkey", 0,
                                           0, 0, 0, 0, None, None, hinst, None)
        if not self.hwnd:
            log(f"CreateWindowExW 失败 err={ctypes.get_last_error()}")
            self._ready.set()
            return
        self._ready.set()
        try:
            self.on_ready(self, self.hwnd)
        except Exception as exc:                    # 注册失败也要继续跑消息循环
            log(f"on_ready 异常：{exc!r}")
        msg = wt.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

    def post_close(self) -> None:
        if self.hwnd:
            user32.PostMessageW(self.hwnd, WM_CLOSE, 0, 0)

    def _handle(self, hwnd, msg, wparam, lparam):
        if msg == WM_HOTKEY:
            try:
                self.on_hotkey(int(wparam))
            except Exception as exc:
                log(f"热键回调异常：{exc!r}")
            return 0
        if msg == tray.TRAY_CALLBACK:
            event = int(lparam) & 0xFFFF
            if event == tray.WM_RBUTTONUP:
                action = self.tray.popup(hwnd) if self.tray else None
                if action:
                    self.on_action(action)
            elif event in (tray.WM_LBUTTONUP, tray.WM_LBUTTONDBLCLK):
                self.on_action("show")
            return 0
        if msg == WM_CLOSE:
            if self.tray:
                self.tray.remove()
            user32.PostQuitMessage(0)
            return 0
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)


class HotkeyApp:
    """小窗本体。所有跨线程事件都从 self.q 取，只在主线程碰 Tk。"""

    def __init__(self, cfg, actions: queue.Queue):
        self.cfg = cfg
        self.q = actions
        self.busy = False
        self.visible = False
        self.copy_text = ""
        self.clip_watcher = None
        self.pending_clip = None
        self.clip_enabled = bool(cfg.get("clipboard", True))
        width = int(cfg.get("width", 520))
        height = int(cfg.get("height", 460))

        self.root = tk.Tk()
        self.root.title(f"工坊助手 · {cfg.get('hotkey', 'Ctrl+Alt+W')} 唤出")
        self.root.configure(bg=BG)
        try:
            sw = self.root.winfo_screenwidth()
            sh = self.root.winfo_screenheight()
        except tk.TclError:
            sw, sh = 1920, 1080
        # 多了一行「许愿」，给个下限；但绝不越过工作区（屏幕高 - 任务栏/标题栏余量）
        height = min(max(height, 460), max(320, sh - 140))
        self.root.geometry(f"{width}x{height}+{max(0, sw - width - 96)}+{max(0, sh // 5)}")
        self.root.minsize(420, 300)
        self.root.attributes("-topmost", bool(cfg.get("topmost", True)))
        if ICO.exists():
            try:
                self.root.iconbitmap(default=str(ICO))
            except tk.TclError:
                pass

        top = tk.Frame(self.root, bg=BG)
        top.pack(fill="x", padx=10, pady=(10, 4))
        tk.Label(top, text="粘工坊链接/ID：", bg=BG, fg=FG).pack(side="left")
        self.entry = tk.Entry(top, font=("Consolas", 11))
        self.entry.pack(side="left", fill="x", expand=True, padx=6)
        self.entry.bind("<Return>", lambda _e: self.lookup())
        ttk.Button(top, text="查", width=4, command=self.lookup).pack(side="left")

        # 许愿：一句中文需求 → 3–5 个带版本读数的模组（和 gui / 命令行同一后端）
        wish_row = tk.Frame(self.root, bg=BG)
        wish_row.pack(fill="x", padx=10, pady=(0, 4))
        tk.Label(wish_row, text="许愿：", bg=BG, fg=FG).pack(side="left")
        self.wish_entry = tk.Entry(wish_row, font=("Microsoft YaHei UI", 9))
        self.wish_entry.pack(side="left", fill="x", expand=True, padx=6)
        self.wish_entry.bind("<Return>", lambda _e: self.wish_lookup())
        ttk.Button(wish_row, text="许愿", width=5,
                   command=self.wish_lookup).pack(side="left")

        row2 = tk.Frame(self.root, bg=BG)
        row2.pack(fill="x", padx=10, pady=(0, 4))
        self.status = tk.Label(row2, text=self._hint(), bg=BG, fg=MUTED, anchor="w")
        self.status.pack(side="left", fill="x", expand=True)
        ttk.Button(row2, text="复制", width=5, command=self.copy).pack(side="right", padx=(4, 0))
        ttk.Button(row2, text="隐藏", width=5, command=self.hide).pack(side="right")

        self.out = tk.Text(self.root, wrap="word", font=("Microsoft YaHei UI", 10),
                           bg="white", fg=FG, relief="flat", padx=8, pady=6, height=12)
        self.out.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        for verdict, color in hotkey_view.COLORS.items():
            self.out.tag_configure(verdict, foreground=color,
                                   font=("Microsoft YaHei UI", 10, "bold"))
        self.out.tag_configure("h1", font=("Microsoft YaHei UI", 12, "bold"))
        self.out.tag_configure("muted", foreground=MUTED)
        self.out.tag_configure("cmd", font=("Consolas", 9), foreground="#333")
        self.out.tag_configure("clip", foreground="#0f5f8c", font=("Microsoft YaHei UI", 10, "bold"))
        for tier, color in wish.TIER_COLORS.items():
            self.out.tag_configure("t:" + tier, foreground=color,
                                   font=("Microsoft YaHei UI", 10, "bold"))
        self.out.configure(state="disabled")

        self.root.bind("<Escape>", lambda _e: self.hide())
        self.entry.bind("<Escape>", lambda _e: self.hide())
        self.root.protocol("WM_DELETE_WINDOW", self.hide)   # 点 × = 收进托盘，不退出

        self.root.withdraw()                                # 初始隐藏，等热键
        self.root.after(80, self.pump)
        self.start_clipboard()                              # 复制链接就自动查（可关）

    # ------------------------------------------------------------- 剪贴板
    def start_clipboard(self) -> None:
        """挂剪贴板监听：认到工坊链接就自动查。cfg["clipboard"]=false 时什么都不做。"""
        if not self.clip_enabled:
            log("剪贴板监听已关（配置 clipboard=false 或 --no-clipboard）")
            return
        try:
            from .clipboard import ClipboardWatcher, Throttle
            interval = max(0.1, int(self.cfg.get("clipboard_poll_ms", 300)) / 1000.0)
            throttle = Throttle(float(self.cfg.get("clipboard_dedupe_seconds", 600)))
            self.clip_watcher = ClipboardWatcher(self._on_clipboard_id, interval=interval,
                                                 throttle=throttle, log=log)
            self.clip_watcher.start()
            log(f"剪贴板监听已开：每 {interval:.2f}s 一次，同 ID "
                f"{throttle.seconds:.0f}s 内不重复")
        except Exception as exc:                        # 监听失败就退回手动粘
            self.clip_watcher = None
            log(f"剪贴板监听起不来（退回手动粘链接）：{exc!r}")

    def _on_clipboard_id(self, pid) -> None:
        """剪贴板线程里被调用：只投递事件，绝不在这个线程碰 Tk。"""
        log(f"剪贴板认出工坊 ID：{pid}")
        self.q.put(("clip", pid))

    def from_clipboard(self, pid) -> None:
        self.entry.delete(0, "end")
        self.entry.insert(0, str(pid))
        if self.busy:                                   # 正在查别的：记下来，查完再上
            self.pending_clip = pid
            self.set_status(f"剪贴板认出 {pid}，等当前这条查完")
            return
        if not self.visible:                            # 已开就只更新内容，不再弹一次
            self.show()
        self.set_status(f"已从剪贴板识别：{pid}，查中…")
        self.busy = True
        threading.Thread(target=self._worker, args=(pid,),
                         kwargs={"source": "clipboard"}, daemon=True).start()

    # ------------------------------------------------------------- 小工具
    def _hint(self) -> str:
        return hotkey_view.hotkey_hint(self.cfg.get("hotkey", "Ctrl+Alt+W"))

    def hwnd(self):
        try:
            raw = self.root.winfo_id()
        except tk.TclError:
            return None
        return user32.GetParent(raw) or raw

    def _force_foreground(self, hwnd) -> None:
        """Windows 的前台锁：跨进程抢前台要先把输入队列接过来，否则 SetForegroundWindow 白调。"""
        fg = user32.GetForegroundWindow()
        tid_fg = user32.GetWindowThreadProcessId(fg, None) if fg else 0
        tid_self = kernel32.GetCurrentThreadId()
        attached = False
        if tid_fg and tid_fg != tid_self:
            attached = bool(user32.AttachThreadInput(tid_fg, tid_self, True))
        user32.BringWindowToTop(hwnd)
        user32.SwitchToThisWindow(hwnd, True)     # 任务栏那套，比 SetForegroundWindow 更硬
        user32.SetForegroundWindow(hwnd)
        if attached:
            user32.AttachThreadInput(tid_fg, tid_self, False)

    def _raise_widget(self) -> None:
        hwnd = self.hwnd()
        if not hwnd:
            return
        user32.ShowWindow(hwnd, SW_RESTORE)
        # 明确按 HWND_TOPMOST 摆一次，不只靠 tk 的 -topmost 属性
        user32.SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0,
                            SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW)
        self._force_foreground(hwnd)

    def write(self, parts) -> None:
        self.out.configure(state="normal")
        self.out.delete("1.0", "end")
        for text, tag in parts:
            self.out.insert("end", text, tag or ())
        self.out.configure(state="disabled")

    def set_status(self, text) -> None:
        self.status.configure(text=text)

    def set_accel(self, text) -> None:
        """注册成功后把「实际生效的组合」写回标题（配置里那个可能被别的程序占了）。"""
        self.cfg["hotkey"] = text
        try:
            self.root.title(f"工坊助手 · {text} 唤出")
        except tk.TclError:
            pass

    # ------------------------------------------------------------- 显示/隐藏
    def show(self) -> None:
        self.root.deiconify()
        self.visible = True
        self._raise_widget()
        self.root.after(60, self._focus_entry)

    def _focus_entry(self) -> None:
        try:
            self.root.lift()
            self.entry.focus_force()
            self.entry.selection_range(0, "end")     # 全选，方便直接 Ctrl+V
            self.entry.icursor("end")
        except tk.TclError:
            pass

    def hide(self) -> None:
        self.visible = False
        self.root.withdraw()

    def toggle(self) -> None:
        if self.visible:
            self.hide()
        else:
            self.show()

    # ------------------------------------------------------------- 动作
    def lookup(self) -> None:
        if self.busy:
            return
        target = self.entry.get().strip()
        if not target:
            self.set_status("先粘链接或 ID")
            return
        self.busy = True
        self.set_status("查中…")
        threading.Thread(target=self._worker, args=(target,), daemon=True).start()

    def _worker(self, target, source="") -> None:
        try:
            result = hotkey_view.safe_lookup(target, source=source)
        except Exception as exc:                     # 兜底，绝不让线程炸掉小窗
            result = {"ok": False, "pid": None,
                      "parts": hotkey_view.render_error(repr(exc)),
                      "copy": "", "status": "失败"}
        self.q.put(("render", result))

    def copy(self) -> None:
        text = self.copy_text or hotkey_view.copy_command(self.entry.get().strip())
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            self.root.update_idletasks()
        except tk.TclError:
            self.set_status("剪贴板不可用")
            return
        self.set_status(f"已复制：{text}")

    def render(self, result: dict) -> None:
        self.busy = False
        self.copy_text = result.get("copy") or ""
        self.write(result.get("parts") or [])
        self.set_status(result.get("status") or "完成")
        if self.pending_clip:                        # 查的过程中又复制了别的链接
            pid, self.pending_clip = self.pending_clip, None
            self.from_clipboard(pid)

    # ------------------------------------------------------------- 许愿
    def wish_lookup(self) -> None:
        """许愿：一句中文需求 → 3–5 个带版本读数的模组。线程里跑，结果回主线程渲染。"""
        if self.busy:
            self.set_status("正忙着上一件事，稍等")
            return
        text = self.wish_entry.get().strip()
        if not text:
            self.set_status("先在「许愿」里写一句中文需求")
            return
        appid = str(self.cfg.get("appid", "108600") or "108600")
        self.busy = True
        self.set_status("许愿中…（拆检索词 → 过版本闸）")
        threading.Thread(target=self._wish_worker, args=(appid, text), daemon=True).start()

    def _wish_worker(self, appid, text) -> None:
        try:
            result = wish.run(appid, text, n=5, save=False)
        except Exception as exc:                     # 兜底：绝不让线程炸掉小窗
            self.q.put(("wishrender", {"ok": False,
                                       "parts": [("许愿失败：" + repr(exc) + "\n", "")]}))
            return
        self.q.put(("wishrender", {"ok": True, "result": result}))

    def render_wish(self, payload: dict) -> None:
        self.busy = False
        if not payload.get("ok"):
            self.write(payload.get("parts") or [])
            self.set_status("许愿没成，可重试")
            return
        result = payload["result"]
        if not result.get("ok"):
            self.write([((result.get("reason") or "没跑出结果。") + "\n", "muted")])
            self.set_status("许愿没成。")
            return
        self.copy_text = ""
        self.write(wish.console_parts(result["console"]))
        self.set_status(f"许愿完成：{len(result['gated'].get('rows') or [])} 条推荐（读数见每条 · 行）")

    # ------------------------------------------------------------- 事件泵
    def pump(self) -> None:
        try:
            while True:
                action, payload = self.q.get_nowait()
                if action == "toggle":
                    self.toggle()
                elif action == "show":
                    self.show()
                elif action == "hide":
                    self.hide()
                elif action == "render":
                    self.render(payload)
                elif action == "wishrender":
                    self.render_wish(payload)
                elif action == "clip":
                    self.from_clipboard(payload)
                elif action == "accel":
                    self.set_accel(payload)
                elif action == "quit":
                    self.quit()
                    return
        except queue.Empty:
            pass
        self.root.after(60, self.pump)

    def quit(self) -> None:
        if self.clip_watcher is not None:
            self.clip_watcher.stop()
            self.clip_watcher = None
        try:
            self.root.destroy()
        except tk.TclError:
            pass


def _single_instance():
    """第二个实例直接安静退出（返回 None）；句柄要留着，进程活着才有效。"""
    handle = kernel32.CreateMutexW(None, False, MUTEX_NAME)
    if not handle:
        return None
    if ctypes.get_last_error() == ERROR_ALREADY_EXISTS:
        return None
    return handle


def check(cfg) -> int:
    """--check：只验「这台的 Ctrl+Alt+W 能不能注册上」，不常驻、不模拟按键。"""
    accels = accel.accel_list(cfg)
    picked = {}

    def on_ready(_win, hwnd):
        def register(mods, vk, hid):
            return bool(user32.RegisterHotKey(hwnd, hid, mods | accel.MOD_NOREPEAT, vk))
        picked["value"] = accel.pick_registration(accels, register)
        if picked["value"]:
            user32.UnregisterHotKey(hwnd, picked["value"][1])
        user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)

    win = MessageWindow(on_ready, lambda _hid: None, lambda _a: None)
    win.start()
    if win.thread:
        win.thread.join(3)
    value = picked.get("value")
    print(f"配置热键：{cfg.get('hotkey')}"
          f"（备选：{', '.join(cfg.get('fallback_hotkeys') or []) or '无'}）")
    if value:
        text, hid, _mods, _vk = value
        print(f"注册成功：{text}（HotKey ID 0x{hid:04X}）")
    else:
        print("注册失败：这些组合都被别的程序占了；改 "
              "%APPDATA%\\WorkshopZh\\config.json 里的 hotkey")
    print(f"开机自启命令：{autostart.build_command() or '（无：当前运行方式不支持源码自启）'}")
    print(f"Run 项现值：{autostart.read_autostart() or '（未写）'}")
    return 0 if value else 4


def run(cfg=None, show=False, autostart_enabled=None) -> int:
    config.ensure_config()                     # 首次运行落一份可手改的配置
    cfg = cfg or config.load_config()
    if autostart_enabled is None:
        autostart_enabled = bool(cfg.get("autostart", False))

    guard = _single_instance()
    if guard is None:
        log("已有实例在跑，直接退出")
        return 0

    if autostart_enabled:
        written = autostart.sync_autostart(True)
        log(f"自启项：{written}" if written else "自启项：未写入（当前运行方式没有可用的自启命令）")

    actions: queue.Queue = queue.Queue()
    app = HotkeyApp(cfg, actions)
    accels = accel.accel_list(cfg)
    state = {}

    def on_ready(win, hwnd):
        win.tray = tray.Tray(
            tooltip=f"工坊助手 · {accels[0]} · 右键菜单",
            ico_path=str(ICO) if ICO.exists() else None)
        if not win.tray.add(hwnd):
            log("托盘图标添加失败（热键仍然可用）")

        def register(mods, vk, hid):
            return bool(user32.RegisterHotKey(hwnd, hid, mods | accel.MOD_NOREPEAT, vk))

        picked = accel.pick_registration(accels, register)
        if not picked:
            log("热键注册失败：所有组合都被占用")
            return
        state["accel"], state["id"] = picked[0], picked[1]
        log(f"热键注册成功：{picked[0]} id=0x{picked[1]:04X}")
        win.tray.update_tip(f"工坊助手 · {picked[0]} · 右键菜单")
        actions.put(("accel", picked[0]))

    win = MessageWindow(on_ready,
                        on_hotkey=lambda _hid: actions.put(("toggle", None)),
                        on_action=lambda action: actions.put((action, None)))
    if not win.start():
        log("消息窗口创建失败，热键无法注册")
        return 5

    if show:
        app.root.after(200, app.show)
    try:
        app.root.mainloop()
    finally:
        if state.get("id") is not None and win.hwnd:
            user32.UnregisterHotKey(win.hwnd, state["id"])
        win.post_close()
        log("退出")
    return 0
