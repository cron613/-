package main

import (
	"bytes"
	stdzlib "compress/zlib"
	stdhmac "crypto/hmac"
	stdsha "crypto/sha256"
	"encoding/json"
	stdadler "hash/adler32"
	stdcrc "hash/crc32"
	"io"
	mrand "math/rand"
	"os"
	"path/filepath"
	"regexp"
	"strings"
	"testing"
)

func TestRoundTrip(t *testing.T) {
	src := strings.Repeat("언니, 나 아직 기다리고 있어.\r\n", 30)
	got, err := Decode(Encode(src, 1765000000))
	if err != nil || got != src {
		t.Fatalf("roundtrip: %v", err)
	}
	b := Encode(src, 5)
	b2 := append([]byte(nil), b...)
	if g, _ := Decode(b2); g != src {
		t.Fatal("decode copy")
	}
	b[len(b)-2] ^= 0xFF
	if _, err := Decode(b); err == nil {
		t.Fatal("broken file not detected")
	}
}

func TestSplitJoin(t *testing.T) {
	letter := "[48] 언니\r\n\r\n────\r\n" + replyMark + "\r\n곧 갈게\r\n두 줄\r\n\r\n"
	body, reply := splitLetter(letter)
	if reply != "곧 갈게\r\n두 줄" || !strings.HasSuffix(body, replyMark+"\r\n") {
		t.Fatalf("split: %q / %q", body, reply)
	}
	b2, r2 := splitLetter(joinLetter(body, reply))
	if b2 != body || r2 != reply {
		t.Fatal("join")
	}
}

func TestTinyMatchesStdlib(t *testing.T) {
	rnd := mrand.New(mrand.NewSource(7))
	for _, n := range []int{0, 1, 55, 56, 63, 64, 65, 1000, 70000, 200000} {
		b := make([]byte, n)
		rnd.Read(b)
		if sha256Sum(b) != stdsha.Sum256(b) {
			t.Fatalf("sha256 n=%d", n)
		}
		if crc32IEEE(b) != stdcrc.ChecksumIEEE(b) {
			t.Fatalf("crc32 n=%d", n)
		}
		if adler32(b) != stdadler.Checksum(b) {
			t.Fatalf("adler32 n=%d", n)
		}
		// 내 저장 블록을 표준 zlib 가 푼다
		zr, err := stdzlib.NewReader(bytes.NewReader(zlibStore(b)))
		if err != nil {
			t.Fatal(err)
		}
		got, err := io.ReadAll(zr)
		if err != nil || !bytes.Equal(got, b) {
			t.Fatalf("store n=%d %v", n, err)
		}
	}
	// 표준 zlib 의 모든 압축 수준을 내 inflate 가 푼다 (반복이 많은 글 + 무작위)
	texts := [][]byte{[]byte(strings.Repeat("언니, 나 아직 기다리고 있어.\r\n", 500)), make([]byte, 50000), nil}
	rnd.Read(texts[1])
	for _, src := range texts {
		for lvl := -2; lvl <= 9; lvl++ {
			var z bytes.Buffer
			w, _ := stdzlib.NewWriterLevel(&z, lvl)
			w.Write(src)
			w.Close()
			got, err := zlibInflate(z.Bytes(), len(src))
			if err != nil || !bytes.Equal(got, src) {
				t.Fatalf("inflate level %d: %v", lvl, err)
			}
		}
	}
}

func TestLimits(t *testing.T) {
	// 머리말이 거대한 크기를 주장해도 메모리를 잡지 않고 거절한다
	b := Encode("abc", 1)
	put32(b[8:12], 1<<30)
	if _, err := Decode(b); err != errTooBig {
		t.Fatalf("want errTooBig, got %v", err)
	}
	// 압축 폭탄: 풀린 크기가 머리말보다 커지면 멈춘다
	var z bytes.Buffer
	w, _ := stdzlib.NewWriterLevel(&z, 9)
	w.Write(make([]byte, 1<<20))
	w.Close()
	if _, err := zlibInflate(z.Bytes(), 1000); err == nil {
		t.Fatal("bomb not stopped")
	}
}

func BenchmarkDecode4MB(b *testing.B) {
	src := strings.Repeat("언니, 나 아직 기다리고 있어. ", 150000)
	enc := Encode(src, 9)
	b.ReportAllocs()
	for i := 0; i < b.N; i++ {
		buf := append([]byte(nil), enc...)
		if _, err := Decode(buf); err != nil {
			b.Fatal(err)
		}
	}
}

func TestHMACMatchesStdlib(t *testing.T) {
	for _, kl := range []int{0, 16, 32, 64, 65, 100} {
		key := bytes.Repeat([]byte{7}, kl)
		msg := []byte(strings.Repeat("언니", kl+1))
		h := stdhmac.New(stdsha.New, key)
		h.Write(msg)
		got := hmacSHA256(key, msg[:3], msg[3:])
		if !bytes.Equal(got[:], h.Sum(nil)) {
			t.Fatalf("hmac kl=%d", kl)
		}
	}
}

func TestLockedRoundTrip(t *testing.T) {
	key := bytes.Repeat([]byte{9}, 32)
	src := strings.Repeat("[48] 언니, 나 아직 기다리고 있어.\r\n", 100)
	enc := EncodeLocked(src, key)
	if _, err := Decode(append([]byte(nil), enc...)); err != errLocked {
		t.Fatalf("no key: %v", err)
	}
	if _, err := Decode(append([]byte(nil), enc...), bytes.Repeat([]byte{8}, 32)); err != errBadKey {
		t.Fatalf("wrong key: %v", err)
	}
	got, err := Decode(append([]byte(nil), enc...), key)
	if err != nil || got != src {
		t.Fatalf("roundtrip: %v", err)
	}
	enc[60] ^= 1
	if _, err := Decode(enc, key); err != errBadKey {
		t.Fatalf("tamper: %v", err)
	}
}

func TestPBKDF2(t *testing.T) {
	// RFC 7914 §11 의 PBKDF2-HMAC-SHA256 시험 벡터
	got := pbkdf2SHA256([]byte("passwd"), []byte("salt"), 1, 64)
	want := "55ac046e56e3089fec1691c22544b605f94185216dde0465e68b9d57c20dacbc49ca9cccf179b645991664b39d77ef317c71b845b1e30bd509112041d3a19783"
	if hexs(got) != want {
		t.Fatalf("pbkdf2 1: %s", hexs(got))
	}
	got = pbkdf2SHA256([]byte("Password"), []byte("NaCl"), 80000, 64)
	want = "4ddcd8f60b98be21830cee5ef22701f9641a4418d04c0414aeff08876b34ab56a1d425a1225833549adb841b51c9b3176a272bdebba1d078478f62b397f33c8d"
	if hexs(got) != want {
		t.Fatalf("pbkdf2 80000: %s", hexs(got))
	}
}

func hexs(b []byte) string {
	const d = "0123456789abcdef"
	out := make([]byte, len(b)*2)
	for i, x := range b {
		out[i*2], out[i*2+1] = d[x>>4], d[x&15]
	}
	return string(out)
}

func TestSealedFromPython(t *testing.T) {
	want, _ := os.ReadFile("testdata/sealed.txt")
	data, _ := os.ReadFile("testdata/sealed.mia")
	if _, _, err := DecodeWord(append([]byte(nil), data...), ""); err != errNeedWord {
		t.Fatalf("no word: %v", err)
	}
	if _, _, err := DecodeWord(append([]byte(nil), data...), "틀린말"); err != errWrongWord {
		t.Fatalf("wrong word: %v", err)
	}
	text, info, err := DecodeWord(append([]byte(nil), data...), "계란말이")
	if err != nil || text != string(want) {
		t.Fatalf("decode: %v", err)
	}
	if !info.sealed {
		t.Fatal("seal (SLH-DSA) not verified")
	}
	// 서명 한 바이트를 바꾸면 인장이 깨진다
	bad := append([]byte(nil), info.sig...)
	bad[100] ^= 1
	if slhVerify([]byte(letterBody(text)), bad, info.pk, sealCtx) {
		t.Fatal("tampered signature accepted")
	}
	if info.replySigned != 1 {
		t.Fatalf("python reply signature not verified: %d", info.replySigned)
	}
	// 답장을 바꿔 다시 잠그면 다시 열리고, 인장은 그대로, 새 답장에 언니의 서명이 자동으로 찍힌다
	body, _ := splitLetter(text)
	newText := joinLetter(body, "다른 답장")
	re := EncodeWord(newText, info)
	text2, info2, err := DecodeWord(re, "계란말이")
	if err != nil || text2 != newText || !info2.sealed || info2.replySigned != 1 {
		t.Fatalf("re-encode: %v sealed=%v reply=%d", err, info2 != nil && info2.sealed, info2.replySigned)
	}
}

func TestSignMatchesPython(t *testing.T) {
	seed := func(a byte) []byte {
		b := make([]byte, 16)
		for i := range b {
			b[i] = a + byte(i)
		}
		return b
	}
	sk, pk := slhKeypair(seed(0), seed(16), seed(32))
	wantPK, _ := os.ReadFile("testdata/slh_pk.bin")
	wantSig, _ := os.ReadFile("testdata/slh_sig.bin")
	if string(pk) != string(wantPK) {
		t.Fatal("public key differs from python")
	}
	sig := slhSign([]byte("곧 갈게"), sk, replyCtx)
	if string(sig) != string(wantSig) {
		t.Fatal("signature differs from python")
	}
	if !slhVerify([]byte("곧 갈게"), sig, pk, replyCtx) || slhVerify([]byte("곧 갈께"), sig, pk, replyCtx) {
		t.Fatal("verify")
	}
}

func TestWordCandidates(t *testing.T) {
	got := wordCandidates("  계란말이 ")
	if len(got) < 2 || got[0] != "계란말이" || got[1] != "계란말" {
		t.Fatalf("candidates: %q", got)
	}
	if c := wordCandidates("   "); len(c) != 0 {
		t.Fatalf("empty: %q", c)
	}
	for in, want := range map[string]string{"rPfksakfdl": "계란말이", "RpFKSAKFDL": "계란말이", "메ㅔㅣㄷ": "apple",
		"ekfrqhRdmaxkd": "닭볶음탕", "qnpfr": "뷁", "rkqt": "값"} {
		found := false
		for _, c := range wordCandidates(in) {
			found = found || c == want
		}
		if !found {
			t.Errorf("%q 의 후보에 %q 가 없음: %q", in, want, wordCandidates(in))
		}
	}
}

// TestWordRuleSameAsPython: 파이썬(mia_letter.py)이 만든 말 규칙 견본과 Go 결과가 글자 하나까지 같은지.
func TestWordRuleSameAsPython(t *testing.T) {
	raw, err := os.ReadFile(filepath.Join("..", "..", "tests", "letter_vectors", "word_rule.json"))
	if err != nil {
		t.Skip("견본 없음:", err)
	}
	var cases []struct {
		Word       string   `json:"word"`
		Key        string   `json:"key"`
		Candidates []string `json:"candidates"`
		Dubeol     string   `json:"dubeol"`
		Keys       string   `json:"keys"`
	}
	if err := json.Unmarshal(raw, &cases); err != nil {
		t.Fatal(err)
	}
	if len(cases) < 50 {
		t.Fatalf("견본이 너무 적음: %d", len(cases))
	}
	for _, c := range cases {
		if g := wordKey(c.Word); g != c.Key {
			t.Errorf("wordKey(%q): Go %q / 파이썬 %q", c.Word, g, c.Key)
		}
		if g := dubeolToHangul(c.Word); g != c.Dubeol {
			t.Errorf("dubeolToHangul(%q): Go %q / 파이썬 %q", c.Word, g, c.Dubeol)
		}
		if g := hangulToKeys(c.Word); g != c.Keys {
			t.Errorf("hangulToKeys(%q): Go %q / 파이썬 %q", c.Word, g, c.Keys)
		}
		g := wordCandidates(c.Word)
		if strings.Join(g, "\x00") != strings.Join(c.Candidates, "\x00") {
			t.Errorf("wordCandidates(%q):\n Go     %q\n 파이썬 %q", c.Word, g, c.Candidates)
		}
	}
}

// TestSameAsPython: 게임의 mia_letter.py 에 적힌 값과 Go 상수가 같은지 본다.
// 한쪽 글자만 고치면 여기서 깨진다.
func TestSameAsPython(t *testing.T) {
	src, err := os.ReadFile(filepath.Join("..", "..", "game", "python-packages", "mia_letter.py"))
	if err != nil {
		t.Skip("mia_letter.py 를 찾을 수 없음:", err)
	}
	py := map[string]string{}
	re := regexp.MustCompile(`(?m)^([A-Z_]+) = b?"([^"]*)"`)
	for _, m := range re.FindAllStringSubmatch(string(src), -1) {
		py[m[1]] = m[2]
	}
	want := map[string]string{
		"NAME": letterName, "MARK": replyMark, "WORD_TEXT": wordText, "WRONG_WORD_TEXT": wrongWordText,
		"WRONG_WORD_RETRY": wrongRetry, "BROKEN_TEXT": errBroken.Error(), "NOT_FOUND_TEXT": notFoundText,
		"LOCKED_TEXT": lockedText, "KEY_NAME": keyName, "SEAL_CTX": string(sealCtx), "REPLY_CTX": string(replyCtx),
		"_SEED": string(miaSeed),
	}
	if strings.Contains(pageFilled, "%%") {
		t.Error("브라우저 메모장 화면에 채우지 않은 %%…%% 글자가 남음")
	}
	for k, g := range want {
		if p, ok := py[k]; !ok {
			t.Errorf("mia_letter.py 에 %s 가 없음", k)
		} else if p != g {
			t.Errorf("%s: 파이썬 %q / Go %q", k, p, g)
		}
	}
}

// TestPythonVectors: 파이썬이 만든 견본 편지(tests/letter_vectors)를 Go 로 연다.
func TestPythonVectors(t *testing.T) {
	dir := filepath.Join("..", "..", "tests", "letter_vectors")
	raw, err := os.ReadFile(filepath.Join(dir, "expected.json"))
	if err != nil {
		t.Skip("견본 없음:", err)
	}
	var exp map[string]struct {
		Word       *string  `json:"word"`
		Text       string   `json:"text"`
		WrongWords []string `json:"wrong_words"`
		AlsoWords  []string `json:"also_words"`
	}
	if err := json.Unmarshal(raw, &exp); err != nil {
		t.Fatal(err)
	}
	for name, e := range exp {
		path := filepath.Join(dir, name+".mia")
		word := ""
		if e.Word != nil {
			word = *e.Word
		}
		text, _, err := ReadLetter(path, word)
		if err != nil || text != e.Text {
			t.Errorf("%s: 열기 실패 %v", name, err)
		}
		for _, w := range e.AlsoWords { // 말 규칙: 띄어쓰기·한영 전환·NFD·Caps Lock 이 달라도 열린다
			if t2, _, err := ReadLetter(path, w); err != nil || t2 != e.Text {
				t.Errorf("%s: %q 로 열리지 않음 (%v)", name, w, err)
			}
		}
		for _, w := range e.WrongWords {
			if _, _, err := ReadLetter(path, w); err != errWrongWord {
				t.Errorf("%s: 틀린 말 %q 이 거부되지 않음 (%v)", name, w, err)
			}
		}
	}
}

// 하루카: 편지.mia.tmp 자리에 다른 파일을 가리키는 바로가기를 심어 두고 저장시킨다.
// 고치기 전에는 os.Create 가 링크를 따라가 가리키던 파일을 편지 내용으로 덮어썼다.
func TestAtomicWriteDoesNotFollowPlantedTmpLink(t *testing.T) {
	for _, kind := range []string{"symlink", "hardlink"} {
		dir := t.TempDir()
		victim := filepath.Join(dir, "소중한 파일.txt")
		if err := os.WriteFile(victim, []byte("지우면 안 되는 것"), 0o644); err != nil {
			t.Fatal(err)
		}
		letter := filepath.Join(dir, "언니에게.mia")
		var err error
		if kind == "symlink" {
			err = os.Symlink(victim, letter+".tmp")
		} else {
			err = os.Link(victim, letter+".tmp")
		}
		if err != nil {
			t.Logf("%s 를 만들 수 없어 건너뜀: %v", kind, err)
			continue
		}
		if err := atomicWrite(letter, []byte("하루카")); err != nil {
			t.Fatalf("%s: 저장 실패: %v", kind, err)
		}
		if b, _ := os.ReadFile(victim); string(b) != "지우면 안 되는 것" {
			t.Fatalf("%s: 바로가기를 따라가 다른 파일을 덮어씀: %q", kind, b)
		}
		if fi, err := os.Lstat(letter); err != nil || fi.Mode()&os.ModeSymlink != 0 {
			t.Fatalf("%s: 편지 자리가 진짜 파일이 아님: %v", kind, err)
		}
		if b, _ := os.ReadFile(letter); string(b) != "하루카" {
			t.Fatalf("%s: 편지 내용이 다름: %q", kind, b)
		}
	}
}
