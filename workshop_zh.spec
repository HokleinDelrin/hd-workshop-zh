# -*- coding: utf-8 -*-
"""PyInstaller build for the WorkshopZh desktop app (onedir, NOT onefile).

    python -m PyInstaller --noconfirm --clean workshop_zh.spec

Output: dist\\WorkshopZh\\WorkshopZh.exe (+ _internal\\).  Ship the whole folder.
Console is kept (print / CLI sub-commands stay usable) but hidden at startup by
the runtime hook, so double-click never shows a black window.
"""
from pathlib import Path

ROOT = Path(SPECPATH).resolve()          # noqa: F821 - injected by PyInstaller
NAME = "WorkshopZh"

a = Analysis(                             # noqa: F821
    [str(ROOT / "run_workshop.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=[(str(ROOT / "assets" / "workshop.ico"), "assets")],
    hiddenimports=[
        "tkinter", "tkinter.ttk", "tkinter.filedialog", "tkinter.messagebox",
        "tkinter.font",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[str(ROOT / "hide_console.py")],
    excludes=[
        "pytest", "_pytest", "tests", "numpy", "pandas", "matplotlib",
        "scipy", "docx", "openpyxl", "IPython", "jupyter", "notebook",
    ],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)                         # noqa: F821

exe = EXE(                                # noqa: F821
    pyz, a.scripts, [], exclude_binaries=True,
    name=NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    icon=str(ROOT / "assets" / "workshop.ico"),
)

coll = COLLECT(                           # noqa: F821
    exe, a.binaries, a.datas,
    strip=False, upx=False, name=NAME,
)
