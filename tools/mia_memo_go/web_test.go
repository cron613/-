package main

import (
	"bufio"
	"net"
	"testing"
	"time"
)

// 브라우저 메모장의 HTTP 서버는 Content-Length(몸통)는 1MB 로 막아 두지만, 그 전 단계인
// 요청 줄·머리글은 줄바꿈(\n)을 찾을 때까지 읽는다. bufio.Reader.ReadString 은 전체 길이에
// 한도가 없어서, 토큰 확인(핸들러 중간)보다 훨씬 앞서 줄바꿈 없는 데이터를 한없이 먹여
// 메모리를 불릴 수 있었다(하루카가 64MB 를 캡 없이 그대로 먹인 것으로 확인) — readLine() 으로 고침.
func TestHandleRejectsOverlongLineBeforeAuth(t *testing.T) {
	ln, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	defer ln.Close()
	s := &server{host: ln.Addr().String(), token: "x"}

	go func() {
		c, err := ln.Accept()
		if err == nil {
			s.handle(c)
		}
	}()

	conn, err := net.Dial("tcp", ln.Addr().String())
	if err != nil {
		t.Fatal(err)
	}
	defer conn.Close()
	conn.SetDeadline(time.Now().Add(8 * time.Second))

	// 토큰도 모르고, 몸통(Content-Length)도 아닌 "요청 줄" 하나로 줄바꿈 없이 대량의 데이터를 보낸다.
	chunk := make([]byte, 1<<20) // 1MB 씩
	for i := range chunk {
		chunk[i] = 'A'
	}
	sent := 0
	for sent < 32<<20 { // 32MB — 머리글 한도(8KB)의 4000배
		n, werr := conn.Write(chunk)
		sent += n
		if werr != nil {
			break // 서버가 연결을 끊었다 — 기대하는 동작
		}
	}
	if sent >= 32<<20 {
		t.Fatalf("한도 없이 %d바이트를 그대로 받았다 — 토큰 확인 전 메모리 소모 DoS", sent)
	}

	// 연결이 (곧) 끊겼는지: 그 뒤로 더 쓰면 결국 에러가 나야 한다.
	conn.SetWriteDeadline(time.Now().Add(2 * time.Second))
	for i := 0; i < 5; i++ {
		if _, werr := conn.Write(chunk); werr != nil {
			return
		}
	}
	t.Fatal("서버가 긴 줄을 거부하지 않고 계속 받았다")
}

// runWeb() 의 연결 처리 goroutine 은 main() 의 defer guard() 가 지키지 못하는 범위다 — 거기서
// 못 잡은 패닉은 Go 런타임이 프로그램 전체를 끝내 버린다(한 연결의 이상한 입력 때문에 답장을 쓰고
// 있던 세션 전체가 날아감). safeHandle() 이 그 자리에서 패닉을 거두는지 직접 확인한다.
func TestSafeHandleRecoversPanicWithoutKillingGoroutine(t *testing.T) {
	done := make(chan struct{})
	go func() {
		defer close(done)
		safeHandle(func() { panic("하루카가 흉내 낸 패닉") })
	}()
	select {
	case <-done:
	case <-time.After(2 * time.Second):
		t.Fatal("safeHandle 이 패닉을 거두지 못해 고루틴이 끝나지 않았다")
	}
}

func TestReadLineRejectsOverLimit(t *testing.T) {
	a, b := net.Pipe()
	defer a.Close()
	go func() {
		b.Write(make([]byte, maxLineBytes+1)) // 줄바꿈 없음 — 한도를 넘는다
		b.Close()
	}()
	br := bufio.NewReaderSize(a, 4096)
	if _, err := readLine(br, maxLineBytes); err != errLineTooLong {
		t.Fatalf("한도를 넘겨도 errLineTooLong 이 아님: %v", err)
	}
}
