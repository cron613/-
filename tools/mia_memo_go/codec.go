// .mia 편지 형식. game/python-packages/mia_letter/codec.py 와 똑같이 읽고 쓴다.
// Go 표준 패키지만 쓴다.
//
//	0  4  매직 "MIA\x1a"
//	4  1  버전 1
//	5  1  예약 0
//	6  2  관찰 번호 7 (S-07)
//	8  4  원문 길이 (UTF-8 바이트)
//	12 4  원문 CRC32
//	16 4  작성 시각 (유닉스 시간)
//	20 …  zlib 본문을 SHA-256 키 흐름과 XOR (읽기: 압축본 전부, 쓰기: 저장 블록)
//
// zlib·SHA-256·CRC-32 는 tiny.go 의 작은 구현을 쓴다(실행 파일을 가볍게).
package main

import (
	"bytes"
	"errors"
	"os"
	"path/filepath"
	"time"
	"unicode/utf8"
	"unsafe"
)

var (
	miaMagic   = []byte("MIA\x1a")
	miaSeed    = []byte("S-07 / 17일 / 언니에게")
	errNotMia  = errors.New("MIA 파일이 아닙니다.")
	errBroken  = errors.New("파일이 손상되었습니다.")
	errVersion = errors.New("지원하지 않는 버전입니다.")
)

const (
	miaVersion = 1
	miaSubject = 7
	headerSize = 20
)

// xorInPlace: SHA-256(씨앗 | 시각 | 블록 번호) 키 흐름을 32바이트씩 만들어 그 자리에서 섞는다.
// 키 전체를 메모리에 만들지 않는다.
func xorInPlace(data []byte, stamp uint32) {
	var buf [64]byte
	n := copy(buf[:], miaSeed)
	put32(buf[n:], stamp)
	msg := buf[:n+8]
	for block, i := uint32(0), 0; i < len(data); block, i = block+1, i+32 {
		put32(msg[n+4:], block)
		key := sha256Sum(msg)
		end := imin(i+32, len(data))
		for j := i; j < end; j++ {
			data[j] ^= key[j-i]
		}
	}
}

// Encode 는 글을 .mia 바이트로 바꾼다.
func Encode(text string, stamp uint32) []byte {
	raw := []byte(text)
	head := make([]byte, headerSize)
	copy(head[0:4], miaMagic)
	head[4] = miaVersion
	head[5] = 0
	put16(head[6:8], miaSubject)
	put32(head[8:12], uint32(len(raw)))
	put32(head[12:16], crc32IEEE(raw))
	put32(head[16:20], stamp)
	out := zlibStoreInto(head, raw)
	xorInPlace(out[headerSize:], stamp)
	return out
}

// Decode 는 .mia 바이트를 글로 되돌린다. data 는 그 자리에서 바뀐다(다시 쓰지 말 것).
// 잠긴 편지(v2)는 key 가 있어야 열린다.
func Decode(data []byte, key ...[]byte) (string, error) {
	if len(data) < headerSize || !bytes.Equal(data[:4], miaMagic) {
		return "", errNotMia
	}
	if data[4] == 2 {
		var k []byte
		if len(key) > 0 {
			k = key[0]
		}
		return decodeLocked(data, k)
	}
	if data[4] != miaVersion {
		return "", errVersion
	}
	size := le32(data[8:12])
	crc := le32(data[12:16])
	stamp := le32(data[16:20])
	if size > maxTextBytes {
		return "", errTooBig
	}
	body := data[headerSize:] // 호출한 쪽의 버퍼를 그 자리에서 푼다(복사 없음)
	xorInPlace(body, stamp)
	raw, err := zlibInflate(body, int(size))
	if err != nil || uint32(len(raw)) != size || crc32IEEE(raw) != crc {
		return "", errBroken
	}
	if len(raw) == 0 {
		return "", nil
	}
	return unsafe.String(&raw[0], len(raw)), nil // raw 는 여기서만 쓰므로 복사하지 않는다
}

// ReadText 는 파일을 읽는다. 옛날 일반 텍스트 편지도 읽는다.
func ReadText(path string) (string, error) {
	if st, err := os.Stat(path); err != nil {
		return "", err
	} else if st.Size() > maxFileBytes {
		return "", errTooBig
	}
	data, err := os.ReadFile(path)
	if err != nil {
		return "", err
	}
	if bytes.HasPrefix(data, miaMagic) {
		return Decode(data, loadKey(filepath.Dir(path)))
	}
	if looksLikeBrokenMia(data) {
		return "", errBroken // 이진 파일을 글로 착각해 보여 주지 않는다(그대로 저장하면 원래 편지를 덮는다) → 수리기사
	}
	return string(bytes.TrimPrefix(data, []byte("\xef\xbb\xbf"))), nil
}

// looksLikeBrokenMia: 머리말이 없는데(앞에 무엇이 붙었거나 긁힘) 글도 아닌 것 — 옛날 일반 텍스트 편지가 아니다.
// mia_letter.py looks_like_broken_mia 와 같은 규칙.
func looksLikeBrokenMia(data []byte) bool {
	if i := bytes.Index(data, miaMagic); i >= 0 && i <= 16 {
		return true
	}
	return !utf8.Valid(data) || bytes.IndexByte(data, 0) >= 0
}

// atomicWrite: 임시 파일에 다 쓰고 디스크에 내려쓴(Sync) 뒤에만 바꿔치기. 실패하면 임시 파일을 지운다.
func atomicWrite(path string, data []byte) error {
	tmp := path + ".tmp"
	// .tmp 자리에 미리 심어 둔 바로가기(심볼릭·하드 링크)를 따라가 다른 파일을 덮어쓰지 않게:
	// 있던 것은 이름만 지우고, 새 파일로만 연다(O_EXCL). 파이썬 mia_letter._atomic_write 와 같은 규칙. (하루카: 바로가기 덮어쓰기)
	if err := os.Remove(tmp); err != nil && !os.IsNotExist(err) {
		return err
	}
	f, err := os.OpenFile(tmp, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o666)
	if err != nil {
		return err
	}
	if _, err = f.Write(data); err == nil {
		err = f.Sync()
	}
	if cerr := f.Close(); err == nil {
		err = cerr
	}
	if err == nil {
		err = os.Rename(tmp, path)
	}
	if err != nil {
		os.Remove(tmp)
	}
	return err
}

// WriteText 는 임시 파일에 쓴 뒤 바꿔 끼운다. 수정 날짜는 mtime 으로 맞춘다.
// 같은 폴더에 열쇠가 있으면 잠근 v2 로 쓴다.
func WriteText(path, text string, mtime time.Time) error {
	var data []byte
	if key := loadKey(filepath.Dir(path)); key != nil {
		data = EncodeLocked(text, key)
	} else {
		data = Encode(text, uint32(time.Now().Unix()))
	}
	if err := atomicWrite(path, data); err != nil {
		return err
	}
	os.Chtimes(path, mtime, mtime)
	return nil
}

// Stamp17 은 이번 달 17일 17:07.
func Stamp17() time.Time {
	n := time.Now()
	return time.Date(n.Year(), n.Month(), 17, 17, 7, 0, 0, time.Local)
}
