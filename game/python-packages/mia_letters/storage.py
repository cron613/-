"""편지 파일 읽기·원자적 쓰기·형식 검사와 시간 기록."""

import os
import time
from .codec import decode, encode
from .constants import MAGIC, _HEAD, _HEAD2, _HEAD3
from .locked import encode_locked, load_key
from .sealed import decode_word, encode_word


def read_text(path, key=None, word=None):
    """v3 은 말(word)이 있어야 열린다. v2 는 열쇠를 안 주면 같은 폴더의 열쇠 파일을 쓴다."""
    with open(path, "rb") as f:
        data = f.read()
    if data[:4] != MAGIC:
        return data.decode("utf-8-sig", "replace")
    if key is None and data[4] == 2:
        key = load_key(os.path.dirname(os.path.abspath(path)))
    return decode(data, key, word)


def looks_valid(path):
    """말 없이 볼 수 있는 만큼만 본다: 머리말·버전·최소 길이. (자체 수리에서 '깨진 파일'을 가려내는 데 씀)"""
    try:
        with open(path, "rb") as f:
            data = f.read(_HEAD3.size + 64)
            size = os.fstat(f.fileno()).st_size
    except OSError:
        return False
    if len(data) < _HEAD.size or data[:4] != MAGIC:
        return False
    need = {1: _HEAD.size + 8, 2: _HEAD2.size + 32, 3: _HEAD3.size + 32 + 16}.get(
        data[4]
    )
    return need is not None and size >= need


def read_sealed(path, word):
    """v3 편지를 말로 연다: (글, 정보)."""
    with open(path, "rb") as f:
        return decode_word(f.read(), word)


def stamp17():
    lt = time.localtime()
    return time.mktime((lt.tm_year, lt.tm_mon, 17, 17, 7, 0, 0, 0, -1))


def write_text(path, text, mtime=None, key=None, word=None):
    """말(word)을 주면 v3(둘만 아는 말 + 미아의 인장), 열쇠가 있으면 v2, 아니면 v1."""
    if word:
        data = encode_word(text, word)
    else:
        if key is None:
            key = load_key(os.path.dirname(os.path.abspath(path)))
        data = encode_locked(text, key) if key else encode(text)
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)
    t = stamp17() if mtime is None else mtime
    try:
        os.utime(path, (t, t))
    except OSError:
        pass
