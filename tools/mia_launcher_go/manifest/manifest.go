// Package manifest 은 설치 묶음의 "해시 목록" 모양을 정한다 — 빌드 쪽(cmd/pack) 과
// 런처 쪽(main_windows.go) 이 똑같은 모양·문맥 문자열을 쓰게 한 곳에만 둔다.
package manifest

import "encoding/json"

// Context 는 SLH-DSA 서명의 문맥(ctx) 문자열이다 — 이 서명을 다른 용도로 돌려쓰지 못하게.
var Context = []byte("MIA launcher manifest v1")

// Entry 하나가 설치 묶음의 "청크" 하나(파일 하나)다.
type Entry struct {
	Path string `json:"path"`
	Size int64  `json:"size"`
	SHA3 string `json:"sha3_512"`
}

type Manifest struct {
	Files []Entry `json:"files"`
}

// Marshal 은 서명·검증 양쪽에서 똑같은 바이트가 나오게(그래야 서명이 맞는다) 결정적으로 직렬화한다.
func Marshal(m Manifest) ([]byte, error) { return json.Marshal(m) }

func Parse(b []byte) (Manifest, error) {
	var m Manifest
	err := json.Unmarshal(b, &m)
	return m, err
}
