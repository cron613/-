#!/usr/bin/env python3
"""편지 시험용 견본(tests/letter_vectors)을 만든다. 말 규칙이나 형식을 바꿨을 때 돌린다.

    python tools/make_letter_vectors.py            새 견본·말 규칙 견본(word_rule.json)만 (있는 편지 견본은 그대로)
    python tools/make_letter_vectors.py --force    편지 견본도 모두 다시 (형식을 바꿨을 때)

파이썬(mia_letter.py)으로 만든 견본을 파이썬 시험과 Go 시험이 둘 다 연다.
→ 두 구현이 어긋나면 어느 한쪽 시험이 깨진다.
"""
import json
import os
import random
import sys
import unicodedata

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
        # 말 규칙(v3.47~): 띄어쓰기·한영 전환·NFD·Caps Lock 이 달라도 같은 말로 연다
        ("v3_rule", "계란 말이", "계란말이", letter("[50] 언니, 띄어 써도 돼.")),
        ("v3_rule_en", "Apple Pie", "apple pie", letter("[51] 언니, 영어로 정했어.")),
    ]
    also = {   # 같은 편지를 이 말들로도 열 수 있어야 한다
        "v3_rule": ["rPfks akfdl", "RpFKSAKFDL", "\ufeff계란말이", unicodedata.normalize("NFD", "계란 말이")],
        "v3_rule_en": ["APPLEPIE", "메ㅔㅣㄷ ㅔㅑㄷ", "Ａｐｐｌｅ　Ｐｉｅ"],
    }
    wrong = {"v3_rule": ["틀린말", "계란", "말이계란"], "v3_rule_en": ["apple", "pie apple", "애플파이"]}
    with open(os.path.join(OUT, "expected.json"), encoding="utf-8") as f:
        expected = json.load(f) if os.path.exists(os.path.join(OUT, "expected.json")) else {}
    for name, lock_word, open_word, text in cases:
        path = os.path.join(OUT, name + ".mia")
        if name not in expected or not os.path.exists(path) or "--force" in sys.argv:
            # 이미 있는 견본은 그대로 둔다(소금이 매번 달라 파일이 바뀌므로). 형식을 바꿨으면 --force
            data = L.encode_word(text, lock_word, stamp=1765959420) if lock_word else L.encode(text, stamp=1765959420)
            with open(path, "wb") as f:
                f.write(data)
        expected[name] = {"word": open_word, "text": text,
                          "wrong_words": wrong.get(name, ["틀린말", "계란"] if lock_word else [])}
        if name in also:
            expected[name]["also_words"] = also[name]
    with open(os.path.join(OUT, "expected.json"), "w", encoding="utf-8") as f:
        json.dump(expected, f, ensure_ascii=False, indent=1)
    with open(os.path.join(OUT, "word_rule.json"), "w", encoding="utf-8") as f:
        json.dump(word_rule_cases(), f, ensure_ascii=False, indent=0)
    print("견본을 만들었습니다:", OUT)


def word_rule_cases():
    """말 규칙 견본: 파이썬 결과를 적어 두면 Go 시험(TestWordRuleSameAsPython)이 글자 하나까지 맞춰 본다.
    직접 고른 말 + 고정 시드로 섞은 말(한글·풀어 쓴 자모·호환 자모·영문 대소문자·전각·숨은 글자·여러 공백·기호·이모지)."""
    words = ["계란말이", " 계란말이 ", "계란 말이", "rPfksakfdl", "RpFKSAKFDL", "rPfks akfdl", "메ㅔㅣㄷ", "Apple", "aPPLE",
             "Ａｐｐｌｅ", "\ufeff계란말이", "계란말이\u200b", unicodedata.normalize("NFD", "계란말이"),
             unicodedata.normalize("NFD", "닭볶음탕"), "닭볶음탕", "ekfrqhRdmaxkd", "뷁", "qnpfr", "값", "rkqt", "ㅋㅋ", "zz",
             "사과 apple", "ㄳㄵㅀ", "의자", "dmlwk", "왜", "dho", "웨", "dnp", "QQQ", "rrr", "rkkk", "ㅏㅏ", "kk",
             "Ω가", "ǅ", "ß", "İ", "🍳계란", "a\u3000b", "\x1c계란\x1f", "\t\n", "", "   ", "\u200b", "1234", "１２３",
             "ㅇㅇ ㅇ", "ᄀ", "ᅡ", "가\u11a8", "\u1100\u1161\u11a8", "\u3131\u314f", "Ab Cd", "gksrmf", "한글"]
    rnd = random.Random(1207)
    pool = (list("qwertyuiopasdfghjklzxcvbnmQWERTYUIOPASDFGHJKLZXCVBNM") * 3
            + [chr(rnd.randrange(0xAC00, 0xD7A4)) for _ in range(60)]
            + [chr(c) for c in range(0x3131, 0x3164)]
            + [chr(c) for c in list(range(0x1100, 0x1113)) + list(range(0x1161, 0x1176)) + list(range(0x11A8, 0x11C3))]
            + [" ", " ", "\u3000", "\u00a0", "\t", "\u200b", "\ufeff", "\u00ad", "Ａ", "ｚ", "！", "1", "-", "😊", "é", "Σ", "ß"])
    for _ in range(300):
        words.append("".join(rnd.choice(pool) for _ in range(rnd.randrange(1, 11))))
    return [{"word": w, "key": L.word_key(w), "candidates": L.word_candidates(w),
             "dubeol": L.dubeol_to_hangul(w), "keys": L.hangul_to_keys(w)} for w in words]


if __name__ == "__main__":
    main()
