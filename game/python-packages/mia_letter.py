#!/usr/bin/env python3
"""MIA 편지의 호환 진입점. 구현은 mia_letters/에 역할별로 나뉜다.

기존 import mia_letter와 python mia_letter.py 명령은 그대로 사용한다.
"""
from mia_letters import *  # noqa: F401,F403 — 기존 공개 API 유지
from mia_letters import __all__


def main(argv):
    from mia_letters.cli import main as run

    return run(argv)


if __name__ == "__main__":
    import os
    import sys

    if os.name == "nt":
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    sys.exit(main(sys.argv))
