package main

// v3: 둘만 아는 말로 잠근 편지 (게임의 mia_letter.py 와 같은 형식)
//
//	머리말 84바이트: "MIA\x1a" | 3 | 1 | 7 | 원문 길이 | 작성 시각 | salt 16 | nonce 16 | 반복 횟수 | 공개키 32
//	master = PBKDF2-HMAC-SHA256(말, "MIA/S-07/"‖salt, 반복 횟수)  — 열쇠는 어디에도 저장하지 않는다
//	1겹: zlib(서명 길이 4 ‖ 서명 ‖ 글) XOR HMAC-SHA256(K_enc, nonce‖블록) 흐름   (원래 쓰던 암호)
//	2겹: AES-256-GCM(K_aes, nonce 앞 12바이트, AAD = 머리말)                    (Go 표준 crypto/aes)
//	꼬리표 32 = HMAC-SHA256(K_mac, 머리말‖2겹 결과)
//	미아의 인장: 본문(답장 표시 줄까지, 줄바꿈 \n)에 대한 SLH-DSA-SHA2-128f 서명, 문맥 "MIA S-07 letter seal"

import (
	"crypto/aes"
	"crypto/cipher"
	"crypto/subtle"
	"errors"
	"os"
	"strconv"
	"strings"
	"sync"
	"time"
)

const (
	head3Size     = 84
	wordText      = "이 편지는 둘만 아는 말로 잠겨 있습니다."
	wrongWordText = "말이 맞지 않습니다."
	wrongRetry    = "말이 맞지 않습니다. 다시 적어 주세요."
	notFoundText  = "를 찾을 수 없습니다."
)

// 위 글자들과 letterName·replyMark·sealCtx·replyCtx 는 게임의 mia_letter.py 와 같아야 한다.
// codec_test.go 의 TestSameAsPython 이 mia_letter.py 를 읽어 맞춰 본다.

var (
	errNeedWord  = errors.New(wordText)
	errWrongWord = errors.New(wrongWordText)
	sealCtx      = []byte("MIA S-07 letter seal")
	replyCtx     = []byte("MIA S-07 reply seal") // 언니의 서명
)

// sealInfo: v3 편지를 다시 저장할 때 필요한 것(말에서 나온 master, salt, 반복 횟수, 공개키, 서명).
type sealInfo struct {
	master []byte
	salt   []byte
	iters  uint32
	pk     []byte
	sig    []byte
	sealed bool // 미아의 인장이 확인됨
	// 답장의 언니의 서명: 0 = 답장 없음, 1 = 확인됨, -1 = 없음/맞지 않음(다른 프로그램으로 씀)
	replySigned int
}

func isWordLocked(path string) bool {
	f, err := os.Open(path)
	if err != nil {
		return false
	}
	defer f.Close()
	var h [5]byte
	n, _ := f.Read(h[:])
	return n == 5 && string(h[:4]) == string(miaMagic) && h[4] == 3
}

// wordMaster 는 말에서 master 를 만든다(PBKDF2 20만 번). 같은 말·소금이면 다시 계산하지 않는다 —
// 수리기사가 한 편지를 여러 모양으로 맞춰 볼 때 말마다 한 번만 계산하도록.
func wordMaster(word string, salt []byte, iters int) []byte {
	key := strings.TrimSpace(word) + "\x00" + string(salt) + "\x00" + strconv.Itoa(iters)
	masterMu.Lock()
	m, ok := masterCache[key]
	masterMu.Unlock()
	if ok {
		return append([]byte(nil), m...)
	}
	m = pbkdf2SHA256([]byte(strings.TrimSpace(word)), append([]byte("MIA/S-07/"), salt...), iters, 32)
	masterMu.Lock()
	if len(masterCache) > 64 {
		masterCache = map[string][]byte{}
	}
	masterCache[key] = m
	masterMu.Unlock()
	return append([]byte(nil), m...)
}

var (
	masterMu    sync.Mutex
	masterCache = map[string][]byte{}
)

func aesKey(master, salt []byte) []byte {
	prk := hmacSHA256(salt, master)
	k := hmacSHA256(prk[:], []byte("MIA aes\x01"))
	return k[:]
}

func sealKeys(master []byte) (skSeed, pkSeed []byte) {
	a := hmacSHA256(master, []byte("MIA seal sk.seed"))
	c := hmacSHA256(master, []byte("MIA seal pk.seed"))
	return a[:16], c[:16]
}

func replyKeys(master []byte) (sk, pk []byte) {
	a := hmacSHA256(master, []byte("MIA reply sk.seed"))
	b := hmacSHA256(master, []byte("MIA reply sk.prf"))
	c := hmacSHA256(master, []byte("MIA reply pk.seed"))
	return slhKeypair(a[:16], b[:16], c[:16])
}

// letterReply: 서명하는 답장 = 답장 표시 줄 아래, 앞뒤 빈 줄을 뺀 것(줄바꿈 \n)
func letterReply(text string) string {
	text = strings.ReplaceAll(strings.ReplaceAll(text, "\r\n", "\n"), "\r", "\n")
	if i := strings.Index(text, replyMark); i >= 0 {
		return strings.Trim(text[i+len(replyMark):], "\n")
	}
	return ""
}

func letterBody(text string) string {
	text = strings.ReplaceAll(strings.ReplaceAll(text, "\r\n", "\n"), "\r", "\n")
	if i := strings.Index(text, replyMark); i >= 0 {
		return text[:i+len(replyMark)]
	}
	return text
}

func gcm(key []byte) cipher.AEAD {
	b, _ := aes.NewCipher(key)
	g, _ := cipher.NewGCM(b)
	return g
}

// wordCandidates 는 word.go 에 (말 규칙)

// DecodeWord 는 v3 편지를 말로 연다. data 는 그 자리에서 바뀔 수 있다.
func DecodeWord(data []byte, word string) (string, *sealInfo, error) {
	if len(data) < head3Size+32+16 || data[4] != 3 {
		return "", nil, errBroken
	}
	if strings.TrimSpace(word) == "" {
		return "", nil, errNeedWord
	}
	size := le32(data[8:12])
	salt := append([]byte(nil), data[16:32]...)
	nonce := append([]byte(nil), data[32:48]...)
	iters := le32(data[48:52])
	pk := append([]byte(nil), data[52:84]...)
	if size > maxTextBytes || iters < 1000 || iters > 5000000 {
		return "", nil, errBroken
	}
	head, ct, tag := data[:head3Size], data[head3Size:len(data)-32], data[len(data)-32:]
	var master []byte
	var kEnc, kMac [32]byte
	found := false
	for _, cand := range wordCandidates(word) {
		master = wordMaster(cand, salt, int(iters))
		kEnc, kMac = subkeys(master, salt)
		want := hmacSHA256(kMac[:], head, ct)
		if subtle.ConstantTimeCompare(want[:], tag) == 1 {
			found = true
			break
		}
	}
	if !found {
		return "", nil, errWrongWord
	}
	inner, err := gcm(aesKey(master, salt)).Open(nil, nonce[:12], ct, head)
	if err != nil {
		return "", nil, errBroken
	}
	streamXOR(kEnc, nonce, inner)
	payload, err := zlibInflate(inner, int(size)+2*slhSigLen+16)
	if err != nil || len(payload) < 4 {
		return "", nil, errBroken
	}
	n := int(le32(payload))
	if n != slhSigLen || len(payload) < 4+n {
		return "", nil, errBroken
	}
	info := &sealInfo{master: master, salt: salt, iters: iters, pk: pk, sig: payload[4 : 4+n]}
	pos := 4 + n
	var rsig []byte
	if data[5]&2 != 0 { // 답장 서명 칸이 있음
		if len(payload) < pos+4 {
			return "", nil, errBroken
		}
		rn := int(le32(payload[pos:]))
		if (rn != 0 && rn != slhSigLen) || len(payload) < pos+4+rn {
			return "", nil, errBroken
		}
		rsig = payload[pos+4 : pos+4+rn]
		pos += 4 + rn
	}
	if len(payload) != pos+int(size) {
		return "", nil, errBroken
	}
	text := string(payload[pos:])
	skSeed, pkSeed := sealKeys(master)
	info.sealed = string(slhPublicKey(skSeed, pkSeed)) == string(pk) &&
		slhVerify([]byte(letterBody(text)), info.sig, pk, sealCtx)
	if reply := letterReply(text); reply != "" {
		info.replySigned = -1
		if len(rsig) > 0 {
			_, rpk := replyKeys(master)
			if slhVerify([]byte(reply), rsig, rpk, replyCtx) {
				info.replySigned = 1
			}
		}
	}
	return text, info, nil
}

// EncodeWord 는 같은 말·서명으로 다시 잠근다(본문은 그대로, 답장만 바뀐 경우).
// 본문이 바뀌면 인장이 맞지 않게 된다 — 메모장은 본문을 고칠 수 없다.
func EncodeWord(text string, info *sealInfo) []byte {
	raw := []byte(text)
	nonce := randBytes(16)
	head := make([]byte, head3Size)
	copy(head[0:4], miaMagic)
	head[4], head[5] = 3, 3
	put16(head[6:8], miaSubject)
	put32(head[8:12], uint32(len(raw)))
	put32(head[12:16], uint32(time.Now().Unix()))
	copy(head[16:32], info.salt)
	copy(head[32:48], nonce)
	put32(head[48:52], info.iters)
	copy(head[52:84], info.pk)
	// 언니의 서명: 답장이 있으면 자동으로 서명한다
	var rsig []byte
	info.replySigned = 0
	if reply := letterReply(text); reply != "" {
		rsk, _ := replyKeys(info.master)
		rsig = slhSign([]byte(reply), rsk, replyCtx)
		info.replySigned = 1
	}
	payload := make([]byte, 8, 8+len(info.sig)+len(rsig)+len(raw))
	put32(payload, uint32(len(info.sig)))
	payload = append(payload[:4], info.sig...)
	var rl [4]byte
	put32(rl[:], uint32(len(rsig)))
	payload = append(append(append(payload, rl[:]...), rsig...), raw...)
	kEnc, kMac := subkeys(info.master, info.salt)
	inner := zlibStoreInto(nil, payload)
	streamXOR(kEnc, nonce, inner)
	ct := gcm(aesKey(info.master, info.salt)).Seal(nil, nonce[:12], inner, head)
	tag := hmacSHA256(kMac[:], head, ct)
	out := append(head, ct...)
	return append(out, tag[:]...)
}

// ReadLetter 는 말이 필요한 편지면 word 로, 아니면 예전 방식으로 연다.
func ReadLetter(path, word string) (string, *sealInfo, error) {
	if !isWordLocked(path) {
		t, err := ReadText(path)
		return t, nil, err
	}
	if st, err := os.Stat(path); err != nil {
		return "", nil, err
	} else if st.Size() > maxFileBytes {
		return "", nil, errTooBig
	}
	data, err := os.ReadFile(path)
	if err != nil {
		return "", nil, err
	}
	return DecodeWord(data, word)
}

// WriteLetter 는 info 가 있으면 v3 로, 없으면 예전 방식으로 쓴다.
func WriteLetter(path, text string, info *sealInfo, mtime time.Time) error {
	if info == nil {
		return WriteText(path, text, mtime)
	}
	if err := atomicWrite(path, EncodeWord(text, info)); err != nil {
		return err
	}
	os.Chtimes(path, mtime, mtime)
	return nil
}
