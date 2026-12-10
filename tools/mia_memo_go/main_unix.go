//go:build !windows

package main

import (
	"bufio"
	"os"
	"path/filepath"
	"strings"
)

func main() {
	setupMemory()
	if schoolMemo {
		os.Stderr.WriteString("학교 배포판에서는 게임 내 메모장을 사용하세요.\n")
		os.Exit(2)
	}
	if runCLI(os.Args) {
		return
	}
	// --repair : MIA 수리기사만 (말은 --word 나 MIA_WORD, 없으면 물어본다)
	args, repairOnly := []string{os.Args[0]}, false
	for _, a := range os.Args[1:] {
		if a == "--repair" {
			repairOnly = true
		} else {
			args = append(args, a)
		}
	}
	if repairOnly {
		os.Exit(runRepairCLI(findLetterForRepair(args)))
	}
	path := findLetter(args)
	if path == "" {
		path = findLetterForRepair(args)
	}
	if path == "" {
		os.Stderr.WriteString(letterName + notFoundText + " 게임에서 엔딩을 보면 저장 폴더에 생깁니다.\n")
		os.Exit(1)
	}
	text, path, report, err := prepareWeb(path)
	if err != nil {
		os.Stderr.WriteString(filepath.Base(path) + ": " + err.Error() + "\n")
		os.Exit(1)
	}
	if report != "" {
		os.Stdout.WriteString("[" + repairTitle + "]\n" + report + "\n")
	}
	if err := runWeb(path, text); err != nil {
		os.Stderr.WriteString(err.Error() + "\n")
		os.Exit(1)
	}
}

// runRepairCLI: 터미널의 MIA 수리기사. 말이 필요하면 물어본다. 돌려줌: 종료 코드.
func runRepairCLI(path string) int {
	if path == "" {
		os.Stdout.WriteString("[" + repairTitle + "]\n" + repairLine("hello") + "\n\n" + repairLine("not_found") + "\n")
		return 1
	}
	word := os.Getenv("MIA_WORD")
	in := bufio.NewReader(os.Stdin)
	r := Repair(path, word, false)
	for tries := 0; (r.NeedWord || r.WrongWord) && tries < 5; tries++ {
		if r.WrongWord {
			os.Stdout.WriteString(repairLine("wrong_word") + "\n")
		} else {
			os.Stdout.WriteString(repairLine("need_word") + "\n")
		}
		os.Stdout.WriteString("둘만 아는 말: ")
		line, err := in.ReadString('\n')
		if line == "" && err != nil {
			break
		}
		r = Repair(path, strings.TrimRight(line, "\r\n"), false)
	}
	os.Stdout.WriteString("[" + repairTitle + "]\n" + r.Report() + "\n")
	if r.OK {
		return 0
	}
	return 1
}
