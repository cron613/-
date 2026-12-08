//go:build windows

package main

// 메모장 창을 화면 맨 앞으로 데려온다.
//
// 게임이 꺼지는 순간 메모장이 뜨기 때문에, Windows 는 보통 새 창을 앞으로 내주지 않는다
// (포커스 도둑질 방지: 작업 표시줄에서 깜빡이기만 하고 게임 뒤나 다른 창 뒤에 숨는다).
// 그래서
//  1. (가짜 키 입력은 쓰지 않는다 — 다른 프로그램의 메뉴가 열릴 수 있어서)
//  2. 지금 앞에 있는 창의 입력 스레드에 잠깐 붙어서 SetForegroundWindow 를 부르고,
//  3. 잠깐 "항상 위"로 올렸다가 내린다(다른 창 위로 확실히 올라오게).
//  4. 게임 창이 사라지면서 포커스를 가져가는 경우가 있어 처음 몇 초 동안 몇 번 더 확인한다.
// 그래도 안 되면 작업 표시줄에서 깜빡이게 한다.

import "unsafe"

var (
	pGetForegroundWindow      = user32.NewProc("GetForegroundWindow")
	pSetForegroundWindow      = user32.NewProc("SetForegroundWindow")
	pBringWindowToTop         = user32.NewProc("BringWindowToTop")
	pSetWindowPos             = user32.NewProc("SetWindowPos")
	pGetWindowThreadProcessId = user32.NewProc("GetWindowThreadProcessId")
	pAttachThreadInput        = user32.NewProc("AttachThreadInput")
	pIsIconic                 = user32.NewProc("IsIconic")
	pFlashWindowEx            = user32.NewProc("FlashWindowEx")
	pSetTimer                 = user32.NewProc("SetTimer")
	pKillTimer                = user32.NewProc("KillTimer")
	pAllowSetForegroundWindow = user32.NewProc("AllowSetForegroundWindow")
	pGetCurrentThreadId       = kernel32.NewProc("GetCurrentThreadId")
)

const (
	wmTimer       = 0x0113
	frontTimerID  = 0x4D1A
	swShowNormal  = 1
	swRestore     = 9
	swpNoSize     = 0x0001
	swpNoMove     = 0x0002
	swpShowWindow = 0x0040
)

var (
	hwndTopMost   = ^uintptr(0)     // HWND_TOPMOST  = -1
	hwndNoTopMost = ^uintptr(0) - 1 // HWND_NOTOPMOST = -2
)

type flashInfo struct {
	cbSize    uint32
	hwnd      uintptr
	dwFlags   uint32
	uCount    uint32
	dwTimeout uint32
}

// front 는 창마다 남은 재확인 횟수.
var front = map[uintptr]int{}

// bringToFront 는 창을 보이게 하고 맨 앞으로 올린다. 성공하면 true.
func bringToFront(h uintptr) bool {
	if h == 0 {
		return false
	}
	if ic, _, _ := pIsIconic.Call(h); ic != 0 {
		pShowWindow.Call(h, swRestore)
	} else {
		pShowWindow.Call(h, swShowNormal)
	}
	fg, _, _ := pGetForegroundWindow.Call()
	if fg == h {
		return true
	}
	// 2. 지금 앞에 있는 창의 입력 스레드에 잠깐 붙는다
	me, _, _ := pGetCurrentThreadId.Call()
	var other uintptr
	if fg != 0 {
		other, _, _ = pGetWindowThreadProcessId.Call(fg, 0)
	}
	attached := false
	if other != 0 && other != me {
		r, _, _ := pAttachThreadInput.Call(me, other, 1)
		attached = r != 0
	}
	// 3. 잠깐 "항상 위"로 올렸다 내린다
	pSetWindowPos.Call(h, hwndTopMost, 0, 0, 0, 0, swpNoMove|swpNoSize|swpShowWindow)
	pSetWindowPos.Call(h, hwndNoTopMost, 0, 0, 0, 0, swpNoMove|swpNoSize|swpShowWindow)
	pBringWindowToTop.Call(h)
	pSetForegroundWindow.Call(h)
	if attached {
		pAttachThreadInput.Call(me, other, 0)
	}
	fg, _, _ = pGetForegroundWindow.Call()
	return fg == h
}

// armFront 는 창을 앞으로 올리고, 처음 몇 초 동안 몇 번 더 확인하도록 타이머를 건다.
// 창 프로시저에서 wmTimer + frontTimerID 를 받으면 frontTick 을 부른다.
func armFront(h uintptr) {
	pAllowSetForegroundWindow.Call(^uintptr(0)) // ASFW_ANY: 이 프로세스가 띄우는 창도 막지 않게
	bringToFront(h)
	front[h] = 6 // 0.4초 간격으로 6번 (약 2.4초)
	pSetTimer.Call(h, frontTimerID, 400, 0)
}

// frontTick 은 타이머마다 부른다. 아직 앞에 없으면 다시 올린다.
func frontTick(h uintptr) {
	n := front[h] - 1
	front[h] = n
	ok := bringToFront(h)
	if n <= 0 {
		pKillTimer.Call(h, frontTimerID)
		delete(front, h)
		if !ok {
			// 끝내 앞으로 못 나왔으면 작업 표시줄에서 깜빡여 알린다 (창이 앞으로 올 때까지)
			fi := flashInfo{hwnd: h, dwFlags: 0x3 | 0xC} // FLASHW_ALL | FLASHW_TIMERNOFG
			fi.cbSize = uint32(unsafe.Sizeof(fi))
			pFlashWindowEx.Call(uintptr(unsafe.Pointer(&fi)))
		}
	}
}

// userTouched 는 메시지가 사용자의 키보드·마우스 입력인지 본다.
func userTouched(id uint32) bool {
	return id == 0x0100 || id == 0x0104 || id == 0x0201 || id == 0x0204 || id == 0x00A1 // KEYDOWN, SYSKEYDOWN, L/RBUTTONDOWN, NCLBUTTONDOWN
}

// stopFront 는 사용자가 이미 창을 직접 만졌으면 더 이상 끌어올리지 않게 한다.
func stopFront(h uintptr) {
	if _, ok := front[h]; ok {
		pKillTimer.Call(h, frontTimerID)
		delete(front, h)
	}
}
