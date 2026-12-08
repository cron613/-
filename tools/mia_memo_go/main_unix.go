//go:build !windows

package main

import (
	"os"
	"path/filepath"
)

func main() {
	setupMemory()
	if runCLI(os.Args) {
		return
	}
	path := findLetter(os.Args)
	if path == "" {
		os.Stderr.WriteString(letterName + notFoundText + " 게임에서 엔딩을 보면 저장 폴더에 생깁니다.\n")
		os.Exit(1)
	}
	var text string
	var err error
	if !isWordLocked(path) {
		text, err = ReadText(path)
	}
	if err != nil {
		os.Stderr.WriteString(filepath.Base(path) + ": " + err.Error() + "\n")
		os.Exit(1)
	}
	if err := runWeb(path, text); err != nil {
		os.Stderr.WriteString(err.Error() + "\n")
		os.Exit(1)
	}
}
