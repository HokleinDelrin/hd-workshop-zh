# -*- coding: utf-8 -*-
"""Frozen entry point for the packaged build.

Double-click -> GUI window.  Any arguments are forwarded to the CLI
(``WorkshopZh.exe show 2313387159`` works the same as ``python -m workshop show ...``).
Source users do not need this file: ``python -m workshop gui`` is the same thing.
"""
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
os.chdir(ROOT)


def main() -> int:
    from workshop.cli import main as cli_main

    argv = sys.argv[1:]
    if not argv:
        argv = ["gui"]
    return cli_main(argv)


if __name__ == "__main__":
    raise SystemExit(main())
