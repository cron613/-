package main

// 말 규칙 — 게임의 mia_letter.py 「말 규칙」과 글자 하나까지 같아야 한다.
// 같은 말을 기억하고 있는데 입력 방식 때문에 글자(바이트)가 달라 편지가 안 열리는 일을 막는다.
//
//	wordKey(말)        잠글 때 쓰는 말: 보이지 않는 글자 빼기 → 전각을 반각으로 → 풀어 쓴 한글 자모 합치기
//	                   → 띄어쓰기 모두 빼기 → 영문 소문자
//	wordCandidates(말) 열 때 맞춰 보는 말들: wordKey → 적은 말 그대로 → 마지막 한 글자 뺀 말(v3.19 까지의 버그)
//	                   → 영문 자판으로 친 한글(rPfksakfdl → 계란말이) · Caps Lock 까지 · 한글 자판으로 친 영문(메ㅔㅣㄷ → apple)
//
// 시험: codec_test.go TestWordRuleSameAsPython 이 tests/letter_vectors/word_rule.json(파이썬이 만듦)과 맞춰 본다.

import "strings"

func isInvisible(r rune) bool {
	switch r {
	case 0x00AD, 0x034F, 0x061C, 0x115F, 0x1160, 0x17B4, 0x17B5, 0x3164, 0xFEFF, 0xFFA0:
		return true
	}
	return (r >= 0x180B && r < 0x180F) || (r >= 0x200B && r < 0x2010) || (r >= 0x202A && r < 0x202F) ||
		(r >= 0x2060 && r < 0x2065) || (r >= 0x2066 && r < 0x2070) || (r >= 0xFE00 && r < 0xFE10)
}

func isWordSpace(r rune) bool {
	switch r {
	case 0x09, 0x0A, 0x0B, 0x0C, 0x0D, 0x20, 0x85, 0xA0, 0x1680, 0x2028, 0x2029, 0x202F, 0x205F, 0x3000:
		return true
	}
	return r >= 0x2000 && r < 0x200B
}

func isASCIILetter(r rune) bool { return (r >= 'a' && r <= 'z') || (r >= 'A' && r <= 'Z') }

var (
	choList  = []rune("ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ")
	jungList = []rune("ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ")
	jongList = []rune{0, 'ㄱ', 'ㄲ', 'ㄳ', 'ㄴ', 'ㄵ', 'ㄶ', 'ㄷ', 'ㄹ', 'ㄺ', 'ㄻ', 'ㄼ', 'ㄽ', 'ㄾ', 'ㄿ', 'ㅀ',
		'ㅁ', 'ㅂ', 'ㅄ', 'ㅅ', 'ㅆ', 'ㅇ', 'ㅈ', 'ㅊ', 'ㅋ', 'ㅌ', 'ㅍ', 'ㅎ'}
	dubeol    = map[rune]rune{}
	keyOf     = map[rune]rune{}
	vowelPair = map[[2]rune]rune{{'ㅗ', 'ㅏ'}: 'ㅘ', {'ㅗ', 'ㅐ'}: 'ㅙ', {'ㅗ', 'ㅣ'}: 'ㅚ', {'ㅜ', 'ㅓ'}: 'ㅝ',
		{'ㅜ', 'ㅔ'}: 'ㅞ', {'ㅜ', 'ㅣ'}: 'ㅟ', {'ㅡ', 'ㅣ'}: 'ㅢ'}
	finalPair = map[[2]rune]rune{{'ㄱ', 'ㅅ'}: 'ㄳ', {'ㄴ', 'ㅈ'}: 'ㄵ', {'ㄴ', 'ㅎ'}: 'ㄶ', {'ㄹ', 'ㄱ'}: 'ㄺ', {'ㄹ', 'ㅁ'}: 'ㄻ',
		{'ㄹ', 'ㅂ'}: 'ㄼ', {'ㄹ', 'ㅅ'}: 'ㄽ', {'ㄹ', 'ㅌ'}: 'ㄾ', {'ㄹ', 'ㅍ'}: 'ㄿ', {'ㄹ', 'ㅎ'}: 'ㅀ', {'ㅂ', 'ㅅ'}: 'ㅄ'}
	splitJamo = map[rune][2]rune{}
)

func init() {
	low, lowJ := []rune("qwertyuiopasdfghjklzxcvbnm"), []rune("ㅂㅈㄷㄱㅅㅛㅕㅑㅐㅔㅁㄴㅇㄹㅎㅗㅓㅏㅣㅋㅌㅊㅍㅠㅜㅡ")
	up, upJ := []rune("QWERTOP"), []rune("ㅃㅉㄸㄲㅆㅒㅖ")
	for i, k := range low {
		dubeol[k] = lowJ[i]
		if _, ok := keyOf[lowJ[i]]; !ok {
			keyOf[lowJ[i]] = k
		}
	}
	for i, k := range up {
		dubeol[k] = upJ[i]
		if _, ok := keyOf[upJ[i]]; !ok {
			keyOf[upJ[i]] = k
		}
	}
	for p, one := range vowelPair {
		splitJamo[one] = p
	}
	for p, one := range finalPair {
		splitJamo[one] = p
	}
}

func indexOf(list []rune, r rune) int {
	for i, x := range list {
		if x == r {
			return i
		}
	}
	return -1
}

// composeHangul: 풀어 쓴 한글 자모(첫소리 U+1100 + 가운뎃소리 U+1161 [+ 끝소리 U+11A8])를 한 글자로 (유니코드 §3.12)
func composeHangul(rs []rune) []rune {
	out := make([]rune, 0, len(rs))
	for _, c := range rs {
		if n := len(out); n > 0 {
			p := out[n-1]
			if p >= 0x1100 && p <= 0x1112 && c >= 0x1161 && c <= 0x1175 {
				out[n-1] = 0xAC00 + ((p-0x1100)*21+(c-0x1161))*28
				continue
			}
			if p >= 0xAC00 && p <= 0xD7A3 && (p-0xAC00)%28 == 0 && c >= 0x11A8 && c <= 0x11C2 {
				out[n-1] = p + (c - 0x11A7)
				continue
			}
		}
		out = append(out, c)
	}
	return out
}

// tidyWord: 1~3단계 — 보이지 않는 글자 빼기, 전각 → 반각, 한글 자모 합치기
func tidyWord(word string) []rune {
	rs := make([]rune, 0, len(word))
	for _, r := range word {
		if isInvisible(r) {
			continue
		}
		if r >= 0xFF01 && r <= 0xFF5E {
			r -= 0xFEE0
		}
		rs = append(rs, r)
	}
	return composeHangul(rs)
}

// pyStrip: 파이썬 str.strip() 과 같은 공백 떼기 — 예전 규칙(적은 말 그대로)의 후보가 파이썬과 같도록
func pyStrip(s string) string {
	isPySpace := func(r rune) bool { return isWordSpace(r) || (r >= 0x1C && r <= 0x1F) }
	return strings.TrimFunc(s, isPySpace)
}

// wordKey 는 잠글 때 쓰는 말. 규칙을 거치고 남는 것이 없으면 적은 말을 앞뒤 공백만 떼어 쓴다.
func wordKey(word string) string {
	var b strings.Builder
	for _, r := range tidyWord(word) {
		if isWordSpace(r) {
			continue
		}
		if r >= 'A' && r <= 'Z' {
			r += 'a' - 'A'
		}
		b.WriteRune(r)
	}
	if b.Len() == 0 {
		return pyStrip(word)
	}
	return b.String()
}

// dubeolToHangul: 영문 자판 상태로 친 한글을 되살린다 (rPfksakfdl → 계란말이, 한글 입력기의 두벌식 조합 규칙)
func dubeolToHangul(word string) string {
	var out []rune
	var cho, jung, jong rune
	flush := func() {
		switch {
		case cho != 0 && jung != 0:
			out = append(out, 0xAC00+rune((indexOf(choList, cho)*21+indexOf(jungList, jung))*28+indexOf(jongList, jong)))
		case cho != 0:
			out = append(out, cho)
		case jung != 0:
			out = append(out, jung)
		}
		cho, jung, jong = 0, 0, 0
	}
	for _, ch := range word {
		var j rune
		if isASCIILetter(ch) {
			if j = dubeol[ch]; j == 0 {
				j = dubeol[ch+('a'-'A')]
			}
		}
		switch {
		case j == 0:
			flush()
			out = append(out, ch)
		case indexOf(choList, j) >= 0: // 자음
			if cho != 0 && jung != 0 {
				if jong == 0 && indexOf(jongList, j) > 0 {
					jong = j
				} else if c, ok := finalPair[[2]rune{jong, j}]; jong != 0 && ok {
					jong = c
				} else {
					flush()
					cho = j
				}
			} else {
				flush()
				cho = j
			}
		default: // 모음
			if v, ok := vowelPair[[2]rune{jung, j}]; cho != 0 && jung != 0 && jong != 0 {
				var next rune
				if p, ok := splitJamo[jong]; ok {
					jong, next = p[0], p[1]
				} else {
					jong, next = 0, jong
				}
				flush()
				cho, jung = next, j
			} else if jung != 0 && ok {
				jung = v
			} else if cho != 0 && jung == 0 {
				jung = j
			} else {
				flush()
				jung = j
			}
		}
	}
	flush()
	return string(out)
}

// hangulToKeys: 한글 자판 상태로 친 영문을 되살린다 (메ㅔㅣㄷ → apple)
func hangulToKeys(word string) string {
	var out []rune
	emit := func(p rune) {
		if p == 0 {
			return
		}
		if s, ok := splitJamo[p]; ok {
			out = append(out, keyOf[s[0]], keyOf[s[1]])
		} else {
			out = append(out, keyOf[p])
		}
	}
	for _, c := range tidyWord(word) {
		switch {
		case c >= 0xAC00 && c <= 0xD7A3:
			n := int(c - 0xAC00)
			emit(choList[n/588])
			emit(jungList[(n%588)/28])
			emit(jongList[n%28])
		case keyOf[c] != 0 || splitJamo[c] != [2]rune{}:
			emit(c)
		default:
			out = append(out, c)
		}
	}
	return string(out)
}

func swapASCII(s string) string {
	rs := []rune(s)
	for i, r := range rs {
		if r >= 'A' && r <= 'Z' {
			rs[i] = r + ('a' - 'A')
		} else if r >= 'a' && r <= 'z' {
			rs[i] = r - ('a' - 'A')
		}
	}
	return string(rs)
}

// wordCandidates 는 편지를 열 때 맞춰 볼 말들(앞에서부터, 겹치지 않게). mia_letter.py word_candidates 와 같다.
func wordCandidates(word string) []string {
	raw := pyStrip(word)
	if raw == "" {
		return nil
	}
	var out []string
	add := func(w string) {
		if w == "" {
			return
		}
		for _, x := range out {
			if x == w {
				return
			}
		}
		out = append(out, w)
	}
	add(wordKey(raw))
	add(raw) // 이 규칙 전에 잠근 편지
	if r := []rune(raw); len(r) >= 2 {
		add(pyStrip(string(r[:len(r)-1]))) // v3.19 까지: 마지막 글자가 빠진 채 잠긴 편지
	}
	hasLatin, hasHangul := false, false
	for _, r := range raw {
		hasLatin = hasLatin || isASCIILetter(r)
		hasHangul = hasHangul || (r >= 0xAC00 && r <= 0xD7A3) || (r >= 0x3131 && r <= 0x318E) || (r >= 0x1100 && r <= 0x11FF)
	}
	if hasLatin {
		add(wordKey(dubeolToHangul(raw)))            // 한/영 전환을 잊고 친 한글
		add(wordKey(dubeolToHangul(swapASCII(raw)))) // Caps Lock 까지 켜진 채
	}
	if hasHangul {
		add(wordKey(hangulToKeys(raw))) // 한글 자판 상태로 친 영문
	}
	return out
}
