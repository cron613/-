package main

// 잠긴 편지(v2). 게임의 game/python-packages/mia_letter.py 와 같은 형식.
//
//	머리말 48바이트: "MIA\x1a" | 2 | 1 | 7 | 원문 길이 | 작성 시각 | salt 16 | nonce 16
//	암호문: zlib 본문 XOR HMAC-SHA256(K_enc, nonce‖블록 번호(빅 엔디언)) 흐름
//	꼬리표 32바이트: HMAC-SHA256(K_mac, 머리말‖암호문)
//	K_enc, K_mac = HKDF-SHA256(열쇠, salt) 의 "MIA enc", "MIA mac"
//
// 256비트 대칭 열쇠 + SHA-256 만 쓰므로 양자 컴퓨터(Grover)로도 약 128비트 보안이 남는다.
// 열쇠는 엔딩을 본 뒤 게임이 저장 폴더에 만드는 「관찰자의 열쇠.key」에서 읽는다.

import (
	"crypto/subtle"
	"errors"
	"os"
	"path/filepath"
	"time"
)

const (
	keyName     = "관찰자의 열쇠.key"
	head2Size   = 48
	lockedText  = "이 편지는 아직 잠겨 있습니다. 엔딩을 본 관찰자만 열 수 있습니다."
	badKeyText  = "파일이 손상되었거나 열쇠가 맞지 않습니다."
	keyFileSize = 45
)

var (
	errLocked = errors.New(lockedText)
	errBadKey = errors.New(badKeyText)
	keyMagic  = []byte("MIAK\x01")
	keyMask   = sha256Sum([]byte("S-07 / 열쇠 / 嘉夢"))
)

// loadKey 는 편지와 같은 폴더의 열쇠를 읽는다. 없거나 망가졌으면 nil.
func loadKey(dir string) []byte {
	data, err := os.ReadFile(filepath.Join(dir, keyName))
	if err != nil || len(data) != keyFileSize || string(data[:5]) != string(keyMagic) {
		return nil
	}
	key := make([]byte, 32)
	for i := range key {
		key[i] = data[5+i] ^ keyMask[i]
	}
	check := sha256Sum(append(append([]byte(nil), keyMagic...), key...))
	if subtle.ConstantTimeCompare(check[:8], data[37:]) != 1 {
		return nil
	}
	return key
}

func subkeys(key, salt []byte) (kEnc, kMac [32]byte) {
	prk := hmacSHA256(salt, key)
	return hmacSHA256(prk[:], []byte("MIA enc\x01")), hmacSHA256(prk[:], []byte("MIA mac\x01"))
}

func streamXOR(kEnc [32]byte, nonce, data []byte) {
	var ctr [4]byte
	for block, i := uint32(0), 0; i < len(data); block, i = block+1, i+32 {
		putBE32(ctr[:], block)
		ks := hmacSHA256(kEnc[:], nonce, ctr[:])
		end := imin(i+32, len(data))
		for j := i; j < end; j++ {
			data[j] ^= ks[j-i]
		}
	}
}

// EncodeLocked 는 열쇠로 잠근 v2 편지를 만든다.
func EncodeLocked(text string, key []byte) []byte {
	raw := []byte(text)
	salt, nonce := randBytes(16), randBytes(16)
	head := make([]byte, head2Size, head2Size+len(raw)+64)
	copy(head[0:4], miaMagic)
	head[4], head[5] = 2, 1
	put16(head[6:8], miaSubject)
	put32(head[8:12], uint32(len(raw)))
	put32(head[12:16], uint32(time.Now().Unix()))
	copy(head[16:32], salt)
	copy(head[32:48], nonce)
	kEnc, kMac := subkeys(key, salt)
	out := zlibStoreInto(head, raw)
	streamXOR(kEnc, nonce, out[head2Size:])
	tag := hmacSHA256(kMac[:], out)
	return append(out, tag[:]...)
}

// decodeLocked 는 v2 편지를 연다. data 는 그 자리에서 바뀐다.
func decodeLocked(data, key []byte) (string, error) {
	if len(data) < head2Size+32 {
		return "", errBroken
	}
	if key == nil {
		return "", errLocked
	}
	size := le32(data[8:12])
	if size > maxTextBytes {
		return "", errTooBig
	}
	salt, nonce := data[16:32], data[32:48]
	body, tag := data[:len(data)-32], data[len(data)-32:]
	kEnc, kMac := subkeys(key, salt)
	want := hmacSHA256(kMac[:], body)
	if subtle.ConstantTimeCompare(want[:], tag) != 1 {
		return "", errBadKey
	}
	ct := body[head2Size:]
	streamXOR(kEnc, nonce, ct)
	raw, err := zlibInflate(ct, int(size))
	if err != nil || uint32(len(raw)) != size {
		return "", errBroken
	}
	return string(raw), nil
}

// randBytes: 운영체제 난수(randOS). 실패하면 시각·프로세스로 만든 값(같은 값이 다시 나오지만 않으면 충분).
var randCounter uint32

func randBytes(n int) []byte {
	b := make([]byte, n)
	if randOS(b) {
		return b
	}
	randCounter++
	var seed [16]byte
	put32(seed[0:], uint32(time.Now().UnixNano()))
	put32(seed[4:], uint32(time.Now().UnixNano()>>32))
	put32(seed[8:], uint32(os.Getpid()))
	put32(seed[12:], randCounter)
	h := sha256Sum(seed[:])
	copy(b, h[:])
	return b
}
