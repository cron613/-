//go:build windows

package acceptance

import (
	"bytes"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"syscall"
	"testing"
	"time"
	"unsafe"
)

// Observe the real process's visible top-level window. No codec mocks and no
// source inspection: a successful process start alone does not prove a UI opened.
func TestMemoExecutableOpensLetterWindow(t *testing.T) {
	root := projectRoot(t)
	dir := t.TempDir()
	letter := filepath.Join(dir, "언니에게.mia")
	before, err := os.ReadFile(filepath.Join(root, "tests", "letter_vectors", "v1_plain.mia"))
	if err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(letter, before, 0600); err != nil {
		t.Fatal(err)
	}
	cmd := exec.Command(filepath.Join(root, "MIA 메모장.exe"), letter)
	cmd.Dir = dir
	var diagnostics bytes.Buffer
	cmd.Stdout, cmd.Stderr = &diagnostics, &diagnostics
	if err := cmd.Start(); err != nil {
		t.Fatal(err)
	}
	defer func() {
		_ = cmd.Process.Kill()
		_ = cmd.Wait()
		if t.Failed() {
			t.Logf("Memo diagnostics:\n%s", diagnostics.String())
		}
	}()
	user32 := syscall.NewLazyDLL("user32.dll")
	enum := user32.NewProc("EnumWindows")
	getPID := user32.NewProc("GetWindowThreadProcessId")
	visible := user32.NewProc("IsWindowVisible")
	getTitle := user32.NewProc("GetWindowTextW")
	var title string
	seen := map[string]bool{}
	callback := syscall.NewCallback(func(hwnd, data uintptr) uintptr {
		var pid uint32
		getPID.Call(hwnd, uintptr(unsafe.Pointer(&pid)))
		shown, _, _ := visible.Call(hwnd)
		if int(pid) == cmd.Process.Pid && shown != 0 {
			var text [512]uint16
			getTitle.Call(hwnd, uintptr(unsafe.Pointer(&text[0])), uintptr(len(text)))
			candidate := syscall.UTF16ToString(text[:])
			if !seen[candidate] {
				t.Logf("Visible process window: %q", candidate)
				seen[candidate] = true
			}
			if strings.Contains(candidate, "메모장") && strings.Contains(candidate, "언니에게") {
				title = candidate
			}
		}
		return 1
	})
	deadline := time.Now().Add(15 * time.Second)
	for time.Now().Before(deadline) && title == "" {
		enum.Call(callback, 0)
		time.Sleep(100 * time.Millisecond)
	}
	if title == "" {
		t.Fatal("Memo process did not open a visible letter window within 15 seconds")
	}
	after, err := os.ReadFile(letter)
	if err != nil {
		t.Fatal(err)
	}
	if !bytes.Equal(before, after) {
		t.Fatal("Opening the memo changed the letter")
	}
	t.Logf("Actual memo window opened: %s", title)
}
