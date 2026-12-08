package main

// SLH-DSA-SHA2-128f (FIPS 205) — 검증과 공개키 계산만. 서명은 게임(파이썬)이 한다.
// 해시 함수 SHA-256 의 안전성에만 기대는 양자내성 서명. 공개키 32바이트, 서명 17088바이트.
// 게임의 mia_letter.py 구현과 같은 결과인지 codec_test.go 에서 확인한다.

const (
	slhN      = 16
	slhH      = 66
	slhD      = 22
	slhHP     = 3
	slhA      = 6
	slhK      = 33
	slhW      = 16
	slhLen1   = 32
	slhLen2   = 3
	slhLen    = 35
	slhM      = 34
	slhSigLen = slhN * (1 + slhK*(1+slhA) + slhH + slhD*slhLen)
)

const (
	adWotsHash = iota
	adWotsPK
	adTree
	adForsTree
	adForsRoots
	adWotsPRF
	adForsPRF
)

type adrs [32]byte

func (a *adrs) layer(v uint32) { putBE32(a[0:4], v) }
func (a *adrs) tree(v uint64) {
	for i := 4; i < 8; i++ {
		a[i] = 0
	}
	putBE32(a[8:12], uint32(v>>32))
	putBE32(a[12:16], uint32(v))
}
func (a *adrs) typeClear(t uint32) {
	putBE32(a[16:20], t)
	for i := 20; i < 32; i++ {
		a[i] = 0
	}
}
func (a *adrs) keypair(v uint32)   { putBE32(a[20:24], v) }
func (a *adrs) getKeypair() uint32 { return be32(a[20:24]) }
func (a *adrs) chain(v uint32)     { putBE32(a[24:28], v) }
func (a *adrs) hash(v uint32)      { putBE32(a[28:32], v) }
func (a *adrs) getIndex() uint32   { return be32(a[28:32]) }

type slh struct {
	pkSeed []byte
	state  [8]uint32 // SHA-256(PK.seed ‖ 0^48) 첫 블록을 미리 처리한 상태
}

func newSLH(pkSeed []byte) *slh {
	var blk [64]byte
	copy(blk[:], pkSeed)
	return &slh{pkSeed: pkSeed, state: shaPrefix(blk[:])}
}

// th: F, H, T, PRF 모두 Trunc_n(SHA-256(PK.seed ‖ 0^(64-n) ‖ ADRSc ‖ M))
func (s *slh) th(a *adrs, m []byte) []byte {
	buf := make([]byte, 0, 22+len(m))
	buf = append(buf, a[3])
	buf = append(buf, a[8:16]...)
	buf = append(buf, a[19])
	buf = append(buf, a[20:32]...)
	buf = append(buf, m...)
	h := shaFinish(s.state, 64, buf)
	out := make([]byte, slhN)
	copy(out, h[:slhN])
	return out
}

func (s *slh) chain(x []byte, i, n int, a *adrs) []byte {
	for j := i; j < i+n; j++ {
		a.hash(uint32(j))
		x = s.th(a, x)
	}
	return x
}

func wotsMsg(m []byte) []int {
	out := make([]int, 0, slhLen)
	for _, b := range m[:slhLen1/2] {
		out = append(out, int(b>>4), int(b&15))
	}
	csum := 0
	for _, v := range out {
		csum += slhW - 1 - v
	}
	csum <<= 4
	out = append(out, (csum>>12)&15, (csum>>8)&15, (csum>>4)&15)
	return out
}

func (s *slh) wotsPK(a *adrs, parts [][]byte) []byte {
	pk := *a
	pk.typeClear(adWotsPK)
	pk.keypair(a.getKeypair())
	cat := make([]byte, 0, len(parts)*slhN)
	for _, p := range parts {
		cat = append(cat, p...)
	}
	return s.th(&pk, cat)
}

func (s *slh) wotsPKGen(skSeed []byte, a *adrs) []byte {
	tmp := make([][]byte, slhLen)
	for i := 0; i < slhLen; i++ {
		sk := *a
		sk.typeClear(adWotsPRF)
		sk.keypair(a.getKeypair())
		sk.chain(uint32(i))
		x := s.th(&sk, skSeed)
		a.chain(uint32(i))
		tmp[i] = s.chain(x, 0, slhW-1, a)
	}
	return s.wotsPK(a, tmp)
}

func (s *slh) wotsPKFromSig(sig [][]byte, m []byte, a *adrs) []byte {
	msg := wotsMsg(m)
	tmp := make([][]byte, slhLen)
	for i, v := range msg {
		a.chain(uint32(i))
		tmp[i] = s.chain(sig[i], v, slhW-1-v, a)
	}
	return s.wotsPK(a, tmp)
}

func (s *slh) xmssNode(skSeed []byte, i, z uint32, a *adrs) []byte {
	if z == 0 {
		a.typeClear(adWotsHash)
		a.keypair(i)
		return s.wotsPKGen(skSeed, a)
	}
	l := s.xmssNode(skSeed, 2*i, z-1, a)
	r := s.xmssNode(skSeed, 2*i+1, z-1, a)
	a.typeClear(adTree)
	a.chain(z)
	a.hash(i)
	return s.th(a, append(l, r...))
}

func (s *slh) climb(node []byte, idx uint32, auth [][]byte, a *adrs) []byte {
	for k, au := range auth {
		a.chain(uint32(k + 1))
		if (idx>>uint(k))&1 == 0 {
			a.hash(a.getIndex() / 2)
			node = s.th(a, append(append([]byte(nil), node...), au...))
		} else {
			a.hash((a.getIndex() - 1) / 2)
			node = s.th(a, append(append([]byte(nil), au...), node...))
		}
	}
	return node
}

func (s *slh) xmssPKFromSig(idx uint32, wsig, auth [][]byte, m []byte, a *adrs) []byte {
	a.typeClear(adWotsHash)
	a.keypair(idx)
	node := s.wotsPKFromSig(wsig, m, a)
	a.typeClear(adTree)
	a.hash(idx)
	return s.climb(node, idx, auth, a)
}

func slhHmsg(r, pkSeed, pkRoot, m []byte) []byte {
	inner := sha256Sum(append(append(append(append([]byte(nil), r...), pkSeed...), pkRoot...), m...))
	seed := append(append(append([]byte(nil), r...), pkSeed...), inner[:]...)
	var out []byte
	for c := uint32(0); len(out) < slhM; c++ {
		var ctr [4]byte
		putBE32(ctr[:], c)
		h := sha256Sum(append(append([]byte(nil), seed...), ctr[:]...))
		out = append(out, h[:]...)
	}
	return out[:slhM]
}

// slhKeygen: 씨앗들로 공개키(PK.seed ‖ PK.root)를 계산한다.
func slhPublicKey(skSeed, pkSeed []byte) []byte {
	s := newSLH(pkSeed)
	var a adrs
	a.layer(slhD - 1)
	root := s.xmssNode(skSeed, 0, slhHP, &a)
	return append(append([]byte(nil), pkSeed...), root...)
}

// slhVerify: FIPS 205 순수(pure) 서명 검증. ctx 는 문맥 문자열.
func slhVerify(msg, sig, pk, ctx []byte) bool {
	if len(sig) != slhSigLen || len(pk) != 2*slhN || len(ctx) > 255 {
		return false
	}
	pkSeed, pkRoot := pk[:slhN], pk[slhN:]
	m := append(append([]byte{0, byte(len(ctx))}, ctx...), msg...)
	r := sig[:slhN]
	pos := slhN
	next := func() []byte { b := sig[pos : pos+slhN]; pos += slhN; return b }

	d := slhHmsg(r, pkSeed, pkRoot, m)
	md := d[:25]
	var tree uint64
	for _, b := range d[25:33] {
		tree = tree<<8 | uint64(b)
	}
	tree &= 1<<63 - 1
	leaf := uint32(d[33] & 7)

	s := newSLH(pkSeed)
	var a adrs
	a.tree(tree)
	a.typeClear(adForsTree)
	a.keypair(leaf)

	// FORS
	roots := make([]byte, 0, slhK*slhN)
	for i := 0; i < slhK; i++ {
		bit := i * slhA
		idx := uint32(0)
		for b := 0; b < slhA; b++ {
			p := bit + b
			idx = idx<<1 | uint32(md[p/8]>>(7-uint(p%8))&1)
		}
		sk := next()
		auth := make([][]byte, slhA)
		for j := range auth {
			auth[j] = next()
		}
		a.chain(0)
		a.hash(uint32(i)<<slhA + idx)
		node := s.th(&a, sk)
		node = s.climb(node, idx, auth, &a)
		roots = append(roots, node...)
	}
	fpk := a
	fpk.typeClear(adForsRoots)
	fpk.keypair(a.getKeypair())
	node := s.th(&fpk, roots)

	// 하이퍼트리
	var ha adrs
	for j := 0; j < slhD; j++ {
		wsig := make([][]byte, slhLen)
		for i := range wsig {
			wsig[i] = next()
		}
		auth := make([][]byte, slhHP)
		for i := range auth {
			auth[i] = next()
		}
		if j > 0 {
			leaf = uint32(tree & (1<<slhHP - 1))
			tree >>= slhHP
		}
		ha.layer(uint32(j))
		ha.tree(tree)
		node = s.xmssPKFromSig(leaf, wsig, auth, node, &ha)
	}
	return string(node) == string(pkRoot)
}

// ---------- 서명 (메모장이 답장에 자동으로 찍는 언니의 서명) ----------

func (s *slh) wotsSign(m, skSeed []byte, a *adrs) [][]byte {
	msg := wotsMsg(m)
	sig := make([][]byte, slhLen)
	for i, v := range msg {
		sk := *a
		sk.typeClear(adWotsPRF)
		sk.keypair(a.getKeypair())
		sk.chain(uint32(i))
		x := s.th(&sk, skSeed)
		a.chain(uint32(i))
		sig[i] = s.chain(x, 0, v, a)
	}
	return sig
}

func (s *slh) xmssSign(m, skSeed []byte, idx uint32, a *adrs) ([][]byte, [][]byte) {
	auth := make([][]byte, slhHP)
	for j := 0; j < slhHP; j++ {
		auth[j] = s.xmssNode(skSeed, (idx>>uint(j))^1, uint32(j), a)
	}
	a.typeClear(adWotsHash)
	a.keypair(idx)
	return s.wotsSign(m, skSeed, a), auth
}

func (s *slh) forsSK(skSeed []byte, a *adrs, idx uint32) []byte {
	sk := *a
	sk.typeClear(adForsPRF)
	sk.keypair(a.getKeypair())
	sk.hash(idx)
	return s.th(&sk, skSeed)
}

func (s *slh) forsNode(skSeed []byte, i, z uint32, a *adrs) []byte {
	if z == 0 {
		sk := s.forsSK(skSeed, a, i)
		a.chain(0)
		a.hash(i)
		return s.th(a, sk)
	}
	l := s.forsNode(skSeed, 2*i, z-1, a)
	r := s.forsNode(skSeed, 2*i+1, z-1, a)
	a.chain(z)
	a.hash(i)
	return s.th(a, append(l, r...))
}

func forsIndex(md []byte, i int) uint32 {
	idx := uint32(0)
	for b := 0; b < slhA; b++ {
		p := i*slhA + b
		idx = idx<<1 | uint32(md[p/8]>>(7-uint(p%8))&1)
	}
	return idx
}

// slhSign: FIPS 205 순수(pure) 서명, 결정적(opt_rand = PK.seed). sk = SK.seed‖SK.prf‖PK.seed‖PK.root
func slhSign(msg, sk, ctx []byte) []byte {
	skSeed, skPRF, pkSeed, pkRoot := sk[:slhN], sk[slhN:2*slhN], sk[2*slhN:3*slhN], sk[3*slhN:4*slhN]
	m := append(append([]byte{0, byte(len(ctx))}, ctx...), msg...)
	rr := hmacSHA256(skPRF, pkSeed, m)
	r := rr[:slhN]
	d := slhHmsg(r, pkSeed, pkRoot, m)
	md := d[:25]
	var tree uint64
	for _, b := range d[25:33] {
		tree = tree<<8 | uint64(b)
	}
	tree &= 1<<63 - 1
	leaf := uint32(d[33] & 7)

	s := newSLH(pkSeed)
	var a adrs
	a.tree(tree)
	a.typeClear(adForsTree)
	a.keypair(leaf)
	out := make([]byte, 0, slhSigLen)
	out = append(out, r...)
	roots := make([]byte, 0, slhK*slhN)
	for i := 0; i < slhK; i++ {
		idx := forsIndex(md, i)
		base := uint32(i) << slhA
		out = append(out, s.forsSK(skSeed, &a, base+idx)...)
		auth := make([][]byte, slhA)
		for j := 0; j < slhA; j++ {
			auth[j] = s.forsNode(skSeed, uint32(i)<<(slhA-j)+((idx>>uint(j))^1), uint32(j), &a)
			out = append(out, auth[j]...)
		}
		a.chain(0)
		a.hash(base + idx)
		node := s.th(&a, s.forsSK(skSeed, &a, base+idx))
		roots = append(roots, s.climb(node, idx, auth, &a)...)
	}
	fpk := a
	fpk.typeClear(adForsRoots)
	fpk.keypair(a.getKeypair())
	node := s.th(&fpk, roots)

	var ha adrs
	for j := 0; j < slhD; j++ {
		if j > 0 {
			leaf = uint32(tree & (1<<slhHP - 1))
			tree >>= slhHP
		}
		ha.layer(uint32(j))
		ha.tree(tree)
		wsig, auth := s.xmssSign(node, skSeed, leaf, &ha)
		for _, w := range wsig {
			out = append(out, w...)
		}
		for _, au := range auth {
			out = append(out, au...)
		}
		if j < slhD-1 {
			node = s.xmssPKFromSig(leaf, wsig, auth, node, &ha)
		}
	}
	return out
}

// slhKeypair: 씨앗 세 개로 비밀키(64)·공개키(32)
func slhKeypair(skSeed, skPRF, pkSeed []byte) (sk, pk []byte) {
	pk = slhPublicKey(skSeed, pkSeed)
	sk = append(append(append([]byte(nil), skSeed...), skPRF...), pk...)
	return sk, pk
}
