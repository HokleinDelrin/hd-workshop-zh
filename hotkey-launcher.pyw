"""无控制台启动器（Run 项和开始菜单都指这里）：pythonw 双击这个 .pyw 就行。

为什么不是直接 `pythonw -m workshop hotkey`：注册表 Run 项不能设工作目录，
    -m workshop 在 C:\\Windows\\System32 里会 import 不到包。先 chdir 再 import 最稳。
"""
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
os.chdir(ROOT)

from workshop.cli import main  # noqa: E402  （必须在 sys.path 设好之后）

if __name__ == "__main__":
    raise SystemExit(main(["hotkey"] + sys.argv[1:]))
