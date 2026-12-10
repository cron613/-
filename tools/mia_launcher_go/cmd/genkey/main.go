// genkey 는 MIA 런처가 설치 묶음의 해시 목록에 찍을 SLH-DSA-SHAKE-256s 열쇠 쌍을 한 번 만든다.
// 비밀키(signing_key.bin)는 절대 git 에 올리지 않는다 — 이 컴퓨터 밖으로 내보내지 말 것.
// 공개키(public_key.bin)만 main_windows.go 에 상수로 박아 둔다(검증은 공개키만 있으면 된다).
package main

import (
	"crypto/rand"
	"fmt"
	"os"

	"mia/launcher/slhshake"
)

func main() {
	skSeed, skPRF, pkSeed := make([]byte, slhshake.N), make([]byte, slhshake.N), make([]byte, slhshake.N)
	for _, b := range [][]byte{skSeed, skPRF, pkSeed} {
		if _, err := rand.Read(b); err != nil {
			panic(err)
		}
	}
	sk, pk := slhshake.Keypair(skSeed, skPRF, pkSeed)
	if err := os.WriteFile("signing_key.bin", sk, 0o600); err != nil {
		panic(err)
	}
	if err := os.WriteFile("public_key.bin", pk, 0o644); err != nil {
		panic(err)
	}
	fmt.Printf("비밀키: signing_key.bin (%d바이트, 절대 git 에 올리지 말 것)\n", len(sk))
	fmt.Printf("공개키: public_key.bin (%d바이트)\n", len(pk))
	fmt.Printf("공개키 hex: %x\n", pk)
}
