package main

import (
	"os"
	"path/filepath"
	"strings"
)

const (
	letterName = "언니에게.mia"
	replyMark  = "답장은 이 줄 아래에 쓰면 전해집니다."
)

// splitLetter 는 편지를 고칠 수 없는 본문(답장 표시 줄까지)과 답장으로 나눈다. 줄바꿈은 \r\n.
func splitLetter(text string) (body, reply string) {
	text = strings.ReplaceAll(text, "\r\n", "\n")
	text = strings.ReplaceAll(text, "\r", "\n")
	if i := strings.Index(text, replyMark); i >= 0 {
		body = text[:i+len(replyMark)]
		reply = strings.Trim(text[i+len(replyMark):], "\n")
	} else {
		body = strings.TrimRight(text, "\n") + "\n\n────────────────────────\n" + replyMark
	}
	body = strings.ReplaceAll(body+"\n", "\n", "\r\n")
	reply = strings.ReplaceAll(reply, "\n", "\r\n")
	return
}

// joinLetter 는 저장할 글을 만든다. body 는 \r\n 으로 끝난다.
func joinLetter(body, reply string) string {
	reply = strings.ReplaceAll(strings.ReplaceAll(reply, "\r\n", "\n"), "\n", "\r\n")
	if reply == "" {
		return body + "\r\n\r\n"
	}
	return body + reply + "\r\n"
}

// findLetter: 명령줄 인자 → 게임 저장 폴더(%APPDATA%\RenPy\MIA-gamong) → 게임 폴더\game\saves
func findLetter(args []string) string {
	if len(args) > 1 && args[1] != "" {
		return args[1]
	}
	var places []string
	if ad := os.Getenv("APPDATA"); ad != "" {
		places = append(places, filepath.Join(ad, "RenPy", "MIA-gamong"))
	}
	if exe, err := os.Executable(); err == nil {
		places = append(places, filepath.Join(filepath.Dir(exe), "game", "saves"))
	}
	if home, err := os.UserHomeDir(); err == nil {
		places = append(places, filepath.Join(home, ".renpy", "MIA-gamong"))
	}
	for _, p := range places {
		f := filepath.Join(p, letterName)
		if _, err := os.Stat(f); err == nil {
			return f
		}
	}
	return ""
}
