"""AES-256-GCM 원시 연산. 편지 파일이나 편집기에 의존하지 않는다."""

import hmac


# ---------- AES-256-GCM (FIPS 197, SP 800-38D) — 표준 라이브러리만 ----------
def _aes_tables():
    sbox = [0] * 256
    p = q = 1
    while True:
        p = p ^ ((p << 1) & 0xFF) ^ (0x1B if p & 0x80 else 0)
        q ^= q << 1
        q ^= q << 2
        q ^= q << 4
        q &= 0xFF
        if q & 0x80:
            q ^= 0x09
        x = (
            q
            ^ ((q << 1) | (q >> 7)) & 0xFF
            ^ ((q << 2) | (q >> 6)) & 0xFF
            ^ ((q << 3) | (q >> 5)) & 0xFF
            ^ ((q << 4) | (q >> 4)) & 0xFF
        )
        sbox[p] = (x ^ 0x63) & 0xFF
        if p == 1:
            break
    sbox[0] = 0x63
    xt = lambda a: ((a << 1) ^ 0x1B) & 0xFF if a & 0x80 else a << 1
    te = []
    for i in range(256):
        s = sbox[i]
        s2 = xt(s)
        te.append((s2 << 24) | (s << 16) | (s << 8) | (s2 ^ s))
    ror = lambda v, n: ((v >> n) | (v << (32 - n))) & 0xFFFFFFFF
    return (
        sbox,
        te,
        [ror(v, 8) for v in te],
        [ror(v, 16) for v in te],
        [ror(v, 24) for v in te],
    )


_SBOX, _TE0, _TE1, _TE2, _TE3 = _aes_tables()


def _aes_expand(key):
    nk, rounds = 8, 14
    w = [int.from_bytes(key[4 * i : 4 * i + 4], "big") for i in range(nk)]
    rcon = 1
    for i in range(nk, 4 * (rounds + 1)):
        t = w[i - 1]
        if i % nk == 0:
            t = ((t << 8) | (t >> 24)) & 0xFFFFFFFF
            t = (
                (_SBOX[t >> 24] << 24)
                | (_SBOX[(t >> 16) & 255] << 16)
                | (_SBOX[(t >> 8) & 255] << 8)
                | _SBOX[t & 255]
            )
            t ^= rcon << 24
            rcon = ((rcon << 1) ^ 0x1B) & 0xFF if rcon & 0x80 else rcon << 1
        elif i % nk == 4:
            t = (
                (_SBOX[t >> 24] << 24)
                | (_SBOX[(t >> 16) & 255] << 16)
                | (_SBOX[(t >> 8) & 255] << 8)
                | _SBOX[t & 255]
            )
        w.append(w[i - nk] ^ t)
    return w


def _aes_block(w, block):
    s0, s1, s2, s3 = (
        int.from_bytes(block[4 * i : 4 * i + 4], "big") ^ w[i] for i in range(4)
    )
    k = 4
    for _ in range(13):
        t0 = (
            _TE0[s0 >> 24]
            ^ _TE1[(s1 >> 16) & 255]
            ^ _TE2[(s2 >> 8) & 255]
            ^ _TE3[s3 & 255]
            ^ w[k]
        )
        t1 = (
            _TE0[s1 >> 24]
            ^ _TE1[(s2 >> 16) & 255]
            ^ _TE2[(s3 >> 8) & 255]
            ^ _TE3[s0 & 255]
            ^ w[k + 1]
        )
        t2 = (
            _TE0[s2 >> 24]
            ^ _TE1[(s3 >> 16) & 255]
            ^ _TE2[(s0 >> 8) & 255]
            ^ _TE3[s1 & 255]
            ^ w[k + 2]
        )
        t3 = (
            _TE0[s3 >> 24]
            ^ _TE1[(s0 >> 16) & 255]
            ^ _TE2[(s1 >> 8) & 255]
            ^ _TE3[s2 & 255]
            ^ w[k + 3]
        )
        s0, s1, s2, s3 = t0, t1, t2, t3
        k += 4
    S = _SBOX
    out = []
    for a, b, c, d, rk in (
        (s0, s1, s2, s3, w[k]),
        (s1, s2, s3, s0, w[k + 1]),
        (s2, s3, s0, s1, w[k + 2]),
        (s3, s0, s1, s2, w[k + 3]),
    ):
        out.append(
            (
                (S[a >> 24] << 24)
                | (S[(b >> 16) & 255] << 16)
                | (S[(c >> 8) & 255] << 8)
                | S[d & 255]
            )
            ^ rk
        )
    return b"".join(v.to_bytes(4, "big") for v in out)


_GCM_R = 0xE1 << 120


def _gf_mul(x, y):
    z = 0
    for i in range(127, -1, -1):
        if (y >> i) & 1:
            z ^= x
        x = (x >> 1) ^ _GCM_R if x & 1 else x >> 1
    return z


def _ghash(h, aad, ct):
    y = 0
    for data in (aad, ct):
        for i in range(0, len(data), 16):
            y = _gf_mul(y ^ int.from_bytes(data[i : i + 16].ljust(16, b"\0"), "big"), h)
    y = _gf_mul(y ^ ((len(aad) * 8) << 64 | len(ct) * 8), h)
    return y


def _gcm_ctr(w, j0, data):
    out = bytearray(len(data))
    ctr = int.from_bytes(j0, "big")
    prefix = ctr >> 32 << 32
    c32 = ctr & 0xFFFFFFFF
    for i in range(0, len(data), 16):
        c32 = (c32 + 1) & 0xFFFFFFFF
        ks = _aes_block(w, (prefix | c32).to_bytes(16, "big"))
        chunk = data[i : i + 16]
        for j in range(len(chunk)):
            out[i + j] = chunk[j] ^ ks[j]
    return bytes(out)


def aes_gcm_encrypt(key, nonce, data, aad=b""):
    """AES-256-GCM: 암호문‖꼬리표(16바이트)."""
    w = _aes_expand(key)
    h = int.from_bytes(_aes_block(w, bytes(16)), "big")
    j0 = nonce + b"\0\0\0\1"
    ct = _gcm_ctr(w, j0, data)
    tag = (_ghash(h, aad, ct) ^ int.from_bytes(_aes_block(w, j0), "big")).to_bytes(
        16, "big"
    )
    return ct + tag


def aes_gcm_decrypt(key, nonce, data, aad=b""):
    if len(data) < 16:
        raise ValueError("gcm")
    ct, tag = data[:-16], data[-16:]
    w = _aes_expand(key)
    h = int.from_bytes(_aes_block(w, bytes(16)), "big")
    j0 = nonce + b"\0\0\0\1"
    want = (_ghash(h, aad, ct) ^ int.from_bytes(_aes_block(w, j0), "big")).to_bytes(
        16, "big"
    )
    if not hmac.compare_digest(want, tag):
        raise ValueError("gcm")
    return _gcm_ctr(w, j0, ct)
