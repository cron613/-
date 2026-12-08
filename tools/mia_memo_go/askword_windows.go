//go:build windows

package main

// 둘만 아는 말을 묻는 작은 창. Enter = 열기, Esc = 닫기 (IsDialogMessage 로 대화 상자처럼 동작).

import (
	"syscall"
	"unsafe"
)

var (
	pIsDialogMessageW = user32.NewProc("IsDialogMessageW")
	pGetStockObject   = gdi32.NewProc("GetStockObject")
)

const (
	esAutoHScroll = 0x0080
	wsBorder      = 0x00800000
	wsTabStop     = 0x00010000
	wsCaption     = 0x00C00000
	wsSysMenu     = 0x00080000
	wsExDlgModal  = 0x00000001
	bsDefPush     = 0x00000001
	idOK          = 1
	idCancel      = 2
	idWordEdit    = 100
)

var ask struct {
	hwnd   uintptr
	edit   uintptr
	word   string
	ok     bool
	done   bool
	class  bool
	cb     uintptr
	font   uintptr
	errMsg uintptr
}

func askProc(h, idp, w, l uintptr) uintptr {
	defer guard()
	switch uint32(idp) {
	case wmCommand:
		switch w & 0xFFFF {
		case idOK:
			n, _, _ := pGetWindowTextLenW.Call(ask.edit)
			buf := make([]uint16, n+1)
			pGetWindowTextW.Call(ask.edit, uintptr(unsafe.Pointer(&buf[0])), n+1)
			ask.word = syscall.UTF16ToString(buf)
			if ask.word == "" {
				return 0
			}
			ask.ok, ask.done = true, true
			pDestroyWindow.Call(h)
		case idCancel:
			ask.done = true
			pDestroyWindow.Call(h)
		}
		return 0
	case wmClose:
		ask.done = true
		pDestroyWindow.Call(h)
		return 0
	case wmTimer:
		if w == frontTimerID {
			frontTick(h)
			return 0
		}
	case wmCtlColorStatic: // 글자 바탕을 창과 같은 흰색으로
		if l == ask.errMsg {
			pSetTextColor.Call(w, 0x1C2BC4)
		}
		pSetBkColor.Call(w, 0xFFFFFF)
		white, _, _ := pGetStockObject.Call(0) // WHITE_BRUSH
		return white
	}
	r, _, _ := pDefWindowProcW.Call(h, idp, w, l)
	return r
}

func child(class, text string, style, x, y, w, h, id uintptr) uintptr {
	c, _, _ := pCreateWindowExW.Call(0, uintptr(unsafe.Pointer(u16(class))), uintptr(unsafe.Pointer(u16(text))),
		wsChild|wsVisible|style, uintptr(scale(int(x))), uintptr(scale(int(y))), uintptr(scale(int(w))), uintptr(scale(int(h))),
		ask.hwnd, id, 0, 0)
	send(c, wmSetFont, ask.font, 1)
	return c
}

// askWord 는 말을 묻고, 닫으면 ok=false.
func askWord(message string) (string, bool) {
	inst, _, _ := pGetModuleHandleW.Call(0)
	cls := u16("MiaWordWindow")
	if !ask.class {
		ask.cb = syscall.NewCallback(askProc)
		cursor, _, _ := pLoadCursorW.Call(0, 32512)
		wc := wndClassEx{lpfnWndProc: ask.cb, hInstance: inst, hCursor: cursor, hbrBackground: 6, lpszClassName: cls}
		wc.cbSize = uint32(unsafe.Sizeof(wc))
		pRegisterClassExW.Call(uintptr(unsafe.Pointer(&wc)))
		ask.class = true
	}
	if ask.font == 0 {
		ask.font = makeFont(scale(15))
	}
	ask.word, ask.ok, ask.done = "", false, false
	sw, _, _ := pGetSystemMetrics.Call(0)
	sh, _, _ := pGetSystemMetrics.Call(1)
	ww, wh := scale(440), scale(220)
	ask.hwnd, _, _ = pCreateWindowExW.Call(wsExDlgModal, uintptr(unsafe.Pointer(cls)), uintptr(unsafe.Pointer(u16(letterName+" - MIA 메모장"))),
		wsCaption|wsSysMenu|wsVisible, (sw-uintptr(ww))/2, (sh-uintptr(wh))/2, uintptr(ww), uintptr(wh), 0, 0, inst, 0)
	if ask.hwnd == 0 {
		return "", false
	}
	first := wordText
	child("STATIC", first, 0, 20, 16, 390, 22, 0)
	ask.errMsg = 0
	if message != first {
		ask.errMsg = child("STATIC", message, 0, 20, 40, 390, 22, 0)
	}
	// ES_PASSWORD 를 쓰면 Windows 가 그 칸에서 한글 입력기(IME)를 꺼 버려서 한글 말을 적을 수 없다.
	// 게임에서도 말이 그대로 보이게 적으므로 여기서도 보이게 둔다.
	ask.edit = child("EDIT", "", wsBorder|wsTabStop|esAutoHScroll, 20, 70, 390, 30, idWordEdit)
	child("BUTTON", "열기", wsTabStop|bsDefPush, 236, 120, 84, 32, idOK)
	child("BUTTON", "닫기", wsTabStop, 326, 120, 84, 32, idCancel)
	armFront(ask.hwnd) // 게임이 꺼진 뒤 뜨므로 맨 앞으로 데려온다
	pSetFocus.Call(ask.edit)

	var mm msg
	for !ask.done {
		r, _, _ := pGetMessageW.Call(uintptr(unsafe.Pointer(&mm)), 0, 0, 0)
		if int32(r) <= 0 {
			break
		}
		if userTouched(mm.message) {
			stopFront(ask.hwnd)
		}
		if d, _, _ := pIsDialogMessageW.Call(ask.hwnd, uintptr(unsafe.Pointer(&mm))); d != 0 {
			continue
		}
		pTranslateMessage.Call(uintptr(unsafe.Pointer(&mm)))
		pDispatchMessageW.Call(uintptr(unsafe.Pointer(&mm)))
	}
	return ask.word, ask.ok
}
