#!/usr/bin/env python3
"""
mia_rule_voice.py — 미아의 규칙 합성 목소리 (포먼트 합성, numpy 만 사용)

한글 문장 → 자모 분해 → 발음 규칙(연음, 비음화, ㄹ 탄설음, 예사소리 유성음화, 거센소리)
→ 음소 목표값(포먼트 F1~F4, 길이, 세기) → 성대 펄스 + 잡음 → 시간에 따라 바뀌는 공명기 → wav

    python tools/mia_rule_voice.py "언니, 밥 먹어. 계란말이랑." 출력.wav
    옵션: --pitch 255 (기본 음높이 Hz)  --rate 1.0 (빠르기, 클수록 느림)  --breath 0.07 (숨소리 섞기)

사람 목소리처럼 매끄럽지는 않다. 일부러 조금 어긋나고 숨이 섞인, "기록에서 복원된" 목소리.
"""
import sys
import wave
import numpy as np

SR = 22050

# ---------- 한글 분해 ----------
CHO = list("ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ")
JUNG = list("ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ")
JONG = [""] + list("ㄱㄲㄳㄴㄵㄶㄷㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅄㅅㅆㅇㅈㅊㅋㅌㅍㅎ")

# 받침 대표음
JONG_REP = {"ㄱ": "ㄱ", "ㄲ": "ㄱ", "ㅋ": "ㄱ", "ㄳ": "ㄱ", "ㄺ": "ㄱ", "ㄴ": "ㄴ", "ㄵ": "ㄴ", "ㄶ": "ㄴ",
            "ㄷ": "ㄷ", "ㅅ": "ㄷ", "ㅆ": "ㄷ", "ㅈ": "ㄷ", "ㅊ": "ㄷ", "ㅌ": "ㄷ", "ㅎ": "ㄷ",
            "ㄹ": "ㄹ", "ㄼ": "ㄹ", "ㄽ": "ㄹ", "ㄾ": "ㄹ", "ㅀ": "ㄹ", "ㅁ": "ㅁ", "ㄻ": "ㅁ",
            "ㅂ": "ㅂ", "ㅍ": "ㅂ", "ㅄ": "ㅂ", "ㄿ": "ㅂ", "ㅇ": "ㅇ"}

# 모음 → (반모음, 단모음)
VOWEL = {"ㅏ": ("", "a"), "ㅐ": ("", "e"), "ㅑ": ("j", "a"), "ㅒ": ("j", "e"), "ㅓ": ("", "v"), "ㅔ": ("", "e"),
         "ㅕ": ("j", "v"), "ㅖ": ("", "e"), "ㅗ": ("", "o"), "ㅘ": ("w", "a"), "ㅙ": ("w", "e"), "ㅚ": ("w", "e"),
         "ㅛ": ("j", "o"), "ㅜ": ("", "u"), "ㅝ": ("w", "v"), "ㅞ": ("w", "e"), "ㅟ": ("w", "i"), "ㅠ": ("j", "u"),
         "ㅡ": ("", "U"), "ㅢ": ("", "i"), "ㅣ": ("", "i")}
# (ㅖ 는 실제 발음 [e] — 「계란」 → [게란])

# 여자아이 목소리 쪽 포먼트 (Hz): F1, F2, F3, F4
VF = {"a": (950, 1550, 2950, 4100), "v": (700, 1200, 2850, 4000), "o": (520, 950, 2800, 3900),
      "u": (380, 900, 2700, 3900), "U": (400, 1500, 2800, 3950), "i": (360, 2750, 3400, 4300),
      "e": (560, 2350, 3050, 4150)}
GLIDE = {"j": (330, 2700, 3300, 4300), "w": (360, 750, 2600, 3800)}
NASAL = {"m": (260, 1050, 2500, 3600), "n": (260, 1650, 2700, 3800), "N": (260, 2100, 2800, 3800)}


def syllables(text):
    """글자 단위: (초성, 중성, 종성) 또는 ('|', 쉼 길이)."""
    out = []
    for ch in text:
        c = ord(ch)
        if 0xAC00 <= c <= 0xD7A3:
            c -= 0xAC00
            out.append([CHO[c // 588], JUNG[(c % 588) // 28], JONG[c % 28]])
        elif ch in ",":
            out.append(["|", 0.20])
        elif ch in ".?!…":
            out.append(["|", 0.38])
        elif ch == " ":
            out.append(["|", 0.04])
    return out


def phonemes(text):
    """발음 규칙을 적용한 음소열. 음소: (종류, 값)"""
    sy = syllables(text)
    # 연음: 받침 + 다음 초성 ㅇ → 받침을 다음 초성으로
    for i, s in enumerate(sy):
        if s[0] == "|" or not s[2]:
            continue
        j = i + 1
        while j < len(sy) and sy[j][0] == "|" and sy[j][1] < 0.1:
            j += 1   # 띄어쓰기 건너 (붙여 읽는 말)
        if j < len(sy) and sy[j][0] == "ㅇ" and j == i + 1:
            jong = s[2]
            if jong not in ("ㅇ", "ㅎ"):
                sy[j][0] = jong[-1] if len(jong) == 1 else jong
                s[2] = ""
    out = []
    prev_voiced = False
    for i, s in enumerate(sy):
        if s[0] == "|":
            out.append(("pause", s[1]))
            prev_voiced = False
            continue
        cho, jung, jong = s
        j = i + 1
        while j < len(sy) and sy[j][0] == "|" and sy[j][1] < 0.1:
            j += 1   # 띄어쓰기는 건너서 본다 (「밥 먹어」 → [밤머거])
        nxt = sy[j] if j < len(sy) else None
        # 초성
        if cho == "ㄹ":
            out.append(("flap", None) if prev_voiced else ("lat", None))
        elif cho in "ㅁㄴ":
            out.append(("nasal", "m" if cho == "ㅁ" else "n"))
        elif cho in "ㄱㄷㅂㅈ":
            place = {"ㄱ": "k", "ㄷ": "t", "ㅂ": "p", "ㅈ": "c"}[cho]
            out.append(("stop", place + ("v" if prev_voiced else "l")))   # 유성음 사이면 유성, 아니면 예사
        elif cho in "ㅋㅌㅍㅊ":
            out.append(("stop", {"ㅋ": "k", "ㅌ": "t", "ㅍ": "p", "ㅊ": "c"}[cho] + "h"))
        elif cho in "ㄲㄸㅃㅉ":
            out.append(("stop", {"ㄲ": "k", "ㄸ": "t", "ㅃ": "p", "ㅉ": "c"}[cho] + "f"))
        elif cho in "ㅅㅆ":
            out.append(("fric", "s"))
        elif cho == "ㅎ":
            out.append(("fric", "h"))
        g, v = VOWEL[jung]
        if g:
            out.append(("glide", g))
        out.append(("vowel", v))
        prev_voiced = True
        if jong:
            r = JONG_REP.get(jong, "")
            # 비음화: ㄱㄷㅂ 받침 + ㄴㅁ → ㅇㄴㅁ
            if nxt and nxt[0] in ("ㄴ", "ㅁ") and r in ("ㄱ", "ㄷ", "ㅂ"):
                r = {"ㄱ": "ㅇ", "ㄷ": "ㄴ", "ㅂ": "ㅁ"}[r]
            if r == "ㄴ":
                out.append(("nasal", "n"))
            elif r == "ㅁ":
                out.append(("nasal", "m"))
            elif r == "ㅇ":
                out.append(("nasal", "N"))
            elif r == "ㄹ":
                out.append(("lat", None))
            elif r in ("ㄱ", "ㄷ", "ㅂ"):
                out.append(("coda", {"ㄱ": "k", "ㄷ": "t", "ㅂ": "p"}[r]))
                prev_voiced = False
    return out


# ---------- 음소 → 구간 ----------
def segments(ph, rate):
    """(길이 초, 포먼트 4개, 유성 세기, 잡음 세기, 잡음 종류, 쉼 여부)"""
    segs = []
    last_v = "v"
    for k, (kind, val) in enumerate(ph):
        nxt_v = next((p[1] for p in ph[k + 1:] if p[0] == "vowel"), last_v)
        final = all(p[0] != "vowel" for p in ph[k + 1:]) or (k + 1 < len(ph) and ph[k + 1][0] == "pause")
        if kind == "pause":
            segs.append((val * rate, VF[last_v], 0.0, 0.0, None, True))
        elif kind == "vowel":
            d = (0.150 if not final else 0.240) * rate
            segs.append((d, VF[val], 1.0, 0.0, None, False))
            last_v = val
        elif kind == "glide":
            segs.append((0.045 * rate, GLIDE[val], 0.85, 0.0, None, False))
        elif kind == "nasal":
            segs.append((0.075 * rate, NASAL[val], 0.42, 0.0, None, False))
        elif kind == "flap":
            f = VF[last_v]
            segs.append((0.028 * rate, (f[0] * 0.55, f[1] * 0.95, 2200, f[3]), 0.35, 0.0, None, False))
        elif kind == "lat":
            segs.append((0.060 * rate, (330, 1350, 2700, 3700), 0.5, 0.0, None, False))
        elif kind == "stop":
            place, mode = val[0], val[1]
            tgt = VF[nxt_v]
            burst = {"p": "low", "t": "mid", "k": "kv", "c": "high"}[place]
            if mode == "v":   # 유성음 사이의 예사소리: 짧은 막힘 + 약한 울림
                segs.append((0.035 * rate, (250, tgt[1] * 0.8, tgt[2], tgt[3]), 0.18, 0.0, None, False))
                segs.append((0.010 * rate, tgt, 0.0, 0.35, burst, False))
            else:
                segs.append(({"l": 0.050, "h": 0.070, "f": 0.090}[mode] * rate, tgt, 0.0, 0.0, None, True))
                segs.append((0.012 * rate, tgt, 0.0, 0.8, burst, False))
                asp = {"l": 0.030, "h": 0.070, "f": 0.008}[mode]
                segs.append((asp * rate, tgt, 0.0, 0.45, "asp", False))
        elif kind == "coda":   # 받침 ㄱㄷㅂ: 터뜨리지 않고 막고 끝낸다
            segs.append((0.070 * rate, VF[last_v], 0.0, 0.0, None, True))
        elif kind == "fric":
            if val == "s":
                segs.append((0.090 * rate, VF[nxt_v], 0.0, 0.55, "s", False))
            else:
                segs.append((0.060 * rate, VF[nxt_v], 0.0, 0.35, "asp", False))
    return segs


# ---------- 합성 ----------
def resonate(x, freqs, bws):
    """시간에 따라 바뀌는 2차 공명기(Klatt)."""
    y = np.zeros_like(x)
    y1 = y2 = 0.0
    T = 1.0 / SR
    C = -np.exp(-2 * np.pi * bws * T)
    B = 2 * np.exp(-np.pi * bws * T) * np.cos(2 * np.pi * freqs * T)
    A = 1 - B - C
    for n in range(len(x)):
        v = A[n] * x[n] + B[n] * y1 + C[n] * y2
        y2, y1 = y1, v
        y[n] = v
    return y


def smooth(a, ms):
    n = max(1, int(SR * ms / 1000))
    k = np.hanning(n * 2 + 1)
    k /= k.sum()
    if a.ndim == 1:
        return np.convolve(np.pad(a, n, mode="edge"), k, mode="valid")
    return np.stack([smooth(a[:, i], ms) for i in range(a.shape[1])], 1)


def synth(text, pitch=255.0, rate=1.0, breath=0.07, seed=17):
    rng = np.random.default_rng(seed)
    segs = segments(phonemes(text), rate)
    total = int(sum(s[0] for s in segs) * SR) + int(0.6 * SR)
    F = np.zeros((total, 4))
    AV = np.zeros(total)
    AN = np.zeros(total)
    NK = np.zeros(total, dtype=int)   # 잡음 종류
    kinds = {None: 0, "low": 1, "mid": 2, "kv": 3, "high": 4, "s": 5, "asp": 6}
    pos = 0
    phrase_marks = []
    for d, f, av, an, nk, silent in segs:
        n = int(d * SR)
        F[pos:pos + n] = f
        AV[pos:pos + n] = av
        AN[pos:pos + n] = an
        NK[pos:pos + n] = kinds[nk]
        if silent and d > 0.15:
            phrase_marks.append(pos)
        pos += n
    F[pos:] = F[pos - 1]
    F = smooth(F, 22)
    AV = smooth(AV, 12)
    AN = smooth(AN, 4)

    # 음높이: 구절마다 살짝 올랐다가 내려간다. 「언니,」는 부르는 끝올림, 문장 끝은 내림
    t = np.arange(total) / SR
    f0 = np.full(total, pitch)
    bounds = [0] + phrase_marks + [pos]
    for bi in range(len(bounds) - 1):
        a, b = bounds[bi], bounds[bi + 1]
        if b - a < 10:
            continue
        x = np.linspace(0, 1, b - a)
        last = bi == len(bounds) - 2
        if bi == 0:      # 부르는 말: 끝을 살짝 올린다
            shape = 1.0 + 0.06 * np.sin(np.pi * x) + 0.10 * x ** 3
        elif last:       # 마지막 말: 흐려지며 내려간다
            shape = 1.03 - 0.20 * x ** 1.5
        else:
            shape = 1.06 - 0.16 * x
        f0[a:b] = pitch * shape
    f0 *= 1 + 0.012 * np.sin(2 * np.pi * 5.2 * t)              # 떨림
    f0 *= 1 + 0.006 * smooth(rng.standard_normal(total), 30)  # 불규칙

    # 성대 펄스 (Rosenberg) + 숨
    phase = np.cumsum(f0 / SR) % 1.0
    oq = 0.62
    g = np.where(phase < oq * 0.66, 0.5 * (1 - np.cos(np.pi * phase / (oq * 0.66))),
                 np.where(phase < oq, np.cos(np.pi * (phase - oq * 0.66) / (oq * 0.68)), 0.0))
    src = np.diff(g, prepend=0.0) * 40
    shimmer = 1 + 0.06 * smooth(rng.standard_normal(total), 8)
    noise = rng.standard_normal(total)
    voiced = AV * shimmer * (src + breath * noise * (0.5 + 0.5 * (phase < oq)))

    # 잡음 (터짐, ㅅ, 기식)
    frication = np.zeros(total)
    for kid, (lo, hi) in {1: (300, 1500), 2: (2500, 5000), 3: (1400, 3000), 4: (3000, 6500),
                          5: (4200, 8500), 6: (600, 6000)}.items():
        m = NK == kid
        if not m.any():
            continue
        spec = np.fft.rfft(noise * m)
        fr = np.fft.rfftfreq(total, 1 / SR)
        spec *= (fr > lo) & (fr < hi)
        frication += np.fft.irfft(spec, total)
    frication = frication / (np.abs(frication).max() + 1e-9) * AN

    # 유성음은 공명기를 직렬로(F1→F2→F3→F4): 포먼트 봉우리가 또렷하다
    bw = np.array([80, 110, 160, 240], dtype=float)
    out = voiced
    for i in range(4):
        out = resonate(out, F[:, i], np.full(total, bw[i]))
    out /= np.abs(out).max() + 1e-9
    # 잡음은 병렬로: 다음 모음의 F2·F3 쪽으로 살짝 물들인다
    asp_part = resonate(frication, F[:, 1], np.full(total, 300.0)) + resonate(frication, F[:, 2], np.full(total, 400.0))
    asp_part /= np.abs(asp_part).max() + 1e-9
    out += asp_part * 0.18 * (AN > 0.01) + frication * 0.22

    # 작은 방의 울림 (짧은 잔향) — 너무 깨끗하지 않게
    ir_n = int(0.35 * SR)
    ir = rng.standard_normal(ir_n) * np.exp(-np.arange(ir_n) / (0.07 * SR))
    ir[0] = 1.0
    wet = np.convolve(out, ir * 0.12)[:total]
    out = out * 0.85 + wet
    # 아주 낮은 소리와 날카로운 위쪽을 깎는다
    spec = np.fft.rfft(out)
    fr = np.fft.rfftfreq(total, 1 / SR)
    spec *= np.clip((fr - 80) / 60, 0, 1) * np.clip((8000 - fr) / 2000, 0.15, 1)
    out = np.fft.irfft(spec, total)
    out /= np.abs(out).max() + 1e-9
    fade = int(0.02 * SR)
    out[:fade] *= np.linspace(0, 1, fade)
    out[-fade:] *= np.linspace(1, 0, fade)
    return out * 0.85


def write_wav(path, x):
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


if __name__ == "__main__":
    args = sys.argv[1:]
    opts = {"--pitch": 255.0, "--rate": 1.0, "--breath": 0.07}
    for k in list(opts):
        if k in args:
            i = args.index(k)
            opts[k] = float(args[i + 1])
            del args[i:i + 2]
    if len(args) < 2:
        print(__doc__)
        sys.exit(1)
    write_wav(args[1], synth(args[0], opts["--pitch"], opts["--rate"], opts["--breath"]))
    print("만들었습니다:", args[1])
