# -*- coding: utf-8 -*-
"""PyInstaller runtime hook: hide our own console window (do not remove it).

Runs before the interpreter starts, so no black frame is ever painted.
Two guards:
  1. GetConsoleWindow() == 0  -> windowed build, nothing to do.
  2. GetConsoleProcessList() > 1 -> this console belongs to the caller
     (cmd / PowerShell), hiding it would hide the user's terminal.
"""
import ctypes

SW_HIDE = 0

try:
    _k32 = ctypes.windll.kernel32
    _hwnd = _k32.GetConsoleWindow()
    if _hwnd:
        _buf = (ctypes.c_uint * 8)()
        _attached = _k32.GetConsoleProcessList(_buf, 8)
        if _attached <= 1:
            ctypes.windll.user32.ShowWindow(_hwnd, SW_HIDE)
except Exception:
    pass
