package main

// 무거운 표준 패키지(compress/zlib, crypto/sha256, encoding/binary, hash/crc32)를 대신하는 작은 구현.
// .mia 형식에 필요한 만큼만: SHA-256, CRC-32, Adler-32, zlib 풀기(전체 규격), zlib 싸기(저장 블록).
// codec_test.go 가 표준 패키지와 결과가 같은지 확인한다.

import "errors"

// ---------- 리틀 엔디언 ----------
func le16(b []byte) uint16 { return uint16(b[0]) | uint16(b[1])<<8 }
func le32(b []byte) uint32 {
	return uint32(b[0]) | uint32(b[1])<<8 | uint32(b[2])<<16 | uint32(b[3])<<24
}
func put16(b []byte, v uint16) { b[0], b[1] = byte(v), byte(v>>8) }
func put32(b []byte, v uint32) {
	b[0], b[1], b[2], b[3] = byte(v), byte(v>>8), byte(v>>16), byte(v>>24)
}
func be32(b []byte) uint32 {
	return uint32(b[0])<<24 | uint32(b[1])<<16 | uint32(b[2])<<8 | uint32(b[3])
}
func putBE32(b []byte, v uint32) {
	b[0], b[1], b[2], b[3] = byte(v>>24), byte(v>>16), byte(v>>8), byte(v)
}

// ---------- SHA-256 ----------
var shaK = [64]uint32{
	0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
	0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
	0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
	0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
	0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
	0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
	0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
	0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
}

func rotr(x uint32, n uint) uint32 { return x>>n | x<<(32-n) }

var shaIV = [8]uint32{0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19}

// shaCompress 는 64바이트 블록들을 h 에 더한다.
func shaCompress(h *[8]uint32, p []byte) {
	var w [64]uint32
	for ; len(p) >= 64; p = p[64:] {
		for i := 0; i < 16; i++ {
			w[i] = be32(p[i*4:])
		}
		for i := 16; i < 64; i++ {
			s0 := rotr(w[i-15], 7) ^ rotr(w[i-15], 18) ^ w[i-15]>>3
			s1 := rotr(w[i-2], 17) ^ rotr(w[i-2], 19) ^ w[i-2]>>10
			w[i] = w[i-16] + s0 + w[i-7] + s1
		}
		a, b, c, d, e, f, g, hh := h[0], h[1], h[2], h[3], h[4], h[5], h[6], h[7]
		for i := 0; i < 64; i++ {
			t1 := hh + (rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25)) + (e&f ^ ^e&g) + shaK[i] + w[i]
			t2 := (rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22)) + (a&b ^ a&c ^ b&c)
			hh, g, f, e, d, c, b, a = g, f, e, d+t1, c, b, a, t1+t2
		}
		h[0] += a
		h[1] += b
		h[2] += c
		h[3] += d
		h[4] += e
		h[5] += f
		h[6] += g
		h[7] += hh
	}
}

// shaFinish: 앞부분(prefixLen 바이트, 64의 배수)을 이미 처리한 상태 h 에서 나머지 rest 를 마저 처리한다.
// 짧은 입력은 힙을 쓰지 않는다.
func shaFinish(h [8]uint32, prefixLen int, rest []byte) [32]byte {
	full := len(rest) / 64 * 64
	shaCompress(&h, rest[:full])
	tail := rest[full:]
	var buf [128]byte
	n := copy(buf[:], tail)
	buf[n] = 0x80
	size := 64
	if n+9 > 64 {
		size = 128
	}
	bits := uint64(prefixLen+len(rest)) * 8
	putBE32(buf[size-8:], uint32(bits>>32))
	putBE32(buf[size-4:], uint32(bits))
	shaCompress(&h, buf[:size])
	var out [32]byte
	for i, v := range h {
		putBE32(out[i*4:], v)
	}
	return out
}

func sha256Sum(msg []byte) [32]byte { return shaFinish(shaIV, 0, msg) }

// shaPrefix: 64바이트 앞부분을 처리해 둔 상태(같은 앞부분을 여러 번 해시할 때).
func shaPrefix(block []byte) [8]uint32 {
	h := shaIV
	shaCompress(&h, block[:64])
	return h
}

// ---------- CRC-32 (IEEE) / Adler-32 ----------
var crcTable = func() (t [256]uint32) {
	for i := range t {
		c := uint32(i)
		for k := 0; k < 8; k++ {
			if c&1 != 0 {
				c = 0xEDB88320 ^ c>>1
			} else {
				c >>= 1
			}
		}
		t[i] = c
	}
	return
}()

func crc32IEEE(b []byte) uint32 {
	c := ^uint32(0)
	for _, x := range b {
		c = crcTable[byte(c)^x] ^ c>>8
	}
	return ^c
}

func adler32(b []byte) uint32 {
	s1, s2 := uint32(1), uint32(0)
	for len(b) > 0 {
		n := imin(len(b), 5552)
		for _, x := range b[:n] {
			s1 += uint32(x)
			s2 += s1
		}
		s1 %= 65521
		s2 %= 65521
		b = b[n:]
	}
	return s2<<16 | s1
}

// ---------- zlib 싸기: 압축하지 않는 저장 블록 (편지는 몇 KB라 충분하고, 어디서나 풀린다) ----------
func zlibStore(raw []byte) []byte { return zlibStoreInto(nil, raw) }

// zlibStoreInto 는 prefix 뒤에 이어 쓴다. 필요한 크기를 미리 계산해 한 번만 할당한다.
func zlibStoreInto(prefix, raw []byte) []byte {
	out := make([]byte, len(prefix), len(prefix)+len(raw)+(len(raw)/65535+1)*5+6)
	copy(out, prefix)
	out = append(out, 0x78, 0x01)
	for i := 0; ; {
		n := imin(len(raw)-i, 65535)
		last := byte(0)
		if i+n == len(raw) {
			last = 1
		}
		out = append(out, last, byte(n), byte(n>>8), ^byte(n), ^byte(n>>8))
		out = append(out, raw[i:i+n]...)
		i += n
		if last == 1 {
			break
		}
	}
	var a [4]byte
	putBE32(a[:], adler32(raw))
	return append(out, a[:]...)
}

// ---------- zlib 풀기: RFC 1950/1951 전체 (파이썬 zlib 압축본도 푼다) ----------
var errInflate = errors.New("inflate")

type bitReader struct {
	in   []byte
	pos  int
	bit  uint32
	nbit uint
}

func (r *bitReader) bits(n uint) (uint32, error) {
	for r.nbit < n {
		if r.pos >= len(r.in) {
			return 0, errInflate
		}
		r.bit |= uint32(r.in[r.pos]) << r.nbit
		r.pos++
		r.nbit += 8
	}
	v := r.bit & (1<<n - 1)
	r.bit >>= n
	r.nbit -= n
	return v, nil
}

type huffman struct {
	count  [16]uint16
	symbol []uint16
}

func newHuffman(lengths []uint8) *huffman {
	h := &huffman{symbol: make([]uint16, len(lengths))}
	for _, l := range lengths {
		h.count[l]++
	}
	h.count[0] = 0
	var offs [16]uint16
	for i := 1; i < 16; i++ {
		offs[i] = offs[i-1] + h.count[i-1]
	}
	for s, l := range lengths {
		if l != 0 {
			h.symbol[offs[l]] = uint16(s)
			offs[l]++
		}
	}
	return h
}

func (r *bitReader) decode(h *huffman) (int, error) {
	code, first, index := 0, 0, 0
	for l := 1; l < 16; l++ {
		b, err := r.bits(1)
		if err != nil {
			return 0, err
		}
		code |= int(b)
		cnt := int(h.count[l])
		if code-cnt < first {
			return int(h.symbol[index+(code-first)]), nil
		}
		index += cnt
		first += cnt
		first <<= 1
		code <<= 1
	}
	return 0, errInflate
}

var (
	lenBase  = [29]uint16{3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31, 35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258}
	lenExtra = [29]uint8{0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0}
	dstBase  = [30]uint16{1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193, 257, 385, 513, 769, 1025, 1537, 2049, 3073, 4097, 6145, 8193, 12289, 16385, 24577}
	dstExtra = [30]uint8{0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13, 13}
	clOrder  = [19]uint8{16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15}
)

var fixedLit, fixedDst *huffman

func fixedTables() (*huffman, *huffman) {
	if fixedLit != nil {
		return fixedLit, fixedDst
	}
	l := make([]uint8, 288)
	for i := range l {
		switch {
		case i < 144:
			l[i] = 8
		case i < 256:
			l[i] = 9
		case i < 280:
			l[i] = 7
		default:
			l[i] = 8
		}
	}
	d := make([]uint8, 30)
	for i := range d {
		d[i] = 5
	}
	fixedLit, fixedDst = newHuffman(l), newHuffman(d)
	return fixedLit, fixedDst
}

func (r *bitReader) dynamicTables() (*huffman, *huffman, error) {
	hl, err1 := r.bits(5)
	hd, err2 := r.bits(5)
	hc, err3 := r.bits(4)
	if err1 != nil || err2 != nil || err3 != nil {
		return nil, nil, errInflate
	}
	nlen, ndist, ncode := int(hl)+257, int(hd)+1, int(hc)+4
	var cl [19]uint8
	for i := 0; i < ncode; i++ {
		v, err := r.bits(3)
		if err != nil {
			return nil, nil, err
		}
		cl[clOrder[i]] = uint8(v)
	}
	ch := newHuffman(cl[:])
	lengths := make([]uint8, nlen+ndist)
	for i := 0; i < len(lengths); {
		sym, err := r.decode(ch)
		if err != nil {
			return nil, nil, err
		}
		if sym < 16 {
			lengths[i] = uint8(sym)
			i++
			continue
		}
		var rep int
		var val uint8
		switch sym {
		case 16:
			if i == 0 {
				return nil, nil, errInflate
			}
			v, err := r.bits(2)
			if err != nil {
				return nil, nil, err
			}
			val, rep = lengths[i-1], 3+int(v)
		case 17:
			v, err := r.bits(3)
			if err != nil {
				return nil, nil, err
			}
			rep = 3 + int(v)
		default:
			v, err := r.bits(7)
			if err != nil {
				return nil, nil, err
			}
			rep = 11 + int(v)
		}
		if i+rep > len(lengths) {
			return nil, nil, errInflate
		}
		for ; rep > 0; rep-- {
			lengths[i] = val
			i++
		}
	}
	return newHuffman(lengths[:nlen]), newHuffman(lengths[nlen:]), nil
}

func zlibInflate(in []byte, limit int) ([]byte, error) {
	if len(in) < 6 || (uint16(in[0])<<8|uint16(in[1]))%31 != 0 || in[0]&0x0F != 8 || in[1]&0x20 != 0 {
		return nil, errInflate
	}
	r := &bitReader{in: in, pos: 2}
	out := make([]byte, 0, limit)
	for {
		final, err := r.bits(1)
		if err != nil {
			return nil, err
		}
		kind, err := r.bits(2)
		if err != nil {
			return nil, err
		}
		switch kind {
		case 0:
			r.bit, r.nbit = 0, 0
			if r.pos+4 > len(in) {
				return nil, errInflate
			}
			n := int(le16(in[r.pos:]))
			if uint16(n) != ^le16(in[r.pos+2:]) || r.pos+4+n > len(in) || len(out)+n > limit {
				return nil, errInflate
			}
			out = append(out, in[r.pos+4:r.pos+4+n]...)
			r.pos += 4 + n
		case 1, 2:
			var lit, dst *huffman
			if kind == 1 {
				lit, dst = fixedTables()
			} else if lit, dst, err = r.dynamicTables(); err != nil {
				return nil, err
			}
			for {
				sym, err := r.decode(lit)
				if err != nil {
					return nil, err
				}
				if sym < 256 {
					if len(out) >= limit {
						return nil, errInflate
					}
					out = append(out, byte(sym))
				} else if sym == 256 {
					break
				} else {
					sym -= 257
					if sym >= 29 {
						return nil, errInflate
					}
					e, err := r.bits(uint(lenExtra[sym]))
					if err != nil {
						return nil, err
					}
					length := int(lenBase[sym]) + int(e)
					ds, err := r.decode(dst)
					if err != nil || ds >= 30 {
						return nil, errInflate
					}
					e, err = r.bits(uint(dstExtra[ds]))
					if err != nil {
						return nil, err
					}
					dist := int(dstBase[ds]) + int(e)
					if dist > len(out) || len(out)+length > limit {
						return nil, errInflate
					}
					for k := 0; k < length; k++ {
						out = append(out, out[len(out)-dist])
					}
				}
				if len(out) > limit {
					return nil, errInflate
				}
			}
		default:
			return nil, errInflate
		}
		if len(out) > limit {
			return nil, errInflate
		}
		if final == 1 {
			break
		}
	}
	if r.pos+4 > len(in) || be32(in[r.pos:]) != adler32(out) {
		return nil, errInflate
	}
	return out, nil
}

// ---------- HMAC-SHA256 (RFC 2104) ----------
func hmacSHA256(key []byte, parts ...[]byte) [32]byte {
	if len(key) > 64 {
		k := sha256Sum(key)
		key = k[:]
	}
	var ipad, opad [64]byte
	copy(ipad[:], key)
	copy(opad[:], key)
	for i := range ipad {
		ipad[i] ^= 0x36
		opad[i] ^= 0x5c
	}
	n := 64
	for _, p := range parts {
		n += len(p)
	}
	inner := make([]byte, 0, n)
	inner = append(inner, ipad[:]...)
	for _, p := range parts {
		inner = append(inner, p...)
	}
	ih := sha256Sum(inner)
	outer := make([]byte, 0, 96)
	outer = append(outer, opad[:]...)
	outer = append(outer, ih[:]...)
	return sha256Sum(outer)
}

// ---------- PBKDF2-HMAC-SHA256 (RFC 8018) ----------
// ipad/opad 상태를 미리 계산해 반복 한 번에 압축 두 번만 한다.
func pbkdf2SHA256(pass, salt []byte, iter, keyLen int) []byte {
	key := pass
	if len(key) > 64 {
		k := sha256Sum(key)
		key = k[:]
	}
	var ipad, opad [64]byte
	copy(ipad[:], key)
	copy(opad[:], key)
	for i := range ipad {
		ipad[i] ^= 0x36
		opad[i] ^= 0x5c
	}
	ih, oh := shaPrefix(ipad[:]), shaPrefix(opad[:])
	out := make([]byte, 0, keyLen+32)
	msg := make([]byte, len(salt)+4)
	copy(msg, salt)
	for block := uint32(1); len(out) < keyLen; block++ {
		putBE32(msg[len(salt):], block)
		in := shaFinish(ih, 64, msg)
		u := shaFinish(oh, 64, in[:])
		t := u
		for i := 1; i < iter; i++ {
			in = shaFinish(ih, 64, u[:])
			u = shaFinish(oh, 64, in[:])
			for j := range t {
				t[j] ^= u[j]
			}
		}
		out = append(out, t[:]...)
	}
	return out[:keyLen]
}
