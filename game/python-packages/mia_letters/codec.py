"""v1 인코딩과 v1/v2/v3 머리말·디코딩 분기. 디스크 접근 없음."""

import hashlib
import struct
import time
import zlib
from .constants import (
    BROKEN_TEXT,
    MAGIC,
    MiaFormatError,
    VERSION,
    _HEAD,
    _HEAD2,
    _HEAD3,
    _SEED,
)
from .locked import decode_locked
from .sealed import decode_word


# ---------- 형식 ----------
def _xor(data, stamp):
    out = bytearray(len(data))
    salt = struct.pack("<I", stamp)
    for block in range((len(data) + 31) // 32):
        key = hashlib.sha256(_SEED + salt + struct.pack("<I", block)).digest()
        i = block * 32
        for j, k in enumerate(key[: len(data) - i]):
            out[i + j] = data[i + j] ^ k
    return bytes(out)


def encode(text, stamp=None):
    raw = text.encode("utf-8")
    stamp = int(time.time()) & 0xFFFFFFFF if stamp is None else int(stamp)
    head = _HEAD.pack(
        MAGIC, VERSION, 0, 7, len(raw), zlib.crc32(raw) & 0xFFFFFFFF, stamp
    )
    return head + _xor(zlib.compress(raw, 9), stamp)


def header(data):
    if len(data) < _HEAD.size or data[:4] != MAGIC:
        raise MiaFormatError("MIA 파일이 아닙니다.")
    if data[4] == 3:
        _, ver, flags, subject, size, stamp, _, _, iters, pk = _HEAD3.unpack_from(data)
        return dict(
            version=ver,
            subject=subject,
            size=size,
            crc=0,
            written=stamp,
            locked=True,
            word=True,
            pk=pk,
            iters=iters,
        )
    if data[4] == 2:
        _, ver, flags, subject, size, stamp, _, _ = _HEAD2.unpack_from(data)
        return dict(
            version=ver,
            subject=subject,
            size=size,
            crc=0,
            written=stamp,
            locked=True,
            word=False,
        )
    _, ver, _, subject, size, crc, stamp = _HEAD.unpack_from(data)
    return dict(
        version=ver,
        subject=subject,
        size=size,
        crc=crc,
        written=stamp,
        locked=False,
        word=False,
    )


def decode(data, key=None, word=None):
    h = header(data)
    if h["version"] == 3:
        return decode_word(data, word)[0]
    if h["version"] == 2:
        return decode_locked(data, key)
    if h["version"] != VERSION:
        raise MiaFormatError("지원하지 않는 버전입니다.")
    try:
        raw = zlib.decompress(_xor(data[_HEAD.size :], h["written"]))
    except zlib.error:
        raise MiaFormatError(BROKEN_TEXT)
    if len(raw) != h["size"] or zlib.crc32(raw) & 0xFFFFFFFF != h["crc"]:
        raise MiaFormatError(BROKEN_TEXT)
    return raw.decode("utf-8")
