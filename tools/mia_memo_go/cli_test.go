//go:build !mia_school

package main

import "testing"

// runCLI 가 잘못된/모자란 인자로 패닉하지 않고 "처리 못 함"(false)으로 조용히 물러나는지.
// repair --dry-run (경로 없음) 은 --dry-run 을 떼고 나면 rest 가 짧아져 rest[2] 가 범위를 벗어났다.
func TestRunCLIRepairWithoutPathDoesNotPanic(t *testing.T) {
	defer func() {
		if r := recover(); r != nil {
			t.Fatalf("패닉: %v", r)
		}
	}()
	for _, args := range [][]string{
		{"prog", "repair", "--dry-run"},
		{"prog", "repair"},
		{"prog", "repair", "--word", "x", "--dry-run"},
	} {
		if runCLI(args) {
			t.Errorf("%v: 경로 없이 처리했다고 함", args)
		}
	}
}
