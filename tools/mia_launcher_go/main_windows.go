//go:build windows

// MIA 기록 복원 마법사 — 실행 파일 하나에 게임 전체를 담아 두고, 누르면 그 자리에
// 복원해서 바로 시작한다. "현장 즉시 배포"용: 파일 하나만 전달하면 된다.
//
// 진짜 윈도우 설치 마법사처럼 세 쪽으로 나눈다: 환영 → 진행 → 마침(Wizard 97 구성과
// 같다 — 위쪽 띠 배너 + 본문 + 아래 구분선과 뒤로/다음/취소 버튼). 이 설치 과정도
// 이야기의 일부다 — MIA 세계관의 "보존 기록" 복원 절차처럼 꾸몄다. 하지만 꾸민 건
// 말투와 화면 구성뿐이다: 서명 확인·기록 복원·무결성 검증은 전부 실제로 일어나는 일이고,
// 진행률·속도·남은 시간·복원량·마침 화면의 통계는 전부 실측값이다. 연출을 위해 일을
// 더 느리게 만들지 않는다. 네트워크 접속이 없으니 "다운로드"라고 쓰지 않는다. 실제
// 오류는 이 테마 화면이 아니라 평범한 시스템 오류 창(msgBoxError)으로만 보여준다 —
// 서사와 오류를 섞지 않는다. 취소 확인 역시 평범한 시스템 대화상자다.
//
// 최초 설치 뒤에는(설치가 이미 돼 있고 실행도 되면) 이 세 쪽 마법사 자체를 건너뛰고
// 게임을 곧장 띄운다 — 매번 같은 "의식"을 다시 보여주지 않는다.
//
// Win32 API 를 syscall 로 직접 부른다(Go 표준 패키지 + klauspost/compress 만 사용,
// 레지스트리만 golang.org/x/sys/windows/registry — uninstall.go) — MIA 메모장과 같은 방식.
package main

import (
	"crypto/sha3"
	"encoding/hex"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"slices"
	"syscall"
	"time"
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
	pInvalidateRect       = user32.NewProc("InvalidateRect")
	pBeginPaint           = user32.NewProc("BeginPaint")
	pEndPaint             = user32.NewProc("EndPaint")
	pEnableWindow         = user32.NewProc("EnableWindow")
	pSetFocus             = user32.NewProc("SetFocus")
	pSetBkColor           = gdi32.NewProc("SetBkColor")
	pSetTextColor         = gdi32.NewProc("SetTextColor")
	pCreateSolidBrush     = gdi32.NewProc("CreateSolidBrush")
	pCreateFontW          = gdi32.NewProc("CreateFontW")
	pGetDeviceCaps        = gdi32.NewProc("GetDeviceCaps")
	pSelectObject         = gdi32.NewProc("SelectObject")
	pMoveToEx             = gdi32.NewProc("MoveToEx")
	pLineTo               = gdi32.NewProc("LineTo")
	pCreatePen            = gdi32.NewProc("CreatePen")
	pDeleteObject         = gdi32.NewProc("DeleteObject")
	pFillRect             = user32.NewProc("FillRect")
	pGetModuleHandleW     = kernel32.NewProc("GetModuleHandleW")
	pInitCommonControlsEx = comctl32.NewProc("InitCommonControlsEx")
	pGetClientRectW       = user32.NewProc("GetClientRect")
	pAdjustWindowRectEx   = user32.NewProc("AdjustWindowRectEx")
)

const (
	wsCaption     = 0x00C00000
	wsSysMenu     = 0x00080000
	wsVisible     = 0x10000000
	wsChild       = 0x40000000
	wsDisabled    = 0x08000000
	ssCenterImage = 0x00000200
	ssLeft        = 0x00000000
	bsPushButton  = 0x00000000
	bsDefButton   = 0x00000001

	wmDestroy        = 0x0002
	wmClose          = 0x0010
	wmPaint          = 0x000F
	wmCommand        = 0x0111
	wmCtlColorStatic = 0x0138
	wmAppProgress    = 0x8000 + 1 // WM_APP+1: 진행 알림(다른 goroutine이 보냄) — lParam 에 포인터
	wmAppDone        = 0x8000 + 2
	wmAppFail        = 0x8000 + 3

	pbmSetRange32    = 0x0406
	pbmSetPos        = 0x0402
	iccProgressClass = 0x00000020

	mbIconError    = 0x00000010
	mbIconInfo     = 0x00000040
	mbIconQuestion = 0x00000020
	mbYesNo        = 0x00000004
	idYes          = 6

	sparklineSamples = 60

	// 마법사 쪽(페이지) — 실제 설치 마법사처럼 환영 → 진행 → 마침 순서로만 나아간다.
	pageWelcome  = 0
	pageProgress = 1
	pageFinish   = 2

	idBack   = 1001
	idNext   = 1002
	idCancel = 1003
)

type initCommonControlsEx struct {
	size uint32
	icc  uint32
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

type rect struct{ left, top, right, bottom int32 }

type paintStruct struct {
	hdc         uintptr
	fErase      int32
	rcPaint     rect
	fRestore    int32
	fIncUpdate  int32
	rgbReserved [32]byte
}

type app struct {
	hwnd uintptr
	page int

	bannerTitle uintptr
	bannerSub   uintptr
	welcomeBody uintptr
	finishBody  uintptr
	status      uintptr
	progress    uintptr
	readout     uintptr
	sparkLabel  uintptr
	spark       uintptr

	btnBack   uintptr
	btnNext   uintptr
	btnCancel uintptr

	headerFnt uintptr
	font      uintptr
	monoFnt   uintptr
	statusBg  uintptr
	bannerBg  uintptr
	dpi       int
	destDir   string

	installStart time.Time
	lastProgress Progress

	sparkData [sparklineSamples]float64
	sparkMax  float64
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
	// 실제 오류만 여기로 온다 — 테마 화면의 말투를 쓰지 않는다. 섞이면 안 된다.
	pMessageBoxW.Call(a.hwnd, uintptr(unsafe.Pointer(u16(text))), uintptr(unsafe.Pointer(u16("MIA 런처 — 오류"))), mbIconError)
}

// confirmCancel 도 평범한 시스템 대화상자다 — 취소 여부를 묻는 건 서사가 아니라
// 보통의 설치 마법사 동작이라서, MIA 말투를 입히지 않는다.
func confirmCancel() bool {
	r, _, _ := pMessageBoxW.Call(a.hwnd,
		uintptr(unsafe.Pointer(u16("설치를 취소하시겠습니까?\n지금까지 복원된 자료는 폴더에 그대로 남습니다."))),
		uintptr(unsafe.Pointer(u16("MIA 기록 복원 마법사"))),
		mbYesNo|mbIconQuestion)
	return r == idYes
}

func makeFont(px int, bold bool) uintptr {
	height := uintptr(uint32(int32(-px)))
	weight := uintptr(400)
	if bold {
		weight = 700
	}
	f, _, _ := pCreateFontW.Call(height, 0, 0, 0, weight, 0, 0, 0, 1, 0, 0, 5, 0,
		uintptr(unsafe.Pointer(u16("Malgun Gothic"))))
	return f
}

func setText(h uintptr, text string) {
	pSetWindowTextW.Call(h, uintptr(unsafe.Pointer(u16(text))))
}

func showWin(h uintptr, visible bool) {
	if visible {
		pShowWindow.Call(h, 5)
	} else {
		pShowWindow.Call(h, 0)
	}
}

func enableWin(h uintptr, enabled bool) {
	v := uintptr(0)
	if enabled {
		v = 1
	}
	pEnableWindow.Call(h, v)
}

// setProgress 는 0~1000(천분율)로 받는다.
func setProgress(perMille int) {
	send(a.progress, pbmSetPos, uintptr(perMille), 0)
}

func wndProc(h, idp, w, l uintptr) (ret uintptr) {
	defer func() {
		if r := recover(); r != nil {
			msgBoxError(fmt.Sprintf("알 수 없는 문제가 생겼습니다.\n%v", r))
			os.Exit(1)
		}
	}()
	id := uint32(idp)
	switch id {
	case wmCtlColorStatic:
		// 배너(위쪽 띠) 위의 글자는 배너 배경(흰색)에 맞추고, 나머지는 본문 배경(옅은
		// 회색)에 맞춘다 — wParam 은 글자를 그릴 HDC, lParam 은 그 컨트롤의 핸들이다.
		ctrl := l
		if ctrl == a.bannerTitle || ctrl == a.bannerSub {
			pSetBkColor.Call(w, 0xFFFFFF)
			pSetTextColor.Call(w, 0x1A1A1A)
			return a.bannerBg
		}
		pSetBkColor.Call(w, 0xF3F3F3)
		pSetTextColor.Call(w, 0x2B2B2B)
		return a.statusBg
	case wmPaint:
		if h == a.spark {
			paintSparkline(h)
			return 0
		}
		if h == a.hwnd {
			paintChrome(h)
			return 0
		}
	case wmCommand:
		if uint32(w)>>16 == 0 { // BN_CLICKED
			switch uintptr(uint32(w) & 0xFFFF) {
			case idNext:
				onNextClicked()
			case idCancel:
				onCancelClicked()
			}
		}
		return 0
	case wmAppProgress:
		// l 은 runInstall() 이 SendMessageW(동기)로 보낸 &p 를 담은 lParam 이다 — 보내는
		// 고루틴이 이 메시지 처리가 끝날 때까지 그 syscall 안에서 블록돼 있으므로(비동기
		// PostMessage 가 아니다) 가리키는 값이 여기서 안전하게 살아 있다. go vet 의
		// unsafeptr 경고는 이 보장을 못 보고 일반적으로 조심하라는 뜻이라 여기선 괜찮다.
		p := (*Progress)(unsafe.Pointer(l))
		onProgressUI(*p)
		return 0
	case wmAppDone:
		onInstallDone()
		return 0
	case wmAppFail:
		// 위와 같은 이유로 안전하다(fail() 도 SendMessageW 로 보낸다).
		errText := (*string)(unsafe.Pointer(l))
		msgBoxError(*errText)
		pPostQuitMessage.Call(1)
		return 0
	case wmClose:
		if a.page == pageProgress {
			if !confirmCancel() {
				return 0
			}
			os.Exit(1)
		}
		pDestroyWindow.Call(h)
		return 0
	case wmDestroy:
		pPostQuitMessage.Call(0)
		return 0
	}
	r, _, _ := pDefWindowProcW.Call(h, idp, w, l)
	return r
}

func child(class, text string, style int, x, y, w, h int, id uintptr, cb uintptr) uintptr {
	inst, _, _ := pGetModuleHandleW.Call(0)
	var clsPtr uintptr
	if cb != 0 {
		wc := wndClassEx{lpfnWndProc: cb, hInstance: inst, hbrBackground: a.statusBg, lpszClassName: u16(class)}
		wc.cbSize = uint32(unsafe.Sizeof(wc))
		pRegisterClassExW.Call(uintptr(unsafe.Pointer(&wc)))
		clsPtr = uintptr(unsafe.Pointer(u16(class)))
	} else {
		clsPtr = uintptr(unsafe.Pointer(u16(class)))
	}
	c, _, _ := pCreateWindowExW.Call(0, clsPtr, uintptr(unsafe.Pointer(u16(text))),
		uintptr(wsChild|wsVisible|style), uintptr(scale(x)), uintptr(scale(y)), uintptr(scale(w)), uintptr(scale(h)),
		a.hwnd, id, inst, 0)
	return c
}

// paintChrome 은 창 전체를 "설치 마법사처럼" 보이게 하는 틀을 그린다 — 위쪽 흰 배너
// 띠와 그 아래 구분선, 버튼 줄 위 구분선. 본문의 옅은 회색 배경은 창 클래스 배경
// 색으로 이미 그려져 있다(기본 WM_ERASEBKGND).
func paintChrome(h uintptr) {
	var ps paintStruct
	hdc, _, _ := pBeginPaint.Call(h, uintptr(unsafe.Pointer(&ps)))
	defer pEndPaint.Call(h, uintptr(unsafe.Pointer(&ps)))

	var rc rect
	pGetClientRectW.Call(h, uintptr(unsafe.Pointer(&rc)))

	bannerH := int32(scale(64))
	buttonBarY := rc.bottom - int32(scale(46))

	bannerRect := rect{left: 0, top: 0, right: rc.right, bottom: bannerH}
	pFillRect.Call(hdc, uintptr(unsafe.Pointer(&bannerRect)), a.bannerBg)

	drawHLine(hdc, 0, rc.right, bannerH)
	drawHLine(hdc, 0, rc.right, buttonBarY)
}

func drawHLine(hdc uintptr, x1, x2, y int32) {
	pen, _, _ := pCreatePen.Call(0, 1, 0xD0D0D0)
	old, _, _ := pSelectObject.Call(hdc, pen)
	pMoveToEx.Call(hdc, uintptr(x1), uintptr(y), 0)
	pLineTo.Call(hdc, uintptr(x2), uintptr(y))
	pSelectObject.Call(hdc, old)
	pDeleteObject.Call(pen)
}

// paintSparkline 은 최근 처리 속도 표본을 꺾은선으로 그린다 — 실측값 그대로, 꾸며낸 모양이 아니다.
func paintSparkline(h uintptr) {
	var ps paintStruct
	hdc, _, _ := pBeginPaint.Call(h, uintptr(unsafe.Pointer(&ps)))
	defer pEndPaint.Call(h, uintptr(unsafe.Pointer(&ps)))

	var rc rect
	pGetClientRectW.Call(h, uintptr(unsafe.Pointer(&rc)))
	bg, _, _ := pCreateSolidBrush.Call(0xFFFFFF)
	pFillRect.Call(hdc, uintptr(unsafe.Pointer(&rc)), bg)
	pDeleteObject.Call(bg)

	if a.sparkMax <= 0 {
		return
	}
	pen, _, _ := pCreatePen.Call(0, 2, 0xC87F00) // PS_SOLID, width 2, MIA 주황/분홍 계열 악센트
	old, _, _ := pSelectObject.Call(hdc, pen)
	defer func() {
		pSelectObject.Call(hdc, old)
		pDeleteObject.Call(pen)
	}()

	w := float64(rc.right - rc.left)
	hgt := float64(rc.bottom - rc.top)
	step := w / float64(sparklineSamples-1)
	first := true
	for i := range sparklineSamples {
		v := a.sparkData[i]
		y := hgt - (v/a.sparkMax)*hgt*0.9 - hgt*0.05
		x := float64(i) * step
		if first {
			pMoveToEx.Call(hdc, uintptr(int32(x)), uintptr(int32(y)), 0)
			first = false
		} else {
			pLineTo.Call(hdc, uintptr(int32(x)), uintptr(int32(y)))
		}
	}
}

func pushSpark(v float64) {
	copy(a.sparkData[:], a.sparkData[1:])
	a.sparkData[sparklineSamples-1] = v
	if v > a.sparkMax {
		a.sparkMax = v
	}
	pInvalidateRect.Call(a.spark, 0, 1)
}

func main() {
	defer func() {
		if r := recover(); r != nil {
			msgBoxError(fmt.Sprintf("MIA 런처에 문제가 생겼습니다.\n%v", r))
			os.Exit(1)
		}
	}()

	if slices.Contains(os.Args[1:], "--uninstall") {
		runUninstall(slices.Contains(os.Args[1:], "--silent"))
		return
	}

	exe, err := os.Executable()
	if err != nil {
		exe, _ = filepath.Abs(os.Args[0])
	}
	a.destDir = filepath.Join(filepath.Dir(exe), "MIA")

	// 최초 설치 뒤 재실행이면: 마법사 세 쪽을 다시 보여주지 않고 곧바로 게임을 띄운다.
	// (설치가 깨져 있으면(exe 가 없거나 못 띄우면) 조용히 아래 전체 설치로 넘어간다 — 자가 복구.)
	if alreadyInstalled(a.destDir) && launchGame(a.destDir) == nil {
		return
	}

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

	inst, _, _ := pGetModuleHandleW.Call(0)
	cb := syscall.NewCallback(wndProc)
	cursor, _, _ := pLoadCursorW.Call(0, 32512) // IDC_ARROW
	a.statusBg, _, _ = pCreateSolidBrush.Call(0xF3F3F3)
	a.bannerBg, _, _ = pCreateSolidBrush.Call(0xFFFFFF)
	cls := u16("MiaReconstructionWindow")
	wc := wndClassEx{lpfnWndProc: cb, hInstance: inst, hCursor: cursor, hbrBackground: a.statusBg, lpszClassName: cls}
	wc.cbSize = uint32(unsafe.Sizeof(wc))
	pRegisterClassExW.Call(uintptr(unsafe.Pointer(&wc)))

	// CreateWindowExW 의 너비·높이는 "바깥" 전체 창 크기(제목줄·테두리 포함)다. 자식
	// 컨트롤 좌표는 전부 "안쪽"(클라이언트) 기준으로 짰으므로, AdjustWindowRectEx 로
	// 원하는 클라이언트 크기(520x400)에 맞는 바깥 크기를 구해야 아래 버튼 줄이 창
	// 테두리 밖으로 밀려나지 않는다.
	const (
		clientW = 520
		clientH = 400
	)
	wrc := rect{0, 0, int32(scale(clientW)), int32(scale(clientH))}
	pAdjustWindowRectEx.Call(uintptr(unsafe.Pointer(&wrc)), uintptr(wsCaption|wsSysMenu), 0, 0)
	ww := int(wrc.right - wrc.left)
	wh := int(wrc.bottom - wrc.top)

	sw, _, _ := pGetSystemMetrics.Call(0)
	sh, _, _ := pGetSystemMetrics.Call(1)
	a.hwnd, _, _ = pCreateWindowExW.Call(0, uintptr(unsafe.Pointer(cls)), uintptr(unsafe.Pointer(u16("MIA 기록 복원 마법사"))),
		wsCaption|wsSysMenu|wsVisible, (sw-uintptr(ww))/2, (sh-uintptr(wh))/2, uintptr(ww), uintptr(wh), 0, 0, inst, 0)
	if a.hwnd == 0 {
		return
	}

	a.headerFnt = makeFont(scale(16), true)
	a.font = makeFont(scale(13), false)
	a.monoFnt = makeFont(scale(12), false)

	// --- 배너(위쪽 띠): 쪽이 바뀔 때마다 제목/부제가 바뀐다 ---
	a.bannerTitle = child("STATIC", "MIA 기록 복원 마법사", ssLeft, 20, 14, 480, 24, 0, 0)
	send(a.bannerTitle, 0x0030, a.headerFnt, 1)
	a.bannerSub = child("STATIC", "MIA RECORD RECONSTRUCTION SYSTEM", ssLeft, 20, 40, 480, 18, 0, 0)
	send(a.bannerSub, 0x0030, a.monoFnt, 1)

	// --- 환영 쪽 ---
	a.welcomeBody = child("STATIC", welcomeText, ssLeft, 20, 84, 480, 220, 0, 0)
	send(a.welcomeBody, 0x0030, a.font, 1)

	// --- 진행 쪽 ---
	a.status = child("STATIC", "보존 기록 인증서를 확인하는 중…", ssLeft, 20, 84, 480, 20, 0, 0)
	send(a.status, 0x0030, a.font, 1)
	a.progress = child("msctls_progress32", "", 0, 20, 112, 480, 20, 0, 0)
	send(a.progress, pbmSetRange32, 0, 1000)
	setProgress(0)
	a.readout = child("STATIC", "", ssLeft, 20, 140, 480, 18, 0, 0)
	send(a.readout, 0x0030, a.monoFnt, 1)
	a.sparkLabel = child("STATIC", "실시간 처리량 (MB/s)", ssLeft, 20, 166, 480, 16, 0, 0)
	send(a.sparkLabel, 0x0030, a.monoFnt, 1)
	a.spark = child("MiaSparkline", "", 0, 20, 186, 480, 150, 0, syscall.NewCallback(wndProc))

	// --- 마침 쪽 ---
	a.finishBody = child("STATIC", "", ssLeft, 20, 84, 480, 220, 0, 0)
	send(a.finishBody, 0x0030, a.font, 1)

	// --- 버튼 줄(뒤로 / 다음 / 취소) — 실제 설치 마법사와 같은 위치: 아래 오른쪽 ---
	a.btnBack = child("BUTTON", "< 뒤로", bsPushButton|wsDisabled, 234, 365, 80, 24, idBack, 0)
	send(a.btnBack, 0x0030, a.font, 1)
	a.btnNext = child("BUTTON", "다음 >", bsDefButton, 322, 365, 90, 24, idNext, 0)
	send(a.btnNext, 0x0030, a.font, 1)
	a.btnCancel = child("BUTTON", "취소", bsPushButton, 420, 365, 80, 24, idCancel, 0)
	send(a.btnCancel, 0x0030, a.font, 1)

	showPage(pageWelcome)

	pShowWindow.Call(a.hwnd, 5)
	pUpdateWindow.Call(a.hwnd)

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

const welcomeText = "이 마법사는 MIA 보존 기록 보관소에서 자료를 복원하여 실행 환경을 구축합니다.\r\n\r\n" +
	"복원 중에는 해시 목록의 전자서명(SLH-DSA-SHAKE-256s)과 각 기록의 해시(SHA3-512)를 " +
	"실제로 검증합니다 — 하나라도 어긋나면 복원을 멈춥니다.\r\n\r\n" +
	"계속하려면 \"다음\"을 눌러 주세요."

// showPage 는 세 쪽(환영/진행/마침) 사이를 오간다 — 실제 설치 마법사처럼 한쪽
// 방향으로만 나아간다(뒤로 가기 없음: 진행 중에는 되돌릴 일이 없다).
func showPage(p int) {
	a.page = p

	showWin(a.welcomeBody, p == pageWelcome)
	showWin(a.status, p == pageProgress)
	showWin(a.progress, p == pageProgress)
	showWin(a.readout, p == pageProgress)
	showWin(a.sparkLabel, p == pageProgress)
	showWin(a.spark, p == pageProgress)
	showWin(a.finishBody, p == pageFinish)

	enableWin(a.btnBack, false) // 뒤로 갈 쪽이 없다 — 항상 꺼둔다(실제 마법사도 1쪽에서는 꺼둔다)

	switch p {
	case pageWelcome:
		setText(a.bannerTitle, "MIA 기록 복원 마법사")
		setText(a.btnNext, "다음 >")
		enableWin(a.btnNext, true)
		enableWin(a.btnCancel, true)
		pSetFocus.Call(a.btnNext)
	case pageProgress:
		setText(a.bannerTitle, "기록을 복원하는 중")
		enableWin(a.btnNext, false)
		enableWin(a.btnCancel, true)
	case pageFinish:
		setText(a.bannerTitle, "복원 완료")
		setText(a.btnNext, "마침")
		enableWin(a.btnNext, true)
		enableWin(a.btnCancel, false)
		pSetFocus.Call(a.btnNext)
	}
	pInvalidateRect.Call(a.hwnd, 0, 1)
}

func onNextClicked() {
	switch a.page {
	case pageWelcome:
		a.installStart = time.Now()
		showPage(pageProgress)
		go runInstall()
	case pageFinish:
		onFinish()
	}
}

func onCancelClicked() {
	if confirmCancel() {
		os.Exit(1)
	}
}

// --- 설치가 이미 돼 있는지 ---

func sentinelPath(destDir string) string { return filepath.Join(destDir, ".mia_launcher_installed") }

// sentinelValue 는 "지금 이 런처 안에 담긴 게임"의 지문이다 — 해시 목록과 그 서명으로 만든다.
// 나중에 다른 게임을 담은 런처로 같은 자리를 또 실행하면 값이 달라져 다시 설치하게 된다.
func sentinelValue() string {
	h := sha3.Sum256(append(append([]byte(nil), manifestBytes...), manifestSig...))
	return hex.EncodeToString(h[:])
}

func alreadyInstalled(destDir string) bool {
	data, err := os.ReadFile(sentinelPath(destDir))
	if err != nil {
		return false
	}
	return string(data) == sentinelValue()
}

func markInstalled(destDir string) {
	os.WriteFile(sentinelPath(destDir), []byte(sentinelValue()), 0o644)
}

func launchGame(destDir string) error {
	exePath := filepath.Join(destDir, "MIA.exe")
	cmd := exec.Command(exePath)
	cmd.Dir = destDir
	return cmd.Start()
}

// --- 복원 진행 ---

// runInstall 은 별도 goroutine 에서 돈다. restore() 의 실측 진행 상황을 창(메인 스레드)에
// WM_APP 메시지로 보낸다 — 창 핸들은 메인 스레드가 만들었으므로 갱신은 거기서 한다.
func runInstall() {
	defer func() {
		if r := recover(); r != nil {
			fail(fmt.Sprintf("설치 중 문제가 생겼습니다.\n%v", r))
		}
	}()
	err := restore(a.destDir, func(p Progress) {
		// SendMessage(동기) 를 쓴다 — 받는 쪽(메인 스레드) 처리가 끝날 때까지 이 호출이
		// 안 돌아오므로, p 를 가리키는 포인터가 그동안 그대로 살아 있다는 게 보장된다.
		// PostMessage(비동기)였다면 메시지가 처리되기 전에 이 스택 값이 사라질 수 있었다.
		send(a.hwnd, wmAppProgress, 0, uintptr(unsafe.Pointer(&p)))
	})
	if err != nil {
		fail(err.Error())
		return
	}
	pPostMessageW.Call(a.hwnd, wmAppDone, 0, 0)
}

func fail(text string) {
	send(a.hwnd, wmAppFail, 0, uintptr(unsafe.Pointer(&text)))
}

// onProgressUI 는 메인(UI) 스레드에서 실행된다.
func onProgressUI(p Progress) {
	a.lastProgress = p
	switch p.Stage {
	case StageVerifySignature:
		setText(a.status, "보존 기록 인증서를 확인하는 중…")
	case StageRestoring:
		setText(a.status, fmt.Sprintf("기록을 복원하는 중 — %d / %d", p.FilesDone, p.FilesTotal))
		if p.BytesTotal > 0 {
			setProgress(int(p.BytesDone * 1000 / p.BytesTotal))
		}
		eta := "계산 중…"
		if p.BytesPerSec > 1024 {
			remain := float64(p.BytesTotal-p.BytesDone) / p.BytesPerSec
			eta = fmt.Sprintf("%.0f초", remain)
		}
		setText(a.readout, fmt.Sprintf("%.1f MB / %.1f MB · %.1f MB/s · 남은 시간 %s",
			float64(p.BytesDone)/1e6, float64(p.BytesTotal)/1e6, p.BytesPerSec/1e6, eta))
		pushSpark(p.BytesPerSec / 1e6)
	case StageDone:
		setText(a.status, "무결성 검증 완료 — 실행 환경을 구축했습니다.")
		setProgress(1000)
	}
}

// onInstallDone 은 복원이 실제로 끝난 뒤(서명·모든 파일 해시 검증 통과) 불린다.
// 바로 게임을 띄우지 않고 "마침" 쪽을 보여준다 — 실제 설치 마법사처럼 사용자가
// 결과(실측 통계)를 보고 "마침"을 눌러야 시작한다. 설치가 끝난 건 사실이므로
// sentinel 은 여기서 바로 남긴다(마침을 안 누르고 창을 닫아도 다음 실행은 재설치하지 않는다).
func onInstallDone() {
	markInstalled(a.destDir)
	registerUninstall(a.destDir, a.lastProgress.BytesTotal) // 실패해도 조용히 넘어간다 — 게임은 그대로 시작한다
	elapsed := time.Since(a.installStart).Seconds()
	avgSpeed := 0.0
	if elapsed > 0 {
		avgSpeed = float64(a.lastProgress.BytesTotal) / elapsed / 1e6
	}
	setText(a.finishBody, fmt.Sprintf(
		"MIA 보존 기록이 성공적으로 복원되었습니다.\r\n\r\n"+
			"복원됨: %d개 기록 · %.1f MB · 평균 %.1f MB/s · %.1f초\r\n\r\n"+
			"\"마침\"을 누르면 바로 시작합니다.",
		a.lastProgress.FilesTotal, float64(a.lastProgress.BytesTotal)/1e6, avgSpeed, elapsed))
	showPage(pageFinish)
}

func onFinish() {
	if err := launchGame(a.destDir); err != nil {
		msgBoxError("복원은 끝났지만 게임을 바로 시작하지 못했습니다.\n" +
			"\"" + a.destDir + "\" 폴더에서 MIA.exe 를 직접 눌러 주세요.\n(" + err.Error() + ")")
	}
	pPostQuitMessage.Call(0)
}
