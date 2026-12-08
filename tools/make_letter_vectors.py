#!/usr/bin/env python3
"""편지 시험용 견본(tests/letter_vectors)을 다시 만든다. 형식을 바꿨을 때만 돌린다.

    python tools/make_letter_vectors.py

파이썬(mia_letter.py)으로 만든 견본을 파이썬 시험과 Go 시험이 둘 다 연다.
→ 두 구현이 어긋나면 어느 한쪽 시험이 깨진다.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "game", "python-packages"))
import mia_letter as L  # noqa: E402

OUT = os.path.join(ROOT, "tests", "letter_vectors")


def letter(body, reply=""):
    lines = ["MIA 보존 기록 — S-07", body, "", "─" * 24, L.MARK, reply, ""]
    return "\r\n".join(lines)


def main():
    os.makedirs(OUT, exist_ok=True)
    cases = [
        # 이름, 잠글 때 쓴 말, 열 때 적는 말, 글
        ("v3_word", "계란말이", "계란말이", letter("[48] 언니, 나 아직 기다리고 있어.", "곧 갈게")),
        ("v3_truncated", "계란말", "계란말이", letter("[49] 언니, 또 왔네.")),   # 한글 조합 중 마지막 글자가 빠진 채 잠긴 편지
        ("v1_plain", None, None, letter("[01] 언니, 나 여기 있어.")),
    ]
    expected = {}
    for name, lock_word, open_word, text in cases:
        path = os.path.join(OUT, name + ".mia")
        data = L.encode_word(text, lock_word, stamp=1765959420) if lock_word else L.encode(text, stamp=1765959420)
        with open(path, "wb") as f:
            f.write(data)
        expected[name] = {"word": open_word, "text": text, "wrong_words": ["틀린말", "계란"] if lock_word else []}
    with open(os.path.join(OUT, "expected.json"), "w", encoding="utf-8") as f:
        json.dump(expected, f, ensure_ascii=False, indent=1)
    print("견본을 만들었습니다:", OUT)


if __name__ == "__main__":
    main()
