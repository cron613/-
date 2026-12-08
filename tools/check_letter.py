#!/usr/bin/env python3
"""편지를 고친 뒤 이것 하나만 돌리면 된다.

    python tools/check_letter.py

1. 파이썬 시험 (tests/test_letter.py)
2. Go 시험 (tools/mia_memo_go — 파이썬과 글자·상수가 같은지, 파이썬 견본을 여는지 포함)   ※ Go 가 있을 때만
3. 주고받기: 파이썬이 잠근 편지에 Go 메모장이 답장 → 파이썬이 다시 열어 인장·서명 확인   ※ Go 가 있을 때만
"""
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GO_DIR = os.path.join(ROOT, "tools", "mia_memo_go")
sys.path.insert(0, os.path.join(ROOT, "game", "python-packages"))
import mia_letter as L  # noqa: E402


def step(name, ok):
    print(("  [통과] " if ok else "  [실패] ") + name)
    return ok


def main():
    results = []
    r = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", os.path.join(ROOT, "tests"), "-p", "test_letter*.py"],
                       capture_output=True, text=True)
    results.append(step("파이썬 시험", r.returncode == 0))
    if r.returncode:
        print(r.stderr)

    go = shutil.which("go")
    if not go:
        print("  [건너뜀] Go 가 없어 Go 시험·주고받기는 하지 않았습니다.")
    else:
        r = subprocess.run([go, "test", "./..."], cwd=GO_DIR, capture_output=True, text=True)
        results.append(step("Go 시험", r.returncode == 0))
        if r.returncode:
            print(r.stdout + r.stderr)
        tmp = tempfile.mkdtemp()
        exe = os.path.join(tmp, "memo" + (".exe" if os.name == "nt" else ""))
        b = subprocess.run([go, "build", "-o", exe, "."], cwd=GO_DIR, capture_output=True, text=True)
        if b.returncode:
            results.append(step("Go 메모장 빌드", False))
            print(b.stderr)
        else:
            path = os.path.join(tmp, L.NAME)
            L.write_text(path, "MIA 보존 기록\r\n[48] 언니.\r\n" + L.MARK + "\r\n\r\n", word="계란말이")
            g = subprocess.run([exe, "reply", path, "곧 갈게", "--word", "계란말이"], capture_output=True, text=True)
            ok = g.returncode == 0
            if ok:
                text, info = L.read_sealed(path, "계란말이")
                ok = "곧 갈게" in text and info["sealed"] and info["reply_signed"]
            results.append(step("파이썬 → Go 답장 → 파이썬", ok))
        shutil.rmtree(tmp, ignore_errors=True)

    print("모두 통과했습니다." if all(results) else "실패한 것이 있습니다.")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
