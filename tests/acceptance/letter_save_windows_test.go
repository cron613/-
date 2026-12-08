//go:build windows

package acceptance

import (
	"bytes"
	"os"
	"path/filepath"
	"strings"
	"syscall"
	"testing"
	"time"
)

func TestLockedLetterSurvivesGameSaveFailure(t *testing.T) {
	root := projectRoot(t)
	original, err := os.ReadFile(filepath.Join(root, "tests", "letter_vectors", "v3_word.mia"))
	if err != nil {
		t.Fatal(err)
	}
	const name = "언니에게.mia"
	var handle syscall.Handle
	dir := launchPrepared(t, "locked_letter_save", func(dir string) {
		saves := filepath.Join(dir, "saves")
		if err := os.Mkdir(saves, 0700); err != nil {
			t.Fatal(err)
		}
		path := filepath.Join(saves, name)
		for _, copy := range []string{path, path + ".bak"} {
			if err := os.WriteFile(copy, original, 0600); err != nil {
				t.Fatal(err)
			}
		}
		path16, err := syscall.UTF16PtrFromString(path)
		if err != nil {
			t.Fatal(err)
		}
		// Ren'Py can read the old letter. Windows denies any replacement
		// because this handle does not share delete access.
		handle, err = syscall.CreateFile(path16, syscall.GENERIC_READ,
			syscall.FILE_SHARE_READ|syscall.FILE_SHARE_WRITE, nil,
			syscall.OPEN_EXISTING, syscall.FILE_ATTRIBUTE_NORMAL, 0)
		if err != nil {
			t.Fatal(err)
		}
		t.Cleanup(func() {
			if handle != 0 {
				_ = syscall.CloseHandle(handle)
			}
		})
	})
	if err := syscall.CloseHandle(handle); err != nil {
		t.Fatal(err)
	}
	handle = 0
	if readResult(t, dir)["continued"] != true {
		t.Fatal("The game did not continue after failing to save the letter")
	}
	letter := filepath.Join(dir, "saves", name)
	for _, copy := range []string{letter, letter + ".bak"} {
		after, err := os.ReadFile(copy)
		if err != nil || !bytes.Equal(original, after) {
			t.Fatalf("Saving changed the existing letter or backup %s: %v", copy, err)
		}
	}
	if _, err := os.Stat(letter + ".tmp"); !os.IsNotExist(err) {
		t.Fatalf("Failed save left a temporary file: %v", err)
	}
	log, err := os.ReadFile(filepath.Join(dir, "saves", "관찰 오류.txt"))
	if err != nil {
		t.Fatal(err)
	}
	report := string(log)
	if !strings.Contains(report, "편지를 남기지 못했어요.") ||
		!strings.Contains(report, name+".tmp") ||
		(!strings.Contains(report, "WinError 5]") && !strings.Contains(report, "WinError 32]")) {
		t.Fatalf("Expected Windows to block replacement of the original letter:\n%s", report)
	}
	decoded := command(t, dir, 30*time.Second, filepath.Join(root, "MIA 메모장.exe"),
		"decode", letter, "--word", "계란말이")
	if !bytes.Contains(decoded, []byte("곧 갈게")) {
		t.Fatal("The existing letter no longer opens with its saved reply")
	}
}
