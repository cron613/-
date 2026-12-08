"""열쇠 파일과 v2 편지. 상위 편지 모델이나 명령줄에 의존하지 않는다."""

import hashlib
import hmac
import os
import struct
import time
import zlib
from .constants import (
    BROKEN_TEXT,
    KEY_NAME,
    LOCKED_TEXT,
    MAGIC,
    MiaFormatError,
    MiaLockedError,
    _HEAD2,
    _KEY_MAGIC,
    _KEY_MASK,
)


# ---------- 열쇠 파일 ----------
def key_path(folder):
    return os.path.join(folder, KEY_NAME)


def save_key(folder, key):
    """열쇠를 저장 폴더에 쓴다(가볍게 가린 형태 + 확인값)."""
    body = bytes(a ^ b for a, b in zip(key, _KEY_MASK))
    data = _KEY_MAGIC + body + hashlib.sha256(_KEY_MAGIC + key).digest()[:8]
    tmp = key_path(folder) + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, key_path(folder))


def load_key(folder):
    """열쇠 32바이트. 없거나 망가졌으면 None."""
    try:
        with open(key_path(folder), "rb") as f:
            data = f.read()
    except OSError:
        return None
    if len(data) != 45 or data[:5] != _KEY_MAGIC:
        return None
    key = bytes(a ^ b for a, b in zip(data[5:37], _KEY_MASK))
    if not hmac.compare_digest(
        hashlib.sha256(_KEY_MAGIC + key).digest()[:8], data[37:]
    ):
        return None
    return key


# ---------- v2: 잠긴 편지 ----------
def _hm(key, *parts):
    return hmac.new(key, b"".join(parts), hashlib.sha256).digest()


def _aes_key(key, salt):
    return _hm(_hm(salt, key), b"MIA aes\x01")


def _subkeys(key, salt):
    prk = _hm(salt, key)
    return _hm(prk, b"MIA enc\x01"), _hm(prk, b"MIA mac\x01")


def _stream(k_enc, nonce, data):
    out = bytearray(data)
    for block in range((len(out) + 31) // 32):
        ks = _hm(k_enc, nonce, struct.pack(">I", block))
        i = block * 32
        for j in range(min(32, len(out) - i)):
            out[i + j] ^= ks[j]
    return bytes(out)


def encode_locked(text, key, stamp=None):
    raw = text.encode("utf-8")
    stamp = int(time.time()) & 0xFFFFFFFF if stamp is None else int(stamp)
    salt, nonce = os.urandom(16), os.urandom(16)
    head = _HEAD2.pack(MAGIC, 2, 1, 7, len(raw), stamp, salt, nonce)
    k_enc, k_mac = _subkeys(key, salt)
    ct = _stream(k_enc, nonce, zlib.compress(raw, 9))
    return head + ct + _hm(k_mac, head, ct)


def decode_locked(data, key):
    if len(data) < _HEAD2.size + 32:
        raise MiaFormatError(BROKEN_TEXT)
    if key is None:
        raise MiaLockedError(LOCKED_TEXT)
    _, ver, flags, subject, size, stamp, salt, nonce = _HEAD2.unpack_from(data)
    if size > 8 << 20:
        raise MiaFormatError("파일이 너무 큽니다.")
    head, ct, tag = data[: _HEAD2.size], data[_HEAD2.size : -32], data[-32:]
    k_enc, k_mac = _subkeys(key, salt)
    if not hmac.compare_digest(_hm(k_mac, head, ct), tag):
        raise MiaFormatError("파일이 손상되었거나 열쇠가 맞지 않습니다.")
    try:
        d = zlib.decompressobj()
        raw = d.decompress(_stream(k_enc, nonce, ct), size + 1)
    except zlib.error:
        raise MiaFormatError(BROKEN_TEXT)
    if len(raw) != size:
        raise MiaFormatError(BROKEN_TEXT)
    return raw.decode("utf-8")
