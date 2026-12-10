// Package slhshake implements SLH-DSA-SHAKE-256s (FIPS 205, §11.2 SHAKE-based
// instantiation, security category 5: n=32, h=64, d=8, h'=8, a=14, k=22).
//
// 이 패키지는 MIA 런처가 내장된 설치 묶음(해시 목록)이 위조·손상되지 않았는지 확인하는
// 데만 쓴다 — 지킬 "비밀"이 있어서가 아니라(설치 파일은 공개된 게임이다), 전자서명으로
// "이 해시 목록은 내가(빌드 시점에) 만든 그대로"임을 증명하는 변조 감지 용도다.
//
// 같은 구조(WOTS+/XMSS/FORS/하이퍼트리)를 쓰는 tools/mia_memo_go/slhdsa.go
// (SLH-DSA-SHA2-128f, 편지 서명용)와 알고리즘은 같다 — 다른 건 해시 함수와 파라미터뿐이다.
// SHAKE256 은 블록 크기 제약이 없는 XOF(스펀지)라서 SHA2 판과 달리 ADRS 를 22바이트로
// 압축하지 않고 32바이트 그대로 쓴다(FIPS 205 §11.2).
package slhshake

import "crypto/sha3"

const (
	N        = 32  // 보안 파라미터(바이트) — 256비트
	H        = 64  // 하이퍼트리 전체 높이
	D        = 8   // 레이어 수
	HPrime   = 8   // 레이어 하나의 높이 (H/D)
	A        = 14  // FORS 트리 높이
	K        = 22  // FORS 트리 개수
	W        = 16  // Winternitz 매개변수
	Len1     = 64  // ceil(8*N/log2(W))
	Len2     = 3   // floor(log2(Len1*(W-1))/log2(W)) + 1
	Len      = Len1 + Len2
	M        = 47  // 다이제스트 길이(바이트) = ceil(K*A/8) + ceil((H-HPrime)/8) + ceil(HPrime/8)
	mdBytes  = 39  // ceil(K*A/8) = ceil(22*14/8)
	treeByte = 7   // ceil((H-HPrime)/8) = ceil(56/8) — 56비트가 정확히 들어맞아 버리는 비트 없음
	// leaf 는 HPrime=8비트 = 정확히 1바이트, 버리는 비트 없음

	PKBytes  = 2 * N
	SKBytes  = 4 * N
	SigBytes = N * (1 + K*(1+A) + H + D*Len)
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

func putBE32(b []byte, v uint32) {
	b[0] = byte(v >> 24)
	b[1] = byte(v >> 16)
	b[2] = byte(v >> 8)
	b[3] = byte(v)
}
func be32(b []byte) uint32 {
	return uint32(b[0])<<24 | uint32(b[1])<<16 | uint32(b[2])<<8 | uint32(b[3])
}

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
}

func newSLH(pkSeed []byte) *slh { return &slh{pkSeed: pkSeed} }

// th 는 F·H·T_len·PRF 전부에 쓰는 하나의 틀(FIPS 205 §11.2):
// SHAKE256(PK.seed ‖ ADRS(32바이트 그대로) ‖ M, 8*N 비트로 짜낸다).
func (s *slh) th(a *adrs, m []byte) []byte {
	x := sha3.NewSHAKE256()
	x.Write(s.pkSeed)
	x.Write(a[:])
	x.Write(m)
	out := make([]byte, N)
	x.Read(out)
	return out
}

func (s *slh) prf(skSeed []byte, a *adrs) []byte { return s.th(a, skSeed) }

func (s *slh) chain(x []byte, i, n int, a *adrs) []byte {
	for j := i; j < i+n; j++ {
		a.hash(uint32(j))
		x = s.th(a, x)
	}
	return x
}

func wotsMsg(m []byte) []int {
	out := make([]int, 0, Len)
	for _, b := range m[:Len1/2] {
		out = append(out, int(b>>4), int(b&15))
	}
	csum := 0
	for _, v := range out {
		csum += W - 1 - v
	}
	// Len2=3 자리(니블)에 맞춰 4비트 왼쪽으로 민 뒤 위 세 니블만 쓴다 — SHA2-128f 구현과
	// 똑같은 방식(Len2 가 둘 다 3이라 식도 그대로 맞는다; FIPS 205 알고리즘 7).
	csum <<= 4
	out = append(out, (csum>>12)&15, (csum>>8)&15, (csum>>4)&15)
	return out
}

func (s *slh) wotsPK(a *adrs, parts [][]byte) []byte {
	pk := *a
	pk.typeClear(adWotsPK)
	pk.keypair(a.getKeypair())
	cat := make([]byte, 0, len(parts)*N)
	for _, p := range parts {
		cat = append(cat, p...)
	}
	return s.th(&pk, cat)
}

func (s *slh) wotsPKGen(skSeed []byte, a *adrs) []byte {
	tmp := make([][]byte, Len)
	for i := 0; i < Len; i++ {
		sk := *a
		sk.typeClear(adWotsPRF)
		sk.keypair(a.getKeypair())
		sk.chain(uint32(i))
		x := s.prf(skSeed, &sk)
		a.chain(uint32(i))
		tmp[i] = s.chain(x, 0, W-1, a)
	}
	return s.wotsPK(a, tmp)
}

func (s *slh) wotsSign(m, skSeed []byte, a *adrs) [][]byte {
	msg := wotsMsg(m)
	sig := make([][]byte, Len)
	for i, v := range msg {
		sk := *a
		sk.typeClear(adWotsPRF)
		sk.keypair(a.getKeypair())
		sk.chain(uint32(i))
		x := s.prf(skSeed, &sk)
		a.chain(uint32(i))
		sig[i] = s.chain(x, 0, v, a)
	}
	return sig
}

func (s *slh) wotsPKFromSig(sig [][]byte, m []byte, a *adrs) []byte {
	msg := wotsMsg(m)
	tmp := make([][]byte, Len)
	for i, v := range msg {
		a.chain(uint32(i))
		tmp[i] = s.chain(sig[i], v, W-1-v, a)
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

func (s *slh) xmssSign(m, skSeed []byte, idx uint32, a *adrs) ([][]byte, [][]byte) {
	auth := make([][]byte, HPrime)
	for j := 0; j < HPrime; j++ {
		auth[j] = s.xmssNode(skSeed, (idx>>uint(j))^1, uint32(j), a)
	}
	a.typeClear(adWotsHash)
	a.keypair(idx)
	return s.wotsSign(m, skSeed, a), auth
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

func (s *slh) forsSK(skSeed []byte, a *adrs, idx uint32) []byte {
	sk := *a
	sk.typeClear(adForsPRF)
	sk.keypair(a.getKeypair())
	sk.hash(idx)
	return s.prf(skSeed, &sk)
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
	for b := 0; b < A; b++ {
		p := i*A + b
		idx = idx<<1 | uint32(md[p/8]>>(7-uint(p%8))&1)
	}
	return idx
}

// hMsg: SHAKE256(R ‖ PK.seed ‖ PK.root ‖ M, 8*M 비트) — SHA2 판과 달리 안쪽 다이제스트
// 단계가 없다(XOF 라 바로 원하는 길이를 짜낼 수 있다).
func hMsg(r, pkSeed, pkRoot, m []byte) []byte {
	x := sha3.NewSHAKE256()
	x.Write(r)
	x.Write(pkSeed)
	x.Write(pkRoot)
	x.Write(m)
	out := make([]byte, M)
	x.Read(out)
	return out
}

// prfMsg: SHAKE256(SK.prf ‖ opt_rand ‖ M, 8*N 비트).
func prfMsg(skPRF, optRand, m []byte) []byte {
	x := sha3.NewSHAKE256()
	x.Write(skPRF)
	x.Write(optRand)
	x.Write(m)
	out := make([]byte, N)
	x.Read(out)
	return out
}

func splitDigest(d []byte) (md []byte, tree uint64, leaf uint32) {
	md = d[:mdBytes]
	for _, b := range d[mdBytes : mdBytes+treeByte] {
		tree = tree<<8 | uint64(b)
	}
	leaf = uint32(d[mdBytes+treeByte])
	return
}

// PublicKey 는 씨앗들로 공개키(PK.seed ‖ PK.root)를 계산한다.
func PublicKey(skSeed, pkSeed []byte) []byte {
	s := newSLH(pkSeed)
	var a adrs
	a.layer(D - 1)
	root := s.xmssNode(skSeed, 0, HPrime, &a)
	return append(append([]byte(nil), pkSeed...), root...)
}

// Keypair 는 씨앗 세 개(각 N바이트)로 비밀키(SKBytes)·공개키(PKBytes)를 만든다.
func Keypair(skSeed, skPRF, pkSeed []byte) (sk, pk []byte) {
	pk = PublicKey(skSeed, pkSeed)
	sk = append(append(append([]byte(nil), skSeed...), skPRF...), pk...)
	return sk, pk
}

// Sign: FIPS 205 순수(pure) 서명, 결정적(opt_rand = PK.seed) — 빌드할 때만 부른다.
func Sign(msg, sk, ctx []byte) []byte {
	skSeed, skPRF, pkSeed, pkRoot := sk[:N], sk[N:2*N], sk[2*N:3*N], sk[3*N:4*N]
	m := append(append([]byte{0, byte(len(ctx))}, ctx...), msg...)
	r := prfMsg(skPRF, pkSeed, m)
	d := hMsg(r, pkSeed, pkRoot, m)
	md, tree, leaf := splitDigest(d)
	tree &= 1<<(H-HPrime) - 1

	s := newSLH(pkSeed)
	var a adrs
	a.tree(tree)
	a.typeClear(adForsTree)
	a.keypair(leaf)
	out := make([]byte, 0, SigBytes)
	out = append(out, r...)
	roots := make([]byte, 0, K*N)
	for i := 0; i < K; i++ {
		idx := forsIndex(md, i)
		base := uint32(i) << A
		out = append(out, s.forsSK(skSeed, &a, base+idx)...)
		auth := make([][]byte, A)
		for j := 0; j < A; j++ {
			auth[j] = s.forsNode(skSeed, uint32(i)<<(A-j)+((idx>>uint(j))^1), uint32(j), &a)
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
	for j := 0; j < D; j++ {
		if j > 0 {
			leaf = uint32(tree & (1<<HPrime - 1))
			tree >>= HPrime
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
		if j < D-1 {
			node = s.xmssPKFromSig(leaf, wsig, auth, node, &ha)
		}
	}
	return out
}

// Verify: FIPS 205 순수(pure) 서명 검증 — 런처가 실행할 때 부르는 쪽.
func Verify(msg, sig, pk, ctx []byte) bool {
	if len(sig) != SigBytes || len(pk) != PKBytes || len(ctx) > 255 {
		return false
	}
	pkSeed, pkRoot := pk[:N], pk[N:]
	m := append(append([]byte{0, byte(len(ctx))}, ctx...), msg...)
	r := sig[:N]
	pos := N
	next := func() []byte { b := sig[pos : pos+N]; pos += N; return b }

	d := hMsg(r, pkSeed, pkRoot, m)
	md, tree, leaf := splitDigest(d)
	tree &= 1<<(H-HPrime) - 1

	s := newSLH(pkSeed)
	var a adrs
	a.tree(tree)
	a.typeClear(adForsTree)
	a.keypair(leaf)

	roots := make([]byte, 0, K*N)
	for i := 0; i < K; i++ {
		idx := forsIndex(md, i)
		sk := next()
		auth := make([][]byte, A)
		for j := range auth {
			auth[j] = next()
		}
		a.chain(0)
		a.hash(uint32(i)<<A + idx)
		node := s.th(&a, sk)
		node = s.climb(node, idx, auth, &a)
		roots = append(roots, node...)
	}
	fpk := a
	fpk.typeClear(adForsRoots)
	fpk.keypair(a.getKeypair())
	node := s.th(&fpk, roots)

	var ha adrs
	for j := 0; j < D; j++ {
		wsig := make([][]byte, Len)
		for i := range wsig {
			wsig[i] = next()
		}
		auth := make([][]byte, HPrime)
		for i := range auth {
			auth[i] = next()
		}
		if j > 0 {
			leaf = uint32(tree & (1<<HPrime - 1))
			tree >>= HPrime
		}
		ha.layer(uint32(j))
		ha.tree(tree)
		node = s.xmssPKFromSig(leaf, wsig, auth, node, &ha)
	}
	return string(node) == string(pkRoot)
}
