//go:build !mia_school

package main

import "os"

const schoolMemo = false

// runCLI 는 시험용 명령을 처리한다. 처리했으면 true.
//
//	decode 파일.mia          글을 출력
//	encode 입력.txt 출력.mia
//	reply  파일.mia 답장      답장 칸에 써서 저장
//	repair 파일.mia [--dry-run]  MIA 수리기사: 진단하고 고친다 (말은 --word 나 MIA_WORD)
func runCLI(args []string) bool {
	// --word "말" (또는 환경 변수 MIA_WORD): 둘만 아는 말로 잠긴 편지용
	word := os.Getenv("MIA_WORD")
	for i := 1; i < len(args); i++ {
		if args[i] == "--word" && i+1 < len(args) {
			word = args[i+1]
			args = append(append([]string(nil), args[:i]...), args[i+2:]...)
			break
		}
	}
	if len(args) >= 3 && args[1] == "repair" {
		dry := false
		rest := args[:0:0]
		for _, a := range args {
			if a == "--dry-run" {
				dry = true
			} else {
				rest = append(rest, a)
			}
		}
		if len(rest) < 3 {
			return false   // "repair --dry-run" 처럼 --dry-run 을 떼고 보니 경로가 없음
		}
		r := Repair(rest[2], word, dry)
		os.Stdout.WriteString("[" + repairTitle + "]\n" + r.Report() + "\n")
		if !r.OK {
			os.Exit(1)
		}
		return true
	}
	if len(args) < 3 {
		return false
	}
	fail := func(err error) {
		os.Stderr.WriteString(err.Error() + "\n")
		os.Exit(1)
	}
	switch args[1] {
	case "decode":
		t, info, err := ReadLetter(args[2], word)
		if err != nil {
			fail(err)
		}
		os.Stdout.WriteString(t)
		if info != nil {
			if info.sealed {
				os.Stderr.WriteString("[미아의 인장: 확인됨 (SLH-DSA-SHA2-128f)]\n")
			} else {
				os.Stderr.WriteString("[미아의 인장: 맞지 않음]\n")
			}
		}
	case "encode", "reply":
		if len(args) < 4 {
			return false
		}
		var text string
		if args[1] == "encode" {
			b, err := os.ReadFile(args[2])
			if err != nil {
				fail(err)
			}
			text = string(b)
		} else {
			t, info, err := ReadLetter(args[2], word)
			if err != nil {
				fail(err)
			}
			body, _ := splitLetter(t)
			if err := WriteLetter(args[2], joinLetter(body, args[3]), info, Stamp17()); err != nil {
				fail(err)
			}
			return true
		}
		if err := WriteText(args[3], text, Stamp17()); err != nil {
			fail(err)
		}
	default:
		return false
	}
	return true
}
