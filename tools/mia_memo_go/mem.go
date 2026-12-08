package main

// 메모리 관리
//   - 편지 파일과 풀린 글의 크기에 상한을 둔다(이상한 파일 하나로 메모리가 터지지 않게).
//   - GC 를 조금 더 자주 돌리고(50%), 전체 메모리에 부드러운 상한(32MB)을 건다.
//   - 큰 일을 마친 뒤(불러오기, 저장)에는 다 쓴 메모리를 운영체제에 바로 돌려준다.
//   - 암호 흐름·압축은 새 버퍼를 만들지 않고 제자리에서 처리한다(codec.go, tiny.go).

import (
	"errors"
	"runtime/debug"
)

// 오래된 노트북(램 1~2GB, 32비트)에서도 편하게: 편지는 몇 KB 라 상한을 낮게 잡는다.
const (
	maxFileBytes = 4 << 20  // .mia 파일 최대 4MB
	maxTextBytes = 8 << 20  // 풀린 글 최대 8MB
	memoryLimit  = 32 << 20 // 부드러운 상한 32MB
)

func imin(a, b int) int {
	if a < b {
		return a
	}
	return b
}

func imax(a, b int) int {
	if a > b {
		return a
	}
	return b
}

var errTooBig = errors.New("파일이 너무 큽니다.")

func setupMemory() {
	debug.SetGCPercent(50)
	debug.SetMemoryLimit(memoryLimit)
}

func releaseMemory() { debug.FreeOSMemory() }
