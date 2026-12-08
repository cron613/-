"""v3 편지 봉인, 본문·답장 서명과 암호 해제."""

import hashlib
import hmac
import os
import struct
import time
import zlib
from .aes import aes_gcm_decrypt, aes_gcm_encrypt
from .constants import (
    BROKEN_TEXT,
    MAGIC,
    MARK,
    MiaFormatError,
    MiaWordError,
    REPLY_CTX,
    SEAL_CTX,
    WORD_ITER,
    WORD_TEXT,
    WRONG_WORD_TEXT,
    _HEAD3,
)
from .locked import _aes_key, _hm, _stream, _subkeys
from .signature import SLH_SIG_BYTES, slh_keygen, slh_sign, slh_verify


# ---------- v3: 둘만 아는 말로 잠근 편지 + 미아의 인장(SLH-DSA) ----------
# 열쇠를 어디에도 저장하지 않는다. 플레이어가 엔딩에서 정한 말에서 그때그때 열쇠를 만든다.
#   master = PBKDF2-HMAC-SHA256(말, "MIA/S-07/"‖salt, 반복 횟수)  → K_enc, K_mac (HKDF), SLH-DSA 열쇠 쌍
# 게임 파일을 뜯어봐도 열쇠가 없으므로, 말을 모르면 양자 컴퓨터로도 열 수 없다(256비트 대칭 + 해시 서명).
# 편지 본문(답장 표시 줄까지 = 미아가 쓴 부분)에는 SLH-DSA-SHA2-128f 서명을 붙인다 = 미아의 인장.
#
# 머리말 84바이트: "MIA\x1a" | 3 | 1 | 7 | 원문 길이 | 작성 시각 | salt 16 | nonce 16 | 반복 횟수 | 공개키 32
# 암호를 두 겹으로 건다:
#   1겹(원래 쓰던 것) : zlib(서명 길이 4 ‖ 서명 ‖ 글) XOR HMAC-SHA256(K_enc, nonce‖블록) 흐름
#   2겹(AES-256-GCM)  : 1겹 결과를 K_aes, nonce 앞 12바이트로 암호화, 머리말은 추가 인증 데이터(AAD)
#   꼬리표 32 = HMAC-SHA256(K_mac, 머리말‖2겹 결과)
# 세 열쇠 K_enc, K_aes, K_mac 은 같은 master 에서 HKDF 로 따로 뽑는다. 한쪽이 깨져도 다른 쪽이 남는다.
def _word_master(word, salt, iters):
    w = (word or "").strip().encode("utf-8")
    return hashlib.pbkdf2_hmac("sha256", w, b"MIA/S-07/" + salt, iters, 32)


def _seal_keys(master):
    d = lambda label: hmac.new(master, label, hashlib.sha256).digest()[:16]
    return slh_keygen(
        d(b"MIA seal sk.seed"), d(b"MIA seal sk.prf"), d(b"MIA seal pk.seed")
    )


def _reply_keys(master):
    d = lambda label: hmac.new(master, label, hashlib.sha256).digest()[:16]
    return slh_keygen(
        d(b"MIA reply sk.seed"), d(b"MIA reply sk.prf"), d(b"MIA reply pk.seed")
    )


def word_candidates(word):
    """편지를 열 때 맞춰 볼 말: 적은 말 그대로, 그다음 마지막 한 글자를 뺀 말.
    v3.19 까지 게임의 입력 칸은 한글을 조합하는 중에 「적었다」를 누르면 마지막 글자가 빠진 채로 편지를 잠갔다.
    (예: 「계란말이」를 적었는데 「계란말」로 잠김) 그런 편지도 플레이어가 기억하는 말 그대로 열리게 한다.
    Go 메모장(sealed.go wordCandidates)과 같은 규칙."""
    w = (word or "").strip()
    out = [w] if w else []
    if len(w) >= 2:
        c = w[:-1].strip()
        if c and c not in out:
            out.append(c)
    return out


def letter_reply(text):
    """서명하는 답장: 답장 표시 줄 아래, 앞뒤 빈 줄을 뺀 것(줄바꿈 \n)."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return text.split(MARK, 1)[1].strip("\n") if MARK in text else ""


def letter_body(text):
    """서명하는 부분: 답장 표시 줄까지, 줄바꿈은 \n 으로 맞춘다."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return text.split(MARK, 1)[0] + MARK if MARK in text else text


def is_word_locked(path):
    try:
        with open(path, "rb") as f:
            head = f.read(5)
    except OSError:
        return False
    return head[:4] == MAGIC and head[4:5] == b"\x03"


def encode_word(text, word, salt=None, iters=WORD_ITER, stamp=None):
    raw = text.encode("utf-8")
    salt = salt or os.urandom(16)
    nonce = os.urandom(16)
    stamp = int(time.time()) & 0xFFFFFFFF if stamp is None else int(stamp)
    master = _word_master(word, salt, iters)
    sk, pk = _seal_keys(master)
    sig = slh_sign(letter_body(text).encode("utf-8"), sk, SEAL_CTX)
    # 언니의 서명: 답장이 있으면 자동으로 서명한다(답장 열쇠도 말에서 만든다)
    reply = letter_reply(text)
    rsig = (
        slh_sign(reply.encode("utf-8"), _reply_keys(master)[0], REPLY_CTX)
        if reply
        else b""
    )
    head = _HEAD3.pack(MAGIC, 3, 3, 7, len(raw), stamp, salt, nonce, iters, pk)
    k_enc, k_mac = _subkeys(master, salt)
    k_aes = _aes_key(master, salt)
    payload = (
        struct.pack("<I", len(sig)) + sig + struct.pack("<I", len(rsig)) + rsig + raw
    )
    ct = _stream(k_enc, nonce, zlib.compress(payload, 9))
    ct = aes_gcm_encrypt(k_aes, nonce[:12], ct, head)
    return head + ct + _hm(k_mac, head, ct)


_DECODE_CACHE = (
    {}
)  # 같은 파일·같은 말이면 다시 풀지 않는다 (엔딩에서 같은 편지를 여러 번 연다)


def decode_word(data, word):
    """(글, 정보) 를 돌려준다. 정보: sealed(인장 확인됨), pk.
    같은 내용·같은 말로 다시 부르면 저장해 둔 결과를 준다 — 서명 확인(순수 파이썬, 느림)을 되풀이하지 않게."""
    key = (hashlib.sha256(bytes(data)).digest(), (word or "").strip())
    hit = _DECODE_CACHE.get(key)
    if hit is not None:
        return hit[0], dict(hit[1])
    text, info = _decode_word(data, word)
    if len(_DECODE_CACHE) >= 4:
        _DECODE_CACHE.clear()
    _DECODE_CACHE[key] = (text, dict(info))
    return text, info


def _decode_word(data, word):
    if len(data) < _HEAD3.size + 32:
        raise MiaFormatError(BROKEN_TEXT)
    if not word:
        raise MiaWordError(WORD_TEXT)
    _, ver, flags, subject, size, stamp, salt, nonce, iters, pk = _HEAD3.unpack_from(
        data
    )
    if size > 8 << 20 or not (1000 <= iters <= 5000000):
        raise MiaFormatError(BROKEN_TEXT)
    head, ct, tag = data[: _HEAD3.size], data[_HEAD3.size : -32], data[-32:]
    for cand in word_candidates(word):
        master = _word_master(cand, salt, iters)
        k_enc, k_mac = _subkeys(master, salt)
        if hmac.compare_digest(_hm(k_mac, head, ct), tag):
            word = cand
            break
    else:
        raise MiaWordError(WRONG_WORD_TEXT)
    try:
        ct = aes_gcm_decrypt(_aes_key(master, salt), nonce[:12], ct, head)
    except ValueError:
        raise MiaFormatError(BROKEN_TEXT)
    try:
        payload = zlib.decompressobj().decompress(
            _stream(k_enc, nonce, ct), size + 2 * SLH_SIG_BYTES + 16
        )
    except zlib.error:
        raise MiaFormatError(BROKEN_TEXT)
    n = struct.unpack_from("<I", payload)[0] if len(payload) >= 4 else -1
    if n != SLH_SIG_BYTES or len(payload) < 4 + n:
        raise MiaFormatError(BROKEN_TEXT)
    sig, pos, rsig = payload[4 : 4 + n], 4 + n, b""
    if flags & 2:  # 답장 서명 칸이 있음
        rn = (
            struct.unpack_from("<I", payload, pos)[0] if len(payload) >= pos + 4 else -1
        )
        if rn not in (0, SLH_SIG_BYTES):
            raise MiaFormatError(BROKEN_TEXT)
        rsig, pos = payload[pos + 4 : pos + 4 + rn], pos + 4 + rn
    if len(payload) != pos + size:
        raise MiaFormatError(BROKEN_TEXT)
    text = payload[pos:].decode("utf-8")
    _, want_pk = _seal_keys(master)
    sealed = hmac.compare_digest(want_pk, pk) and slh_verify(
        letter_body(text).encode("utf-8"), sig, pk, SEAL_CTX
    )
    reply = letter_reply(text)
    # 답장 서명: None = 답장 없음, True = 언니의 서명 확인, False = 서명 없음/맞지 않음(다른 프로그램으로 고침)
    reply_signed = None
    if reply:
        reply_signed = bool(rsig) and slh_verify(
            reply.encode("utf-8"), rsig, _reply_keys(master)[1], REPLY_CTX
        )
    return text, dict(
        sealed=sealed,
        pk=pk,
        salt=salt,
        iters=iters,
        reply_signed=reply_signed,
        word=word,
    )
