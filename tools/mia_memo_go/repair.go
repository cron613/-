package main

// MIA 수리기사 — .mia 편지 진단·수리.
//
// 원칙
//  1. 확인된 것만 고친다. v3 은 둘만 아는 말로 꼬리표(HMAC)·AES-GCM·미아의 인장까지, v1 은 CRC, v2 는 열쇠 파일로.
//     확인이 안 되면 아무것도 바꾸지 않는다.
//  2. 상한 원본은 버리지 않는다. 「언니에게.mia.고장-날짜」로 옆에 둔다.
//  3. 편지 안은 읽지 않는다 — 고친 결과(글)는 메모장에 넘길 뿐, 기록하지 않는다.
//
// 고치는 것 (다른 프로그램·사람·디스크가 흔히 내는 상처를 거꾸로 되돌려 보고 확인)
//   이름이 바뀜(언니에게.mia.txt · 언니에게 (1).mia …) · 앞에 BOM · 줄바꿈이 CRLF 로 · 끝에 빈 줄 · 문자표 바뀜(latin-1/cp1252)
//   · 봉투 겉면(머리말 앞 8바이트) 긁힘 · 끊긴 저장(.tmp) · 예비본(.bak) · 읽기 전용
// 시험: repair_test.go

import (
	"bytes"
	"crypto/hmac"
	"crypto/sha256"
	"hash"
	"os"
	"path/filepath"
	"sort"
	"strings"
	"time"
	"unicode/utf8"
)

// RepairResult 는 수리기사의 보고.
type RepairResult struct {
	Path      string    // 편지(고친 뒤의 자리)
	Lines     []string  // 수리기사의 말 (그대로 보여 주면 된다)
	Changed   bool      // 파일을 바꿨나
	OK        bool      // 지금 확인되고 열리는가
	NeedWord  bool      // 말이 있어야 확인할 수 있다
	WrongWord bool      // 그 말로는 열리지 않는다(다시 물으면 된다)
	Text      string    // 열린 글 (OK 일 때) — 메모장에 넘긴다
	Info      *sealInfo // v3 정보 (OK 일 때)
	KeptAs    string    // 상한 원본을 둔 곳
}

func (r *RepairResult) say(code string, args ...string) {
	r.Lines = append(r.Lines, repairLine(code, args...))
}

// Report 는 보고를 한 덩어리 글로.
func (r *RepairResult) Report() string { return strings.Join(r.Lines, "\n\n") }

type candidate struct {
	data   []byte
	steps  []string // 대사 열쇠: bom·crlf·trailing·mojibake·header
	source string   // main · tmp · bak
	path   string
}

// --- 상처를 거꾸로 되돌리는 변환들 -------------------------------------------------

func stripBOM(b []byte) ([]byte, bool) {
	for _, bom := range [][]byte{{0xEF, 0xBB, 0xBF}, {0xFF, 0xFE}, {0xFE, 0xFF}} {
		if bytes.HasPrefix(b, bom) {
			return b[len(bom):], true
		}
	}
	return b, false
}

// crlfPositions: 다른 메모장이 혼자 있던 LF 를 CRLF 로 바꿨다면, 지금의 CR LF 자리들.
// 되돌릴 때 원래부터 CR LF 였던 자리는 알 수 없으므로(암호문에 드물게 있다) 모두 LF 로 · 한 자리만 · 두 자리만 남긴 것을 차례로 맞춰 본다.
func crlfPositions(b []byte) []int {
	var pos []int
	for i := 0; i+1 < len(b); i++ {
		if b[i] == '\r' && b[i+1] == '\n' {
			pos = append(pos, i)
		}
	}
	return pos
}

func crlfBuild(out, b []byte, pos []int, keepA, keepB int) []byte {
	last := 0
	for _, p := range pos {
		out = append(out, b[last:p]...)
		if p == keepA || p == keepB {
			out = append(out, '\r', '\n')
		} else {
			out = append(out, '\n')
		}
		last = p + 2
	}
	return append(out, b[last:]...)
}

// crlfUndos 는 되돌린 모양(모두 LF · 한 자리만 CR LF 로 남김)을 하나씩 visit 에 넘긴다. false 면 멈춘다.
func crlfUndos(b []byte, visit func([]byte) bool) bool {
	pos := crlfPositions(b)
	if len(pos) == 0 {
		return true
	}
	// The visitor consumes each candidate synchronously and copies a match.
	buf := make([]byte, 0, len(b))
	if !visit(crlfBuild(buf[:0], b, pos, -1, -1)) {
		return false
	}
	for _, p := range pos {
		if !visit(crlfBuild(buf[:0], b, pos, p, -1)) {
			return false
		}
	}
	return true
}

// crlfUndos2 는 두 자리를 CR LF 로 남긴 모양들(위치가 k 개면 k(k-1)/2 가지 — 그래서 맨 나중에 한다).
func crlfUndos2(b []byte, visit func([]byte) bool) bool {
	pos := crlfPositions(b)
	if len(pos) < 2 {
		return true
	}
	buf := make([]byte, 0, len(b))
	for i := range pos {
		for j := i + 1; j < len(pos); j++ {
			if !visit(crlfBuild(buf[:0], b, pos, pos[i], pos[j])) {
				return false
			}
		}
	}
	return true
}

// trailingCuts: 끝에 덧붙은 빈 줄·공백·NUL·^Z 를 1~4 바이트까지 하나씩 걷어 낸 것들
func trailingCuts(b []byte) [][]byte {
	var out [][]byte
	for k := 1; k <= 4 && k <= len(b); k++ {
		c := b[len(b)-k]
		if c != '\n' && c != '\r' && c != ' ' && c != '\t' && c != 0 && c != 0x1A {
			break
		}
		out = append(out, b[:len(b)-k])
	}
	return out
}

// cp1252 의 0x80~0x9F 자리 글자 → 바이트 (나머지 0x00~0xFF 는 latin-1 과 같다)
var cp1252Back = map[rune]byte{'€': 0x80, '‚': 0x82, 'ƒ': 0x83, '„': 0x84, '…': 0x85, '†': 0x86, '‡': 0x87,
	'ˆ': 0x88, '‰': 0x89, 'Š': 0x8A, '‹': 0x8B, 'Œ': 0x8C, 'Ž': 0x8E, '‘': 0x91, '’': 0x92, '“': 0x93,
	'”': 0x94, '•': 0x95, '–': 0x96, '—': 0x97, '˜': 0x98, '™': 0x99, 'š': 0x9A, '›': 0x9B, 'œ': 0x9C,
	'ž': 0x9E, 'Ÿ': 0x9F}

// unMojibake: 이진 편지를 latin-1/cp1252 로 읽고 UTF-8 로 저장한 것을 되돌린다
func unMojibake(b []byte) ([]byte, bool) {
	if !utf8.Valid(b) || utf8.RuneCount(b) == len(b) {
		return b, false
	}
	out := make([]byte, 0, len(b))
	for _, r := range string(b) {
		switch {
		case r <= 0xFF:
			out = append(out, byte(r))
		case cp1252Back[r] != 0:
			out = append(out, cp1252Back[r])
		default:
			return b, false
		}
	}
	return out, true
}

// headerFixes: 봉투 겉면(머리글자·판·표지·주제 8바이트)을 판마다 원래 값으로 다시 쓴 것들. 안쪽(소금 등)은 건드리지 않는다.
func headerFixes(b []byte) [][]byte {
	if len(b) < 8 {
		return nil
	}
	if bytes.Equal(b[:4], miaMagic) && b[4] >= 1 && b[4] <= 3 && b[6] == miaSubject && b[7] == 0 {
		return nil // 겉면이 멀쩡하다 — 고칠 것 없다
	}
	var out [][]byte
	for _, h := range [][]byte{{3, 3}, {3, 1}, {1, 0}, {2, 1}} {
		c := append([]byte(nil), b...)
		copy(c, miaMagic)
		c[4], c[5], c[6], c[7] = h[0], h[1], miaSubject, 0
		if !bytes.Equal(c[:8], b[:8]) {
			out = append(out, c)
		}
	}
	return out
}

// 고치는 방법들 — 이 순서로 겹쳐 쓴다. 각자 되돌린 모양을 하나씩 낸다.
var repairOps = []struct {
	code string
	each func([]byte, func([]byte) bool) bool
}{
	{"mojibake", func(b []byte, v func([]byte) bool) bool {
		if c, ok := unMojibake(b); ok {
			return v(c)
		}
		return true
	}},
	{"bom", func(b []byte, v func([]byte) bool) bool {
		if c, ok := stripBOM(b); ok {
			return v(c)
		}
		return true
	}},
	{"crlf", crlfUndos},
	{"crlf2", crlfUndos2}, // 맨 나중에(search 참고)
	{"trailing", func(b []byte, v func([]byte) bool) bool {
		for _, c := range trailingCuts(b) {
			if !v(c) {
				return false
			}
		}
		return true
	}},
	{"header", func(b []byte, v func([]byte) bool) bool {
		for _, c := range headerFixes(b) {
			if !v(c) {
				return false
			}
		}
		return true
	}},
}

// search 는 후보를 하나씩 넘긴다. CRLF 두 자리 복구 안에서는 원래 머리말을 먼저 확인한다.
// 만들어 두지 않고 바로 넘기므로(큰 편지·많은 CR LF 에도) 메모리를 거의 쓰지 않는다. visit 이 false 면 멈춘다.
func search(data []byte, visit func(b []byte, steps []string) bool) {
	n := len(repairOps)
	crlf, crlf2 := opIndex("crlf"), opIndex("crlf2")
	header := opIndex("header")
	for phase := 0; phase < 3; phase++ {
		for size := 0; size <= n; size++ {
			for mask := 0; mask < 1<<n; mask++ {
				twoCRLF := mask&(1<<crlf2) != 0
				fixHeader := mask&(1<<header) != 0
				if bitsSet(mask) != size || mask&(1<<crlf) != 0 && twoCRLF || twoCRLF != (phase > 0) {
					continue
				}
				if twoCRLF && fixHeader != (phase == 2) {
					continue
				}
				var steps []string
				var ops []int
				for k := 0; k < n; k++ {
					if mask&(1<<k) != 0 {
						ops = append(ops, k)
						steps = append(steps, repairOps[k].code)
					}
				}
				var rec func(b []byte, i int) bool
				rec = func(b []byte, i int) bool {
					if i == len(ops) {
						return visit(b, steps)
					}
					// Only earlier operations or header repair can restore the
					// magic bytes. Skip line-ending permutations with no chance.
					if (ops[i] == crlf || ops[i] == crlf2) && !fixHeader && !bytes.HasPrefix(b, miaMagic) {
						return true
					}
					return repairOps[ops[i]].each(b, func(c []byte) bool { return rec(c, i+1) })
				}
				if !rec(data, 0) {
					return
				}
			}
		}
	}
}

func opIndex(code string) int {
	for i, op := range repairOps {
		if op.code == code {
			return i
		}
	}
	return -1
}

func bitsSet(m int) int {
	c := 0
	for ; m > 0; m &= m - 1 {
		c++
	}
	return c
}

// 한 편지에서 맞춰 보는 데 쓰는 시간의 한도 — 넘으면 「고칠 수 없음」(편지는 그대로)
var repairBudget = 20 * time.Second

// --- 확인 ----------------------------------------------------------------------

type verdict int

const (
	vNo       verdict = iota // 확인 안 됨
	vNeedWord                // 모양은 v3 인데 말이 없다
	vYes                     // 확인됨
)

type repairMasterKey struct {
	salt   [16]byte
	pkSeed [16]byte
	iters  uint32
}

// A verifier belongs to one Repair call, so all cached results use the same word.
type repairVerifier struct {
	word string
	macs map[repairMasterKey]hash.Hash
}

// verify 는 c 가 온전한 MIA 편지인지 확인한다. data 를 건드리지 않는다.
func (v *repairVerifier) verify(c candidate) (verdict, string, *sealInfo) {
	b := c.data
	if len(b) < headerSize || !bytes.Equal(b[:4], miaMagic) {
		return vNo, "", nil
	}
	switch b[4] {
	case 3:
		if strings.TrimSpace(v.word) == "" {
			if len(b) >= head3Size+48 {
				return vNeedWord, "", nil
			}
			return vNo, "", nil
		}
		// 머리말만 보고 어느 말이 맞는지 → 그 말로 꼬리표 하나만 맞춰 본다 → 맞을 때만 끝까지 연다(AES-GCM·인장)
		mac := v.v3MAC(b)
		if mac == nil || !v3TagOK(b, mac) {
			return vNo, "", nil
		}
		t, info, err := DecodeWord(append([]byte(nil), b...), v.word)
		if err != nil {
			return vNo, "", nil
		}
		return vYes, t, info
	case 2, 1:
		t, err := Decode(append([]byte(nil), b...), loadKey(filepath.Dir(c.path)))
		if err != nil {
			return vNo, "", nil
		}
		return vYes, t, nil
	}
	return vNo, "", nil
}

// v3MAC: v3 머리말의 공개키 앞 16바이트(pk.seed)는 말에서 바로 나온다(HMAC(master, "MIA seal pk.seed")).
// 그래서 본문을 보기 전에 어느 말 후보가 맞는지 안다. 맞는 것이 없으면 이 머리말에는 그 말이 아니다.
func (v *repairVerifier) v3MAC(b []byte) hash.Hash {
	if !v3HeaderLooksIntact(b) {
		return nil
	}
	key := repairMasterKey{iters: le32(b[48:52])}
	if key.iters < 1000 || key.iters > 5000000 {
		return nil
	}
	copy(key.salt[:], b[16:32])
	copy(key.pkSeed[:], b[52:68])
	if mac, cached := v.macs[key]; cached {
		return mac
	}
	var mac hash.Hash
	for _, cand := range wordCandidates(v.word) {
		m := wordMaster(cand, key.salt[:], int(key.iters))
		if _, pkSeed := sealKeys(m); bytes.Equal(pkSeed, key.pkSeed[:]) {
			_, kMac := subkeys(m, key.salt[:])
			mac = hmac.New(sha256.New, kMac[:])
			break
		}
	}
	// Most candidates change only the body. Cache even mismatches, but bound
	// the cache for damaged inputs that produce many distinct headers.
	if len(v.macs) < 128 {
		v.macs[key] = mac
	}
	return mac
}

func v3HeaderLooksIntact(b []byte) bool {
	return len(b) >= head3Size+48 && bytes.Equal(b[:4], miaMagic) && b[4] == 3 && b[6] == miaSubject && b[7] == 0
}

// v3TagOK verifies the complete candidate with the MAC keyed for its header.
func v3TagOK(b []byte, mac hash.Hash) bool {
	tagAt := len(b) - sha256.Size
	mac.Reset()
	mac.Write(b[:tagAt])
	var want [sha256.Size]byte
	return hmac.Equal(mac.Sum(want[:0]), b[tagAt:])
}

// wordFits: 편지 앞쪽만 보고 말이 맞는지. 머리말이 긁히지 않았다면(앞에 BOM·문자표가 바뀐 정도까지) 바로 안다.
// 돌려줌: known(판단할 수 있었나), fits(맞나)
func (v *repairVerifier) wordFits(data []byte) (known, fits bool) {
	head := data
	if len(head) > 4096 {
		head = head[:4096]
		for k := 0; k < 4 && len(head) > 0 && !utf8.Valid(head); k++ {
			head = head[:len(head)-1] // UTF-8 글자 중간에서 자르지 않는다(문자표 되돌리기가 되도록)
		}
	}
	for _, f := range []func([]byte) ([]byte, bool){
		func(b []byte) ([]byte, bool) { return b, true },
		stripBOM,
		func(b []byte) ([]byte, bool) { c, ok := unMojibake(b); return c, ok },
		func(b []byte) ([]byte, bool) {
			if c, ok := unMojibake(b); ok {
				return stripBOM(c)
			}
			return b, false
		},
	} {
		h, ok := f(head)
		if !ok || !v3HeaderLooksIntact(h) || bytes.Contains(h[:head3Size], []byte("\r\n")) {
			continue
		}
		known = true
		if v.v3MAC(h) != nil {
			return true, true
		}
	}
	return known, false
}

// stamp 는 머리말의 작성 시각 (어느 쪽이 더 새것인지 고를 때)
func stamp(b []byte) uint32 {
	if len(b) < 20 {
		return 0
	}
	if b[4] == 1 {
		return le32(b[16:20])
	}
	return le32(b[12:16])
}

// --- 찾기 ----------------------------------------------------------------------

// letterVariants: 같은 폴더에서 이름이 바뀐 편지(언니에게.mia.txt · 언니에게 (1).mia · 언니에게.MIA …)
func letterVariants(dir string) []string {
	ents, err := os.ReadDir(dir)
	if err != nil {
		return nil
	}
	stem := strings.TrimSuffix(letterName, ".mia")
	var out []string
	for _, e := range ents {
		n := e.Name()
		if e.IsDir() || n == letterName || !strings.HasPrefix(n, stem) {
			continue
		}
		low := strings.ToLower(n)
		if strings.HasSuffix(low, ".tmp") || strings.HasSuffix(low, ".bak") || strings.HasSuffix(low, ".broken") ||
			strings.Contains(n, ".고장-") || strings.Contains(n, ".끊긴저장-") {
			continue
		}
		if strings.Contains(low, ".mia") {
			out = append(out, filepath.Join(dir, n))
		}
	}
	sort.Strings(out)
	return out
}

func readSmall(path string) []byte {
	st, err := os.Stat(path)
	if err != nil || st.IsDir() || st.Size() > maxFileBytes {
		return nil
	}
	b, err := os.ReadFile(path)
	if err != nil {
		return nil
	}
	return b
}

// --- 수리 ----------------------------------------------------------------------

// Repair 는 path 의 편지를 살피고, 확인되는 모양을 찾으면 고친다. dryRun 이면 살피기만 한다.
// path 가 없으면 같은 폴더에서 이름이 바뀐 편지를 찾는다.
func Repair(path, word string, dryRun bool) *RepairResult {
	r := &RepairResult{Path: path}
	r.say("hello")
	dir := filepath.Dir(path)
	target := path
	if strings.HasPrefix(filepath.Base(path), strings.TrimSuffix(letterName, ".mia")) {
		// 이름이 바뀐 편지는 제 이름으로 돌려놓는다 — 단, 그 자리에 다른 편지가 이미 있으면 덮지 않는다
		if t := filepath.Join(dir, letterName); t == path || readSmall(t) == nil {
			target = t
		}
	}
	r.Path = target

	mainPath := path
	main := readSmall(path)
	renamedFrom := ""
	if main == nil && filepath.Base(path) == letterName {
		for _, v := range letterVariants(dir) {
			if b := readSmall(v); b != nil {
				main, mainPath, renamedFrom = b, v, filepath.Base(v)
				break
			}
		}
	} else if path != target {
		renamedFrom = filepath.Base(path)
	}
	tmpPath, bakPath := target+".tmp", target+".bak"
	tmp, bak := readSmall(tmpPath), readSmall(bakPath)
	if main == nil && tmp == nil && bak == nil {
		r.say("not_found")
		return r
	}

	// 1) 원래 편지 그대로 확인
	needWord := false
	deadline := time.Now().Add(repairBudget)
	verifier := repairVerifier{word: word, macs: make(map[repairMasterKey]hash.Hash)}
	try := func(data []byte, source, p string) (candidate, string, *sealInfo, bool) {
		var got candidate
		var text string
		var info *sealInfo
		ok := false
		search(data, func(b []byte, steps []string) bool {
			if time.Now().After(deadline) {
				return false
			}
			if len(b) == 0 {
				return true
			}
			c := candidate{data: b, steps: steps, source: source, path: p}
			switch v, t, i := verifier.verify(c); v {
			case vYes:
				c.data = append([]byte(nil), b...)
				c.steps = append([]string(nil), steps...)
				got, text, info, ok = c, t, i, true
				return false
			case vNeedWord:
				needWord = true
				if strings.TrimSpace(word) == "" && !hasStep(steps, "header") {
					// 원래부터 v3 인 편지(머리말을 우리가 다시 쓴 것이 아님) — 말 없이 더 볼 것 없다
					return false
				}
			}
			return true
		})
		return got, text, info, ok
	}

	// 말이 틀렸다는 것을 머리말만 보고 알 수 있으면 바로 말한다(몇 초씩 헛수고하지 않게)
	if strings.TrimSpace(word) != "" {
		anyKnown, anyFits := false, false
		for _, d := range [][]byte{main, tmp, bak} {
			if d == nil {
				continue
			}
			k, f := verifier.wordFits(d)
			anyKnown, anyFits = anyKnown || k, anyFits || f
		}
		if anyKnown && !anyFits {
			r.WrongWord = true
			r.say("wrong_word")
			r.say("unfixable")
			r.say("bye_unfixed")
			return r
		}
	}

	var best candidate
	var text string
	var info *sealInfo
	found := false
	if main != nil {
		best, text, info, found = try(main, "main", mainPath)
	}
	// 2) 끊긴 저장(.tmp): 원래 편지가 상했으면 그것으로, 둘 다 온전하면 더 새것으로
	if tmp != nil {
		if c, t, i, ok := try(tmp, "tmp", tmpPath); ok && (!found || stamp(c.data) > stamp(best.data)) {
			best, text, info, found = c, t, i, true
		}
	}
	// 3) 예비본(.bak)
	if !found && bak != nil {
		best, text, info, found = try(bak, "bak", bakPath)
	}

	if !found {
		if needWord {
			r.NeedWord = true
			r.say("need_word")
			return r
		}
		if main != nil && !bytes.HasPrefix(main, miaMagic) && !looksLikeBrokenMia(main) {
			r.say("not_mia")
			return r
		}
		if strings.TrimSpace(word) != "" {
			r.WrongWord = true
			r.say("wrong_word")
		}
		r.say("unfixable")
		r.say("bye_unfixed")
		return r
	}

	// 무엇을 했나
	clean := best.source == "main" && len(best.steps) == 0 && renamedFrom == "" && mainPath == target
	if renamedFrom != "" {
		r.say("renamed", renamedFrom)
	}
	for _, s := range best.steps {
		r.say(s)
	}
	switch best.source {
	case "tmp":
		if main != nil && found {
			if _, _, _, mainOK := try(main, "main", mainPath); mainOK {
				r.say("newer_tmp")
			} else {
				r.say("from_tmp")
			}
		} else {
			r.say("from_tmp")
		}
	case "bak":
		r.say("from_bak")
	}
	r.OK, r.Text, r.Info = true, text, info

	if clean {
		r.Lines = r.Lines[:1]
		r.say("healthy")
		if tmp != nil && !dryRun { // 원래 편지가 더 새것인 끊긴 저장본은 옆으로
			kept := target + ".끊긴저장-" + time.Now().Format("20060102-150405")
			if os.Rename(tmpPath, kept) == nil {
				r.say("kept_tmp", filepath.Base(kept))
			}
		}
		r.sealLine()
		return r
	}
	if dryRun {
		r.say("dry_run")
		r.sealLine()
		return r
	}

	// 고친 편지를 제자리에. 상한 원본은 옆에 둔다 — 그 보존 자체가 실패하면(디스크·권한)
	// 유일한 사본을 지우는 셈이니 제자리를 덮지 않고 그대로 멈춘다.
	if main != nil {
		r.KeptAs = target + ".고장-" + time.Now().Format("20060102-150405")
		if err := copyFile(mainPath, r.KeptAs); err != nil {
			r.KeptAs = ""
			r.OK, r.Text, r.Info = false, "", nil
			r.say("write_fail", err.Error())
			return r
		}
	}
	err := atomicWrite(target, best.data)
	if err != nil && os.IsPermission(err) {
		if os.Chmod(target, 0o644) == nil {
			if err = atomicWrite(target, best.data); err == nil {
				r.say("readonly")
			}
		}
	}
	if err != nil {
		r.OK, r.Text, r.Info = false, "", nil
		r.say("write_fail", err.Error())
		return r
	}
	r.Changed = true
	if mainPath != target {
		os.Remove(mainPath) // 이름이 바뀐 것은 고장 사본을 남겼으니 치운다
	}
	if best.source == "tmp" {
		os.Remove(tmpPath)
	} else if tmp != nil {
		kept := target + ".끊긴저장-" + time.Now().Format("20060102-150405")
		if os.Rename(tmpPath, kept) == nil {
			r.say("kept_tmp", filepath.Base(kept))
		}
	}
	if r.KeptAs != "" {
		r.say("kept", filepath.Base(r.KeptAs))
	}
	r.sealLine()
	r.say("bye")
	return r
}

func (r *RepairResult) sealLine() {
	if r.Info == nil {
		return
	}
	if r.Info.sealed {
		r.say("sealed")
	} else {
		r.say("seal_bad")
	}
}

func copyFile(src, dst string) error {
	b, err := os.ReadFile(src)
	if err != nil {
		return err
	}
	return atomicWrite(dst, b)
}

// prepareWeb: 브라우저 메모장을 띄우기 전에. 말이 필요 없는 편지는 열고(안 열리면 수리기사), 말이 필요하면 빈 글로 둔다
// (브라우저가 말을 묻고 /api/word 에서 수리기사가 함께 본다). 돌려줌: 글, (고친 뒤의) 경로, 수리 보고, 오류.
func prepareWeb(path string) (string, string, string, error) {
	if isWordLocked(path) {
		return "", path, "", nil
	}
	if t, err := ReadText(path); err == nil {
		return t, path, "", nil
	}
	r := Repair(path, "", false)
	switch {
	case r.OK:
		return r.Text, r.Path, r.Report(), nil
	case r.NeedWord:
		return "", path, "", nil
	}
	return "", path, "", errorString(r.Report())
}

type errorString string

func (e errorString) Error() string { return string(e) }

func hasStep(steps []string, code string) bool {
	for _, s := range steps {
		if s == code {
			return true
		}
	}
	return false
}
