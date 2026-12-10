//go:build mia_school

package main

import (
	"context"
	"errors"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"testing"
)

func TestDecideVerify(t *testing.T) {
	cases := []struct {
		name     string
		stdout   string
		runErr   error
		timedOut bool
		wantOK   bool
	}{
		{"ok", `{"ok":true,"reason":""}`, nil, false, true},
		{"explicit rejection", `{"ok":false,"reason":"hash mismatch"}`, nil, false, false},
		{"malformed json", `not json`, nil, false, false},
		{"empty stdout", ``, nil, false, false},
		{"nonzero exit", `{"ok":true}`, errors.New("exit status 1"), false, false},
		{"timed out", `{"ok":true}`, nil, true, false},
		{"timed out with run error too", ``, errors.New("killed"), true, false},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			err := decideVerify([]byte(c.stdout), c.runErr, c.timedOut)
			if (err == nil) != c.wantOK {
				t.Fatalf("decideVerify(%q, %v, %v) = %v, want ok=%v", c.stdout, c.runErr, c.timedOut, err, c.wantOK)
			}
			if err != nil && !errors.Is(err, errVerifyFailed) {
				t.Fatalf("got error %v, want errVerifyFailed", err)
			}
		})
	}
}

func TestRunVerifyMissingBinary(t *testing.T) {
	err := runVerify(filepath.Join(t.TempDir(), "존재하지-않음.exe"), "deploy", "x")
	if !errors.Is(err, errVerifyFailed) {
		t.Fatalf("got %v, want errVerifyFailed", err)
	}
}

func TestRunVerifyRejectsDirectoryAsBinary(t *testing.T) {
	if err := runVerify(t.TempDir(), "deploy", "x"); !errors.Is(err, errVerifyFailed) {
		t.Fatalf("got %v, want errVerifyFailed", err)
	}
}

func TestVerifyLetterFormatPassesWhenFileMissing(t *testing.T) {
	// 편지가 아직 없으면(엔딩 전) 검사할 대상이 없다 — 정상적인 "아직 엔딩 안 봄" 상태를
	// 승인 체계가 막아서는 안 된다.
	if err := verifyLetterFormat(filepath.Join(t.TempDir(), "언니에게.mia")); err != nil {
		t.Fatalf("got %v, want nil (no letter yet is not a rejection)", err)
	}
}

// buildFakeVerifier 는 실제 프로세스 실행 경로(파일 존재 + exec + exit code + stdout)를
// 시험하기 위해, 주어진 그대로 표준출력에 내고 그 종료 코드로 끝나는 작은 실행 파일을
// go build 로 즉석에서 만든다. -short 면 건너뛴다(컴파일에 시간이 든다).
func buildFakeVerifier(t *testing.T, stdout string, exitCode int) string {
	t.Helper()
	if testing.Short() {
		t.Skip("-short: 가짜 검증 도구 빌드 건너뜀")
	}
	dir := t.TempDir()
	src := filepath.Join(dir, "fake.go")
	code := `package main
import ("fmt"; "os")
func main() {
	fmt.Print(` + "`" + stdout + "`" + `)
	os.Exit(` + strconv.Itoa(exitCode) + `)
}
`
	if err := os.WriteFile(src, []byte(code), 0o644); err != nil {
		t.Fatal(err)
	}
	bin := filepath.Join(dir, zigVerifyName())
	cmd := exec.Command("go", "build", "-o", bin, src)
	cmd.Dir = dir
	if out, err := cmd.CombinedOutput(); err != nil {
		t.Fatalf("가짜 검증 도구 빌드 실패: %v\n%s", err, out)
	}
	return bin
}

func TestRunVerifyRealProcessApproves(t *testing.T) {
	bin := buildFakeVerifier(t, `{"ok":true,"reason":""}`, 0)
	if err := runVerify(bin, "deploy", "x"); err != nil {
		t.Fatalf("got %v, want nil", err)
	}
}

func TestRunVerifyRealProcessRejectsOnNonzeroExit(t *testing.T) {
	bin := buildFakeVerifier(t, `{"ok":true,"reason":""}`, 1)
	if err := runVerify(bin, "deploy", "x"); !errors.Is(err, errVerifyFailed) {
		t.Fatalf("got %v, want errVerifyFailed", err)
	}
}

func TestRunVerifyRealProcessTimesOut(t *testing.T) {
	if testing.Short() {
		t.Skip("-short: 시간 초과 시험 건너뜀")
	}
	dir := t.TempDir()
	src := filepath.Join(dir, "slow.go")
	code := `package main
import "time"
func main() { time.Sleep(10 * time.Second) }
`
	if err := os.WriteFile(src, []byte(code), 0o644); err != nil {
		t.Fatal(err)
	}
	bin := filepath.Join(dir, zigVerifyName())
	cmd := exec.Command("go", "build", "-o", bin, src)
	if out, err := cmd.CombinedOutput(); err != nil {
		t.Fatalf("빌드 실패: %v\n%s", err, out)
	}
	if err := runVerify(bin); !errors.Is(err, errVerifyFailed) {
		t.Fatalf("got %v, want errVerifyFailed (시간 초과)", err)
	}
	_ = context.Canceled // (문서화용: verifyTimeout 이 context.DeadlineExceeded 로 이어짐)
}
