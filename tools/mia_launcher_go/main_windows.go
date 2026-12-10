//go:build windows

// MIA 런처 — 실행 파일 하나에 게임 전체를 담아 두고, 누르면 그 자리에 풀어서 바로 시작한다.
// "현장 즉시 배포"용: USB나 로컬 전달로 이 파일 하나만 받으면 된다. 네트워크 접속은 없다 —
// 그래서 화면 문구도 "다운로드"가 아니라 "설치 중"/"푸는 중"으로 둔다(실제로 하는 일 그대로).
// Win32 API 를 syscall 로 직접 부른다(Go 표준 패키지만 사용) — MIA 메모장과 같은 방식.
package main

import (
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"syscall"
	"unsafe"
)

var (
	user32   = syscall.NewLazyDLL("user32.dll")
	gdi32    = syscall.NewLazyDLL("gdi32.dll")
	kernel32 = syscall.NewLazyDLL("kernel32.dll")
	comctl32 = syscall.NewLazyDLL("comctl32.dll")

	pRegisterClassExW     = user32.NewProc("RegisterClassExW")
	pCreateWindowExW      = user32.NewProc("CreateWindowExW")
	pDefWindowProcW       = user32.NewProc("DefWindowProcW")
	pGetMessageW          = user32.NewProc("GetMessageW")
	pTranslateMessage     = user32.NewProc("TranslateMessage")
	pDispatchMessageW     = user32.NewProc("DispatchMessageW")
	pPostQuitMessage      = user32.NewProc("PostQuitMessage")
	pPostMessageW         = user32.NewProc("PostMessageW")
	pSendMessageW         = user32.NewProc("SendMessageW")
	pSetWindowTextW       = user32.NewProc("SetWindowTextW")
	pMessageBoxW          = user32.NewProc("MessageBoxW")
	pDestroyWindow        = user32.NewProc("DestroyWindow")
	pLoadCursorW          = user32.NewProc("LoadCursorW")
	pGetDC                = user32.NewProc("GetDC")
	pReleaseDC            = user32.NewProc("ReleaseDC")
	pSetProcessDPIAware   = user32.NewProc("SetProcessDPIAware")
	pShowWindow           = user32.NewProc("ShowWindow")
	pUpdateWindow         = user32.NewProc("UpdateWindow")
	pGetSystemMetrics     = user32.NewProc("GetSystemMetrics")
	pSetBkColor           = gdi32.NewProc("SetBkColor")
	pSetTextColor         = gdi32.NewProc("SetTextColor")
	pCreateSolidBrush     = gdi32.NewProc("CreateSolidBrush")
	pCreateFontW          = gdi32.NewProc("CreateFontW")
	pGetDeviceCaps        = gdi32.NewProc("GetDeviceCaps")
	pGetModuleHandleW     = kernel32.NewProc("GetModuleHandleW")
	pInitCommonControlsEx = comctl32.NewProc("InitCommonControlsEx")
)

const (
	wsCaption     = 0x00C00000
	wsSysMenu     = 0x00080000
	wsVisible     = 0x10000000
	wsChild       = 0x40000000
	ssCenterImage = 0x00000200

	wmDestroy        = 0x0002
	wmClose          = 0x0010
	wmCtlColorStatic = 0x0138
	wmAppDone        = 0x8000 + 1 // WM_APP+1: 추출이 끝났다는 신호(다른 goroutine이 PostMessage로 보냄)
	wmAppFail        = 0x8000 + 2

	pbmSetRange32 = 0x0406
	pbmSetPos     = 0x0402
	iccProgressClass = 0x00000020

	mbIconError = 0x00000010
)

type initCommonControlsEx struct {
	size  uint32
	icc   uint32
}

type wndClassEx struct {
	cbSize        uint32
	style         uint32
	lpfnWndProc   uintptr
	cbClsExtra    int32
	cbWndExtra    int32
	hInstance     uintptr
	hIcon         uintptr
	hCursor       uintptr
	hbrBackground uintptr
	lpszMenuName  *uint16
	lpszClassName *uint16
	hIconSm       uintptr
}

type point struct{ x, y int32 }

type msg struct {
	hwnd    uintptr
	message uint32
	wParam  uintptr
	lParam  uintptr
	time    uint32
	pt      point
	private uint32
}

type app struct {
	hwnd     uintptr
	status   uintptr
	progress uintptr
	font     uintptr
	statusBg uintptr
	dpi      int
	destDir  string
}

var a app

func init() { runtime.LockOSThread() }

func u16(s string) *uint16 { p, _ := syscall.UTF16PtrFromString(s); return p }

func send(h uintptr, m uint32, w, l uintptr) uintptr {
	r, _, _ := pSendMessageW.Call(h, uintptr(m), w, l)
	return r
}

func scale(v int) int { return v * a.dpi / 96 }

func msgBoxError(text string) {
	pMessageBoxW.Call(a.hwnd, uintptr(unsafe.Pointer(u16(text))), uintptr(unsafe.Pointer(u16("MIA 런처"))), mbIconError)
}

func makeFont(px int) uintptr {
	// 높이를 음수로 주면 Win32 가 "셀 높이"가 아니라 "글자 높이"로 맞춘다(문서화된 관례).
	height := uintptr(uint32(int32(-px)))
	f, _, _ := pCreateFontW.Call(height, 0, 0, 0, 400, 0, 0, 0, 1, 0, 0, 5, 0,
		uintptr(unsafe.Pointer(u16("Malgun Gothic"))))
	return f
}

func setStatus(text string) {
	pSetWindowTextW.Call(a.status, uintptr(unsafe.Pointer(u16(text))))
}

// setProgress 는 0~1000(천분율)로 받는다 — 퍼센트 하나로는 1% 단위라 끝에서 뭉개져 보이는 걸 줄이려고.
func setProgress(perMille int) {
	send(a.progress, pbmSetPos, uintptr(perMille), 0)
}

func wndProc(h, idp, w, l uintptr) (ret uintptr) {
	defer func() {
		if r := recover(); r != nil {
			msgBoxError("알 수 없는 문제가 생겼습니다.")
			os.Exit(1)
		}
	}()
	id := uint32(idp)
	switch id {
	case wmCtlColorStatic:
		pSetBkColor.Call(w, 0xF3F3F3)
		pSetTextColor.Call(w, 0x2B2B2B)
		return a.statusBg
	case wmAppDone:
		onExtractDone()
		return 0
	case wmAppFail:
		msgBoxError("설치를 끝내지 못했습니다.\n" + lastErrText)
		pPostQuitMessage.Call(1)
		return 0
	case wmClose:
		pDestroyWindow.Call(h)
		return 0
	case wmDestroy:
		pPostQuitMessage.Call(0)
		return 0
	}
	r, _, _ := pDefWindowProcW.Call(h, idp, w, l)
	return r
}

var lastErrText string

func child(class, text string, style int, x, y, w, h int) uintptr {
	inst, _, _ := pGetModuleHandleW.Call(0)
	c, _, _ := pCreateWindowExW.Call(0, uintptr(unsafe.Pointer(u16(class))), uintptr(unsafe.Pointer(u16(text))),
		uintptr(wsChild|wsVisible|style), uintptr(scale(x)), uintptr(scale(y)), uintptr(scale(w)), uintptr(scale(h)),
		a.hwnd, 0, inst, 0)
	return c
}

func main() {
	defer func() {
		if r := recover(); r != nil {
			msgBoxError("MIA 런처에 문제가 생겼습니다.")
			os.Exit(1)
		}
	}()

	pSetProcessDPIAware.Call()
	hdc, _, _ := pGetDC.Call(0)
	dpi, _, _ := pGetDeviceCaps.Call(hdc, 90) // LOGPIXELSY
	pReleaseDC.Call(0, hdc)
	a.dpi = int(dpi)
	if a.dpi <= 0 {
		a.dpi = 96
	}

	icc := initCommonControlsEx{icc: iccProgressClass}
	icc.size = uint32(unsafe.Sizeof(icc))
	pInitCommonControlsEx.Call(uintptr(unsafe.Pointer(&icc)))

	exe, err := os.Executable()
	if err != nil {
		exe, _ = filepath.Abs(os.Args[0])
	}
	a.destDir = filepath.Join(filepath.Dir(exe), "MIA")

	inst, _, _ := pGetModuleHandleW.Call(0)
	cb := syscall.NewCallback(wndProc)
	cursor, _, _ := pLoadCursorW.Call(0, 32512) // IDC_ARROW
	a.statusBg, _, _ = pCreateSolidBrush.Call(0xF3F3F3)
	cls := u16("MiaLauncherWindow")
	wc := wndClassEx{lpfnWndProc: cb, hInstance: inst, hCursor: cursor, hbrBackground: a.statusBg, lpszClassName: cls}
	wc.cbSize = uint32(unsafe.Sizeof(wc))
	pRegisterClassExW.Call(uintptr(unsafe.Pointer(&wc)))

	sw, _, _ := pGetSystemMetrics.Call(0)
	sh, _, _ := pGetSystemMetrics.Call(1)
	ww, wh := scale(420), scale(150)
	a.hwnd, _, _ = pCreateWindowExW.Call(0, uintptr(unsafe.Pointer(cls)), uintptr(unsafe.Pointer(u16("MIA 설치"))),
		wsCaption|wsSysMenu|wsVisible, (sw-uintptr(ww))/2, (sh-uintptr(wh))/2, uintptr(ww), uintptr(wh), 0, 0, inst, 0)
	if a.hwnd == 0 {
		return
	}

	a.font = makeFont(scale(16))
	a.status = child("STATIC", "준비하는 중…", ssCenterImage, 20, 24, 380, 26)
	send(a.status, 0x0030 /* WM_SETFONT */, a.font, 1)
	a.progress = child("msctls_progress32", "", 0, 20, 64, 380, 24)
	send(a.progress, pbmSetRange32, 0, 1000)
	setProgress(0)

	pShowWindow.Call(a.hwnd, 5)
	pUpdateWindow.Call(a.hwnd)

	go runInstall()

	var mm msg
	for {
		r, _, _ := pGetMessageW.Call(uintptr(unsafe.Pointer(&mm)), 0, 0, 0)
		if int32(r) <= 0 {
			break
		}
		pTranslateMessage.Call(uintptr(unsafe.Pointer(&mm)))
		pDispatchMessageW.Call(uintptr(unsafe.Pointer(&mm)))
	}
}

// runInstall 은 별도 goroutine 에서 돈다. 진행률 바·글자는 여기서 바로 갱신해도 안전하다
// (SendMessageW·SetWindowTextW 는 원래 다른 스레드에서 불러도 되는 Win32 API다).
// 다 되면(또는 실패하면) WM_APP 메시지로 창(메인 루프)에 알린다.
func runInstall() {
	defer func() {
		if r := recover(); r != nil {
			lastErrText = "설치 중 문제가 생겼습니다."
			pPostMessageW.Call(a.hwnd, wmAppFail, 0, 0)
		}
	}()

	setStatus("압축을 푸는 중…")
	lastPct := -1
	err := extractZip(gameZip, a.destDir, func(done, total int64) {
		if total <= 0 {
			return
		}
		pct := int(done * 1000 / total)
		if pct != lastPct {
			lastPct = pct
			setProgress(pct)
		}
	})
	if err != nil {
		lastErrText = err.Error()
		pPostMessageW.Call(a.hwnd, wmAppFail, 0, 0)
		return
	}
	setProgress(1000)
	pPostMessageW.Call(a.hwnd, wmAppDone, 0, 0)
}

// onExtractDone 은 메인(UI) 스레드에서 실행된다 — 창을 닫고 게임을 띄우는 일은 여기서.
func onExtractDone() {
	setStatus("설치 완료! 게임을 시작합니다…")
	exePath := filepath.Join(a.destDir, "MIA.exe")
	cmd := exec.Command(exePath)
	cmd.Dir = a.destDir
	if err := cmd.Start(); err != nil {
		msgBoxError("설치는 끝났지만 게임을 바로 시작하지 못했습니다.\n" +
			"\"" + a.destDir + "\" 폴더에서 MIA.exe 를 직접 눌러 주세요.\n(" + err.Error() + ")")
	}
	pPostQuitMessage.Call(0)
}
