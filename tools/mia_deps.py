#!/usr/bin/env python3
"""MIA 의존성 표 — 게임이 기대는 것과 지금 상태를 본다. Ren'Py 없이 (game/mia_deps.rpy 의 MIA_DEPS 를 그대로 읽는다).

    python tools/mia_deps.py            표 (기능별)
    python tools/mia_deps.py --check    빠진 것이 있으면 1 로 끝남 (배포 전에)

표를 고치려면 game/mia_deps.rpy 의 MIA_DEPS 를 고친다. 빠뜨린 것은 tests/test_deps.py 가 잡는다.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))


def main(argv):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    from chaos_harness import Stage    # 진짜 .rpy 의 init 을 가짜 Ren'Py 위에서 돌린다
    s = Stage()
    status = s.ns["MIA_DEPS_STATUS"]
    print("# MIA 의존성 (game/mia_deps.rpy)\n")
    print(s.ns["mia_deps_summary"]() + "\n")
    by_feature = {}
    for r in status:
        by_feature.setdefault(r["feature"], []).append(r)
    print("| 기능 | 이름 | 종류 | 대상 | 상태 | 없으면 |")
    print("|---|---|---|---|---|---|")
    for feat in sorted(by_feature):
        for r in by_feature[feat]:
            state = "있음" if r["ok"] else "**없음**"
            if r["detail"] and (not r["ok"] or r["kind"] == "소리"):
                state += " · " + r["detail"]
            print("| %s | %s | %s | `%s` | %s | %s |" % (feat, r["name"], r["kind"], r["target"], state, r["without"]))
    if "--check" in argv:
        return 1 if any(not r["ok"] for r in status) else 0
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
