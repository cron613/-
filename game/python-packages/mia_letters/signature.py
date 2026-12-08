"""SLH-DSA 서명 원시 연산. 편지 파일이나 편집기에 의존하지 않는다."""

import hashlib
import hmac

# ---------- SLH-DSA-SHA2-128f (FIPS 205) — 양자내성 서명, 표준 라이브러리(hashlib, hmac)만 ----------
# 해시 함수(SHA-256)의 안전성에만 기대는 서명. 공개키 32바이트, 서명 17088바이트.
_SLH_N, _SLH_H, _SLH_D, _SLH_HP, _SLH_A, _SLH_K, _SLH_LGW, _SLH_M = (
    16,
    66,
    22,
    3,
    6,
    33,
    4,
    34,
)
_SLH_W = 16
_SLH_LEN1, _SLH_LEN2 = 32, 3
_SLH_LEN = 35
SLH_SIG_BYTES = _SLH_N * (1 + _SLH_K * (1 + _SLH_A) + _SLH_H + _SLH_D * _SLH_LEN)
_WOTS_HASH, _WOTS_PK, _TREE, _FORS_TREE, _FORS_ROOTS, _WOTS_PRF, _FORS_PRF = range(7)


class _Adrs:
    __slots__ = ("b",)

    def __init__(self, b=None):
        self.b = bytearray(32) if b is None else bytearray(b)

    def copy(self):
        return _Adrs(self.b)

    def layer(self, v):
        self.b[0:4] = v.to_bytes(4, "big")

    def tree(self, v):
        self.b[4:16] = v.to_bytes(12, "big")

    def type_clear(self, t):
        self.b[16:20] = t.to_bytes(4, "big")
        self.b[20:32] = bytes(12)

    def keypair(self, v):
        self.b[20:24] = v.to_bytes(4, "big")

    def get_keypair(self):
        return int.from_bytes(self.b[20:24], "big")

    def chain(self, v):  # = tree height
        self.b[24:28] = v.to_bytes(4, "big")

    def hash(self, v):  # = tree index
        self.b[28:32] = v.to_bytes(4, "big")

    def get_index(self):
        return int.from_bytes(self.b[28:32], "big")

    def compressed(self):
        b = self.b
        return bytes(b[3:4]) + bytes(b[8:16]) + bytes(b[19:20]) + bytes(b[20:32])


class _Slh:
    def __init__(self, pk_seed):
        self.pk_seed = pk_seed
        base = hashlib.sha256(pk_seed + bytes(64 - _SLH_N))
        self._base = base

    def _th(self, adrs, data):
        h = self._base.copy()
        h.update(adrs.compressed())
        h.update(data)
        return h.digest()[:_SLH_N]

    F = H = T = PRF = _th  # SHA2 범주 1: F, H, T, PRF 모두 같은 꼴

    # --- WOTS+ ---
    def chain_(self, x, i, s, adrs):
        for j in range(i, i + s):
            adrs.hash(j)
            x = self._th(adrs, x)
        return x

    @staticmethod
    def base_w(x, out_len):
        out = []
        for byte in x:
            out.append(byte >> 4)
            out.append(byte & 15)
            if len(out) >= out_len:
                break
        return out[:out_len]

    def _wots_msg(self, m):
        msg = self.base_w(m, _SLH_LEN1)
        csum = sum(_SLH_W - 1 - v for v in msg) << 4
        return msg + self.base_w(csum.to_bytes(2, "big"), _SLH_LEN2)

    def _wots_sk(self, sk_seed, adrs, i):
        sk = adrs.copy()
        sk.type_clear(_WOTS_PRF)
        sk.keypair(adrs.get_keypair())
        sk.chain(i)
        return self._th(sk, sk_seed)

    def _wots_pk(self, adrs, parts):
        pk = adrs.copy()
        pk.type_clear(_WOTS_PK)
        pk.keypair(adrs.get_keypair())
        return self._th(pk, b"".join(parts))

    def wots_pkgen(self, sk_seed, adrs):
        tmp = []
        for i in range(_SLH_LEN):
            sk = self._wots_sk(sk_seed, adrs, i)
            adrs.chain(i)
            tmp.append(self.chain_(sk, 0, _SLH_W - 1, adrs))
        return self._wots_pk(adrs, tmp)

    def wots_sign(self, m, sk_seed, adrs):
        sig = []
        for i, v in enumerate(self._wots_msg(m)):
            sk = self._wots_sk(sk_seed, adrs, i)
            adrs.chain(i)
            sig.append(self.chain_(sk, 0, v, adrs))
        return sig

    def wots_pk_from_sig(self, sig, m, adrs):
        tmp = []
        for i, v in enumerate(self._wots_msg(m)):
            adrs.chain(i)
            tmp.append(self.chain_(sig[i], v, _SLH_W - 1 - v, adrs))
        return self._wots_pk(adrs, tmp)

    # --- XMSS ---
    def xmss_node(self, sk_seed, i, z, adrs):
        if z == 0:
            adrs.type_clear(_WOTS_HASH)
            adrs.keypair(i)
            return self.wots_pkgen(sk_seed, adrs)
        l = self.xmss_node(sk_seed, 2 * i, z - 1, adrs)
        r = self.xmss_node(sk_seed, 2 * i + 1, z - 1, adrs)
        adrs.type_clear(_TREE)
        adrs.chain(z)
        adrs.hash(i)
        return self._th(adrs, l + r)

    def xmss_sign(self, m, sk_seed, idx, adrs):
        auth = [
            self.xmss_node(sk_seed, (idx >> j) ^ 1, j, adrs) for j in range(_SLH_HP)
        ]
        adrs.type_clear(_WOTS_HASH)
        adrs.keypair(idx)
        return self.wots_sign(m, sk_seed, adrs), auth

    def xmss_pk_from_sig(self, idx, sig, m, adrs):
        wsig, auth = sig
        adrs.type_clear(_WOTS_HASH)
        adrs.keypair(idx)
        node = self.wots_pk_from_sig(wsig, m, adrs)
        adrs.type_clear(_TREE)
        adrs.hash(idx)
        for k in range(_SLH_HP):
            adrs.chain(k + 1)
            if (idx >> k) & 1 == 0:
                adrs.hash(adrs.get_index() // 2)
                node = self._th(adrs, node + auth[k])
            else:
                adrs.hash((adrs.get_index() - 1) // 2)
                node = self._th(adrs, auth[k] + node)
        return node

    # --- 하이퍼트리 ---
    def ht_sign(self, m, sk_seed, idx_tree, idx_leaf):
        adrs = _Adrs()
        adrs.tree(idx_tree)
        sig = self.xmss_sign(m, sk_seed, idx_leaf, adrs)
        out = [sig]
        root = self.xmss_pk_from_sig(idx_leaf, sig, m, adrs)
        for j in range(1, _SLH_D):
            idx_leaf = idx_tree & ((1 << _SLH_HP) - 1)
            idx_tree >>= _SLH_HP
            adrs.layer(j)
            adrs.tree(idx_tree)
            sig = self.xmss_sign(root, sk_seed, idx_leaf, adrs)
            out.append(sig)
            if j < _SLH_D - 1:
                root = self.xmss_pk_from_sig(idx_leaf, sig, root, adrs)
        return out

    def ht_verify(self, m, sigs, idx_tree, idx_leaf, pk_root):
        adrs = _Adrs()
        adrs.tree(idx_tree)
        node = self.xmss_pk_from_sig(idx_leaf, sigs[0], m, adrs)
        for j in range(1, _SLH_D):
            idx_leaf = idx_tree & ((1 << _SLH_HP) - 1)
            idx_tree >>= _SLH_HP
            adrs.layer(j)
            adrs.tree(idx_tree)
            node = self.xmss_pk_from_sig(idx_leaf, sigs[j], node, adrs)
        return hmac.compare_digest(node, pk_root)

    # --- FORS ---
    def fors_sk(self, sk_seed, adrs, idx):
        sk = adrs.copy()
        sk.type_clear(_FORS_PRF)
        sk.keypair(adrs.get_keypair())
        sk.hash(idx)
        return self._th(sk, sk_seed)

    def fors_node(self, sk_seed, i, z, adrs):
        if z == 0:
            sk = self.fors_sk(sk_seed, adrs, i)
            adrs.chain(0)
            adrs.hash(i)
            return self._th(adrs, sk)
        l = self.fors_node(sk_seed, 2 * i, z - 1, adrs)
        r = self.fors_node(sk_seed, 2 * i + 1, z - 1, adrs)
        adrs.chain(z)
        adrs.hash(i)
        return self._th(adrs, l + r)

    @staticmethod
    def fors_indices(md):
        bits = int.from_bytes(md, "big")
        total = len(md) * 8
        return [
            (bits >> (total - _SLH_A * (i + 1))) & ((1 << _SLH_A) - 1)
            for i in range(_SLH_K)
        ]

    def fors_sign(self, md, sk_seed, adrs):
        out = []
        for i, idx in enumerate(self.fors_indices(md)):
            sk = self.fors_sk(sk_seed, adrs, (i << _SLH_A) + idx)
            auth = [
                self.fors_node(sk_seed, (i << (_SLH_A - j)) + ((idx >> j) ^ 1), j, adrs)
                for j in range(_SLH_A)
            ]
            out.append((sk, auth))
        return out

    def fors_pk_from_sig(self, sig, md, adrs):
        roots = []
        for i, idx in enumerate(self.fors_indices(md)):
            sk, auth = sig[i]
            adrs.chain(0)
            adrs.hash((i << _SLH_A) + idx)
            node = self._th(adrs, sk)
            for j in range(_SLH_A):
                adrs.chain(j + 1)
                if (idx >> j) & 1 == 0:
                    adrs.hash(adrs.get_index() // 2)
                    node = self._th(adrs, node + auth[j])
                else:
                    adrs.hash((adrs.get_index() - 1) // 2)
                    node = self._th(adrs, auth[j] + node)
            roots.append(node)
        pk = adrs.copy()
        pk.type_clear(_FORS_ROOTS)
        pk.keypair(adrs.get_keypair())
        return self._th(pk, b"".join(roots))


def _slh_hmsg(r, pk_seed, pk_root, m):
    seed = r + pk_seed + hashlib.sha256(r + pk_seed + pk_root + m).digest()
    out = b""
    c = 0
    while len(out) < _SLH_M:
        out += hashlib.sha256(seed + c.to_bytes(4, "big")).digest()
        c += 1
    return out[:_SLH_M]


def _slh_split(digest):
    md = digest[:25]
    idx_tree = int.from_bytes(digest[25:33], "big") & ((1 << 63) - 1)
    idx_leaf = digest[33] & 7
    return md, idx_tree, idx_leaf


def slh_keygen(sk_seed, sk_prf, pk_seed):
    """SLH-DSA 열쇠 쌍(결정적). 비밀키 64바이트, 공개키 32바이트."""
    s = _Slh(pk_seed)
    adrs = _Adrs()
    adrs.layer(_SLH_D - 1)
    pk_root = s.xmss_node(sk_seed, 0, _SLH_HP, adrs)
    return sk_seed + sk_prf + pk_seed + pk_root, pk_seed + pk_root


def _slh_pure(msg, ctx):
    return b"\x00" + bytes([len(ctx)]) + ctx + msg


def slh_sign(msg, sk, ctx=b""):
    """FIPS 205 순수(pure) 서명, 결정적(opt_rand = PK.seed)."""
    n = _SLH_N
    sk_seed, sk_prf, pk_seed, pk_root = (
        sk[:n],
        sk[n : 2 * n],
        sk[2 * n : 3 * n],
        sk[3 * n :],
    )
    m = _slh_pure(msg, ctx)
    r = hmac.new(sk_prf, pk_seed + m, hashlib.sha256).digest()[:n]
    md, idx_tree, idx_leaf = _slh_split(_slh_hmsg(r, pk_seed, pk_root, m))
    s = _Slh(pk_seed)
    adrs = _Adrs()
    adrs.tree(idx_tree)
    adrs.type_clear(_FORS_TREE)
    adrs.keypair(idx_leaf)
    fsig = s.fors_sign(md, sk_seed, adrs)
    fpk = s.fors_pk_from_sig(fsig, md, adrs)
    hsig = s.ht_sign(fpk, sk_seed, idx_tree, idx_leaf)
    out = [r]
    for fsk, auth in fsig:
        out.append(fsk)
        out.extend(auth)
    for wsig, auth in hsig:
        out.extend(wsig)
        out.extend(auth)
    sig = b"".join(out)
    assert len(sig) == SLH_SIG_BYTES
    return sig


def slh_verify(msg, sig, pk, ctx=b""):
    n = _SLH_N
    if len(sig) != SLH_SIG_BYTES or len(pk) != 2 * n:
        return False
    pk_seed, pk_root = pk[:n], pk[n:]
    m = _slh_pure(msg, ctx)
    r = sig[:n]
    pos = n
    fsig = []
    for _ in range(_SLH_K):
        fsk = sig[pos : pos + n]
        pos += n
        auth = [sig[pos + j * n : pos + (j + 1) * n] for j in range(_SLH_A)]
        pos += _SLH_A * n
        fsig.append((fsk, auth))
    hsig = []
    for _ in range(_SLH_D):
        w = [sig[pos + i * n : pos + (i + 1) * n] for i in range(_SLH_LEN)]
        pos += _SLH_LEN * n
        auth = [sig[pos + j * n : pos + (j + 1) * n] for j in range(_SLH_HP)]
        pos += _SLH_HP * n
        hsig.append((w, auth))
    md, idx_tree, idx_leaf = _slh_split(_slh_hmsg(r, pk_seed, pk_root, m))
    s = _Slh(pk_seed)
    adrs = _Adrs()
    adrs.tree(idx_tree)
    adrs.type_clear(_FORS_TREE)
    adrs.keypair(idx_leaf)
    fpk = s.fors_pk_from_sig(fsig, md, adrs)
    return s.ht_verify(fpk, hsig, idx_tree, idx_leaf, pk_root)
