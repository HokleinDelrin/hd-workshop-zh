"""开机自启：HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run 下的 WorkshopHotkey。

要点：
- 用 pythonw.exe，不是 python.exe —— 否则每次开机都闪一个控制台黑框。
- Run 项没法设工作目录，所以命令指向项目根的 hotkey-launcher.pyw（自己 chdir 再 -m workshop）。
- 只支持源码运行：打包版（sys.frozen）没有 hotkey-launcher.pyw，build_command() 返回空串，
  write_autostart()/sync_autostart(True) 不会写入注册表，也不会覆盖或删除用户已有的 Run 项。
- 默认不写自启（见 config.DEFAULTS["autostart"]=False）；只有用户显式 autostart on 或配置 true 才尝试写。
"""
from __future__ import annotations

import sys
from pathlib import Path

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "WorkshopHotkey"
PROJECT_ROOT = Path(__file__).resolve().parent.parent
LAUNCHER = PROJECT_ROOT / "hotkey-launcher.pyw"


def pythonw_path() -> str:
    """当前解释器旁边的 pythonw.exe；找不到就退回自己的路径（绝不指向 python.exe）。"""
    exe = Path(getattr(sys, "executable", "") or "")
    if exe.name.lower() == "pythonw.exe" and exe.exists():
        return str(exe)
    candidate = exe.with_name("pythonw.exe")
    if candidate.exists():
        return str(candidate)
    return str(exe) if str(exe) not in ("", ".") else "pythonw.exe"


def quote(text: str) -> str:
    """带空格/中文才加引号，读回来好认。"""
    text = str(text)
    if not text:
        return '""'
    return f'"{text}"' if any(ch in text for ch in ' \t') else text


def build_command(pythonw=None, launcher=None) -> str:
    """'C:\\...\\pythonw.exe' "C:\\...\\hotkey-launcher.pyw" —— 无控制台、路径绝对。

    打包版（sys.frozen）或默认 launcher 不存在时返回空串：没有可用的源码启动器就不生成命令。
    显式传入 launcher 的调用（测试/手工）原样使用，不做存在性检查。
    """
    if launcher is None:
        if getattr(sys, "frozen", False) or not LAUNCHER.is_file():
            return ""
        launcher = str(LAUNCHER)
    exe = pythonw or pythonw_path()
    return f"{quote(exe)} {quote(launcher)}"


def write_autostart(command=None, key: str = RUN_KEY, name: str = VALUE_NAME) -> str:
    """写 Run 项，返回写入的命令（无可用命令 / 非 Windows / 写失败返回空串，不抛）。

    没有可用命令时直接返回，不碰注册表（不会写空值，也不会覆盖用户已有的 Run 项）。
    """
    cmd = command or build_command()
    if not cmd:
        return ""
    try:
        import winreg
    except ImportError:
        return ""
    try:
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, key, 0,
                                winreg.KEY_SET_VALUE) as handle:
            winreg.SetValueEx(handle, name, 0, winreg.REG_SZ, cmd)
    except OSError:
        return ""
    return cmd


def read_autostart(key: str = RUN_KEY, name: str = VALUE_NAME):
    """读回 Run 项；没有就返回 None。"""
    try:
        import winreg
    except ImportError:
        return None
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key, 0, winreg.KEY_READ) as handle:
            value, _kind = winreg.QueryValueEx(handle, name)
            return str(value)
    except OSError:
        return None


def remove_autostart(key: str = RUN_KEY, name: str = VALUE_NAME) -> bool:
    try:
        import winreg
    except ImportError:
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key, 0,
                            winreg.KEY_SET_VALUE) as handle:
            winreg.DeleteValue(handle, name)
            return True
    except OSError:
        return False


def is_installed(command=None, key: str = RUN_KEY, name: str = VALUE_NAME) -> bool:
    current = read_autostart(key, name)
    expected = command or build_command()
    if not current or not expected:
        return False
    return current == expected


def sync_autostart(enabled: bool, key: str = RUN_KEY, name: str = VALUE_NAME) -> str:
    """enabled 且有可用命令就写（顺带修路径），否则不写；enabled=False 才删。

    返回写入的命令；未写入（当前运行方式不支持源码自启）或删除时返回空串。
    """
    if enabled:
        cmd = build_command()
        if not cmd:
            return ""
        return write_autostart(cmd, key, name)
    remove_autostart(key, name)
    return ""
