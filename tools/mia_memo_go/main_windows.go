//go:build windows

// MIA 메모장 — Win32 API 를 syscall 로 직접 부른다(Go 표준 패키지만 사용).
// 편지 본문은 고칠 수 없고 맨 아래 답장 칸만 쓸 수 있다.
package main

import (
	"os"
	"path/filepath"
	"runtime"
	"runtime/debug"
	"strconv"
	"strings"
	"syscall"
	"unicode/utf16"
	"unsafe"
)

var (
	user32   = syscall.NewLazyDLL("user32.dll")
	gdi32    = syscall.NewLazyDLL("gdi32.dll")
	kernel32 = syscall.NewLazyDLL("kernel32.dll")

	pRegisterClassExW   = user32.NewProc("RegisterClassExW")
	pCreateWindowExW    = user32.NewProc("CreateWindowExW")
	pDefWindowProcW     = user32.NewProc("DefWindowProcW")
	pCallWindowProcW    = user32.NewProc("CallWindowProcW")
	pSetWindowLongPtrW  = user32.NewProc("SetWindowLongPtrW")
	pGetMessageW        = user32.NewProc("GetMessageW")
	pTranslateMessage   = user32.NewProc("TranslateMessage")
	pDispatchMessageW   = user32.NewProc("DispatchMessageW")
	pPostQuitMessage    = user32.NewProc("PostQuitMessage")
	pSendMessageW       = user32.NewProc("SendMessageW")
	pMoveWindow         = user32.NewProc("MoveWindow")
	pSetWindowTextW     = user32.NewProc("SetWindowTextW")
	pGetWindowTextW     = user32.NewProc("GetWindowTextW")
	pGetWindowTextLenW  = user32.NewProc("GetWindowTextLengthW")
	pMessageBoxW        = user32.NewProc("MessageBoxW")
	pDestroyWindow      = user32.NewProc("DestroyWindow")
	pLoadCursorW        = user32.NewProc("LoadCursorW")
	pLoadIconW          = user32.NewProc("LoadIconW")
	pCreateMenu         = user32.NewProc("CreateMenu")
	pCreatePopupMenu    = user32.NewProc("CreatePopupMenu")
	pAppendMenuW        = user32.NewProc("AppendMenuW")
	pGetKeyState        = user32.NewProc("GetKeyState")
	pSetFocus           = user32.NewProc("SetFocus")
	pGetDC              = user32.NewProc("GetDC")
	pReleaseDC          = user32.NewProc("ReleaseDC")
	pSetProcessDPIAware = user32.NewProc("SetProcessDPIAware")
	pShowWindow         = user32.NewProc("ShowWindow")
	pUpdateWindow       = user32.NewProc("UpdateWindow")

	pGetSystemMetrics = user32.NewProc("GetSystemMetrics")
	pSelectObject     = gdi32.NewProc("SelectObject")
	pGetTextFaceW     = gdi32.NewProc("GetTextFaceW")
	pCreateFontW      = gdi32.NewProc("CreateFontW")
	pDeleteObject     = gdi32.NewProc("DeleteObject")
	pGetDeviceCaps    = gdi32.NewProc("GetDeviceCaps")
	pCreateSolidBrush = gdi32.NewProc("CreateSolidBrush")
	pSetBkColor       = gdi32.NewProc("SetBkColor")
	pSetTextColor     = gdi32.NewProc("SetTextColor")

	pGetModuleHandleW = kernel32.NewProc("GetModuleHandleW")
)

const (
	wsOverlappedWindow = 0x00CF0000
	wsChild            = 0x40000000
	wsVisible          = 0x10000000
	wsVScroll          = 0x00200000
	esMultiline        = 0x0004
	esAutoVScroll      = 0x0040
	esNoHideSel        = 0x0100
	esWantReturn       = 0x1000
	ssCenterImage      = 0x0200
	wsExClientEdge     = 0x00000200
	cwUseDefault       = 0x80000000

	wmDestroy        = 0x0002
	wmSize           = 0x0005
	wmSetFocus       = 0x0007
	wmClose          = 0x0010
	wmSetFont        = 0x0030
	wmKeyDown        = 0x0100
	wmKeyUp          = 0x0101
	wmChar           = 0x0102
	wmCommand        = 0x0111
	wmCtlColorStatic = 0x0138
	wmLButtonUp      = 0x0202
	wmCut            = 0x0300
	wmPaste          = 0x0302
	wmClear          = 0x0303
	wmImeStartComp   = 0x010D

	emGetSel       = 0x00B0
	emSetSel       = 0x00B1
	emScrollCaret  = 0x00B7
	emLineIndex    = 0x00BB
	emLineFromChar = 0x00C9
	emSetLimitText = 0x00C5
	emEmptyUndoBuf = 0x00CD
	enChange       = 0x0300

	vkBack    = 0x08
	vkControl = 0x11
	vkDelete  = 0x2E
	vkAdd     = 0x6B
	vkSub     = 0x6D
	vkOemPlus = 0xBB
	vkOemMin  = 0xBD

	mbOK          = 0x00
	mbYesNoCancel = 0x03
	mbIconError   = 0x10
	mbIconWarning = 0x30
	mbIconInfo    = 0x40
	idYes         = 6
	idNo          = 7

	mfString    = 0x0000
	mfPopup     = 0x0010
	mfSeparator = 0x0800

	idSave     = 101
	idExit     = 102
	idZoomIn   = 201
	idZoomOut  = 202
	idZoomZero = 203
)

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

type memo struct {
	info     *sealInfo // 둘만 아는 말로 잠긴 편지면 다시 저장할 때 필요
	path     string
	name     string
	body     string // \r\n 줄바꿈, 고칠 수 없는 부분
	bodyLen  int    // body 의 UTF-16 길이(편집 칸 위치 단위)
	saved    string // 마지막으로 저장된 답장
	note     string
	zoom     int
	dpi      int
	hwnd     uintptr
	edit     uintptr
	status   uintptr
	font     uintptr
	uiFont   uintptr
	statusBg uintptr
	oldProc  uintptr
}

func pickProc(names ...string) *syscall.LazyProc {
	for _, n := range names {
		p := user32.NewProc(n)
		if p.Find() == nil {
			return p
		}
	}
	return user32.NewProc(names[0])
}

var m memo

func init() { runtime.LockOSThread() }

func u16(s string) *uint16 { p, _ := syscall.UTF16PtrFromString(s); return p }

func send(h uintptr, msgID uint32, w, l uintptr) uintptr {
	r, _, _ := pSendMessageW.Call(h, uintptr(msgID), w, l)
	return r
}

func msgBox(text string, flags uintptr) int {
	r, _, _ := pMessageBoxW.Call(m.hwnd, uintptr(unsafe.Pointer(u16(text))), uintptr(unsafe.Pointer(u16("MIA 메모장"))), flags)
	return int(r)
}

func ctrlDown() bool {
	r, _, _ := pGetKeyState.Call(vkControl)
	return int16(r) < 0
}

// 편집 칸 글을 읽을 때 쓰는 버퍼는 하나만 두고 필요할 때만 키운다.
var textBuf []uint16

func editText() []uint16 {
	n, _, _ := pGetWindowTextLenW.Call(m.edit)
	if int(n)+1 > cap(textBuf) {
		textBuf = make([]uint16, int(n)+1+int(n)/2)
	}
	buf := textBuf[:n+1]
	got, _, _ := pGetWindowTextW.Call(m.edit, uintptr(unsafe.Pointer(&buf[0])), n+1)
	return buf[:got]
}

func replyText() string {
	t := editText()
	if len(t) <= m.bodyLen {
		return ""
	}
	return string(utf16.Decode(t[m.bodyLen:]))
}

// 바뀌었는지는 글이 바뀔 때(EN_CHANGE)와 저장할 때만 다시 계산한다.
var isDirty bool
var lastTitle, lastStatus string

// 답장을 문자열로 만들지 않고 UTF-16 그대로 비교한다.
var savedU16 []uint16

func updateDirty() {
	t := editText()
	var r []uint16
	if len(t) > m.bodyLen {
		r = t[m.bodyLen:]
	}
	isDirty = len(r) != len(savedU16)
	if !isDirty {
		for i := range r {
			if r[i] != savedU16[i] {
				isDirty = true
				break
			}
		}
	}
}

func setSaved(reply string) {
	m.saved = reply
	savedU16 = utf16.Encode([]rune(reply))
	isDirty = false
}

func dirty() bool { return isDirty }

func selection() (int, int) {
	var s, e uint32
	send(m.edit, emGetSel, uintptr(unsafe.Pointer(&s)), uintptr(unsafe.Pointer(&e)))
	return int(s), int(e)
}

func caretToEnd() {
	n := len(editText())
	send(m.edit, emSetSel, uintptr(n), uintptr(n))
	send(m.edit, emScrollCaret, 0, 0)
}

func setText(h uintptr, cache *string, text string) {
	if *cache != text {
		*cache = text
		pSetWindowTextW.Call(h, uintptr(unsafe.Pointer(u16(text))))
	}
}

func refresh() {
	star := ""
	if isDirty {
		star = "*"
	}
	setText(m.hwnd, &lastTitle, star+m.name+" - MIA 메모장")
	s, _ := selection()
	line := send(m.edit, emLineFromChar, uintptr(s), 0)
	start := send(m.edit, emLineIndex, line, 0)
	left := "   줄 " + strconv.Itoa(int(line)+1) + ", 열 " + strconv.Itoa(s-int(start)+1) + "        " + m.note
	if n := 40 - len([]rune(left)); n > 0 {
		left += strings.Repeat(" ", n)
	}
	seal := ""
	if m.info != nil {
		seal = "미아의 인장 확인됨      "
		if !m.info.sealed {
			seal = "인장이 맞지 않음      "
		}
		switch m.info.replySigned {
		case 1:
			seal += "언니의 서명 확인됨      "
		case -1:
			seal += "답장에 서명 없음      "
		}
	}
	setText(m.status, &lastStatus, left+seal+strconv.Itoa(m.zoom)+"%      MIA 서신 형식      S-07")
}

func scale(v int) int { return v * m.dpi / 96 }

// 한글 글꼴을 순서대로 찾는다. 설치되지 않은 글꼴이면 Windows 가 다른 글꼴을 주므로 이름을 확인한다.
var fontFaces = []string{"맑은 고딕", "Malgun Gothic", "굴림", "Gulim", "돋움", "Dotum", "Arial Unicode MS", "Segoe UI", "Tahoma"}
var fontFace string

func pickFace() string {
	if fontFace != "" {
		return fontFace
	}
	hdc, _, _ := pGetDC.Call(0)
	defer pReleaseDC.Call(0, hdc)
	var buf [64]uint16
	for _, face := range fontFaces {
		f, _, _ := pCreateFontW.Call(uintptr(uint32(0xFFFFFFF0)), 0, 0, 0, 400, 0, 0, 0, 1, 0, 0, 5, 0, uintptr(unsafe.Pointer(u16(face))))
		if f == 0 {
			continue
		}
		old, _, _ := pSelectObject.Call(hdc, f)
		n, _, _ := pGetTextFaceW.Call(hdc, uintptr(len(buf)), uintptr(unsafe.Pointer(&buf[0])))
		pSelectObject.Call(hdc, old)
		pDeleteObject.Call(f)
		if n > 0 && strings.EqualFold(syscall.UTF16ToString(buf[:]), face) {
			fontFace = face
			return face
		}
	}
	fontFace = "MS Shell Dlg"
	return fontFace
}

func makeFont(px int) uintptr {
	f, _, _ := pCreateFontW.Call(uintptr(uint32(int32(-px))), 0, 0, 0, 400, 0, 0, 0, 1, 0, 0, 5, 0,
		uintptr(unsafe.Pointer(u16(pickFace()))))
	return f
}

func applyZoom() {
	old := m.font
	m.font = makeFont(scale(16 * m.zoom / 100))
	send(m.edit, wmSetFont, m.font, 1)
	if old != 0 {
		pDeleteObject.Call(old)
	}
	refresh()
}

func zoom(step int) {
	if step == 0 {
		m.zoom = 100
	} else {
		m.zoom = imax(70, imin(250, m.zoom+step))
	}
	applyZoom()
}

func save() {
	if err := WriteLetter(m.path, joinLetter(m.body, replyText()), m.info, Stamp17()); err != nil {
		m.note = "저장하지 못했습니다."
		msgBox("저장하지 못했습니다.\n"+err.Error(), mbIconError)
	} else {
		setSaved(replyText())
		m.note = "저장됨"
		if m.info != nil && m.info.replySigned == 1 {
			m.note = "저장됨 · 서명함"
		}
		updateDirty()
		releaseMemory()
	}
	refresh()
}

// 닫아도 되면 true
func askClose() bool {
	if !dirty() {
		return true
	}
	switch msgBox(m.name+"의 변경 내용을 저장하시겠습니까?", mbYesNoCancel|mbIconWarning) {
	case idYes:
		save()
		return !isDirty
	case idNo:
		return true
	}
	return false
}

// 편집 칸: 본문을 고치려는 입력은 답장 칸으로 돌리거나 막는다.
func editProc(h, idp, w, l uintptr) uintptr {
	defer guard()
	id := uint32(idp)
	switch id {
	case wmKeyDown:
		if ctrlDown() {
			switch w {
			case 'S':
				save()
				return 0
			case 'W':
				send(m.hwnd, wmClose, 0, 0)
				return 0
			case vkOemPlus, vkAdd:
				zoom(10)
				return 0
			case vkOemMin, vkSub:
				zoom(-10)
				return 0
			case '0':
				zoom(0)
				return 0
			case 'X':
				if s, _ := selection(); s < m.bodyLen {
					return 0
				}
			case 'V':
				if s, _ := selection(); s < m.bodyLen {
					caretToEnd()
				}
			}
			break
		}
		s, e := selection()
		switch {
		case w >= 0x21 && w <= 0x28: // 방향키, Home/End, PgUp/PgDn
		case w == 0x10 || w == 0x11 || w == 0x12 || w == 0x14 || w == 0x1B || (w >= 0x70 && w <= 0x87):
		case w == vkBack:
			if s < m.bodyLen || (s == e && s == m.bodyLen) {
				caretToEnd()
				return 0
			}
		case w == vkDelete:
			if s < m.bodyLen {
				caretToEnd()
				return 0
			}
		default:
			if s < m.bodyLen || e < m.bodyLen {
				caretToEnd()
			}
		}
	case wmChar:
		s, e := selection()
		switch w {
		case 0x13, 0x17: // Ctrl+S, Ctrl+W 는 위에서 처리
			return 0
		case 0x03, 0x01: // 복사, 모두 선택
		case 0x08:
			if s < m.bodyLen || (s == e && s == m.bodyLen) {
				return 0
			}
		case 0x18: // 잘라내기
			if s < m.bodyLen {
				return 0
			}
		default:
			if s < m.bodyLen || e < m.bodyLen {
				caretToEnd()
			}
		}
	case wmImeStartComp:
		if s, _ := selection(); s < m.bodyLen {
			caretToEnd()
		}
	case wmPaste:
		if s, _ := selection(); s < m.bodyLen {
			caretToEnd()
		}
	case wmCut, wmClear:
		if s, _ := selection(); s < m.bodyLen {
			return 0
		}
	}
	r, _, _ := pCallWindowProcW.Call(m.oldProc, h, uintptr(id), w, l)
	if id == wmKeyUp || id == wmLButtonUp {
		refresh()
	}
	return r
}

func wndProc(h, idp, w, l uintptr) uintptr {
	defer guard()
	id := uint32(idp)
	switch id {
	case wmSize:
		cw, ch := int(l&0xFFFF), int((l>>16)&0xFFFF)
		sh := scale(28)
		pMoveWindow.Call(m.edit, 0, 0, uintptr(cw), uintptr(imax(0, ch-sh)), 1)
		pMoveWindow.Call(m.status, 0, uintptr(imax(0, ch-sh)), uintptr(cw), uintptr(sh), 1)
		return 0
	case wmSetFocus:
		pSetFocus.Call(m.edit)
		return 0
	case wmCommand:
		if l == m.edit && (w>>16)&0xFFFF == enChange {
			m.note = ""
			updateDirty()
			refresh()
			return 0
		}
		switch w & 0xFFFF {
		case idSave:
			save()
		case idExit:
			send(h, wmClose, 0, 0)
		case idZoomIn:
			zoom(10)
		case idZoomOut:
			zoom(-10)
		case idZoomZero:
			zoom(0)
		}
		return 0
	case wmTimer:
		if w == frontTimerID {
			frontTick(h)
			return 0
		}
	case wmCtlColorStatic:
		if l == m.status {
			pSetBkColor.Call(w, 0xF3F3F3)
			pSetTextColor.Call(w, 0x4A4A4A)
			return m.statusBg
		}
	case wmClose:
		if askClose() {
			pDestroyWindow.Call(h)
		}
		return 0
	case wmDestroy:
		// GDI 개체(글꼴, 붓)를 돌려준다
		for _, o := range []uintptr{m.font, m.uiFont, m.statusBg} {
			if o != 0 {
				pDeleteObject.Call(o)
			}
		}
		m.font, m.uiFont, m.statusBg = 0, 0, 0
		pPostQuitMessage.Call(0)
		return 0
	}
	r, _, _ := pDefWindowProcW.Call(h, uintptr(id), w, l)
	return r
}

func buildMenu() uintptr {
	bar, _, _ := pCreateMenu.Call()
	file, _, _ := pCreatePopupMenu.Call()
	pAppendMenuW.Call(file, mfString, idSave, uintptr(unsafe.Pointer(u16("저장(&S)\tCtrl+S"))))
	pAppendMenuW.Call(file, mfSeparator, 0, 0)
	pAppendMenuW.Call(file, mfString, idExit, uintptr(unsafe.Pointer(u16("끝내기(&X)\tCtrl+W"))))
	view, _, _ := pCreatePopupMenu.Call()
	pAppendMenuW.Call(view, mfString, idZoomIn, uintptr(unsafe.Pointer(u16("확대\tCtrl++"))))
	pAppendMenuW.Call(view, mfString, idZoomOut, uintptr(unsafe.Pointer(u16("축소\tCtrl+-"))))
	pAppendMenuW.Call(view, mfString, idZoomZero, uintptr(unsafe.Pointer(u16("기본 크기\tCtrl+0"))))
	pAppendMenuW.Call(bar, mfPopup, file, uintptr(unsafe.Pointer(u16("파일(&F)"))))
	pAppendMenuW.Call(bar, mfPopup, view, uintptr(unsafe.Pointer(u16("보기(&V)"))))
	return bar
}

// 문제가 생기면 조용히 꺼지지 않고, 무엇이 잘못됐는지 창과 기록 파일로 알려 준다.
func reportCrash(r interface{}) {
	text := "알 수 없는 오류"
	switch v := r.(type) {
	case error:
		text = v.Error()
	case string:
		text = v
	}
	logPath := filepath.Join(os.TempDir(), "MIA 메모장 오류.txt")
	os.WriteFile(logPath, append([]byte(text+"\r\n\r\n"), debug.Stack()...), 0o644)
	msgBox("MIA 메모장에 문제가 생겼습니다.\n\n"+text+"\n\n자세한 기록: "+logPath, mbIconError)
}

func guard() {
	if r := recover(); r != nil {
		reportCrash(r)
		os.Exit(1)
	}
}

func main() {
	defer guard()
	setupMemory()
	if runCLI(os.Args) {
		return
	}
	pSetProcessDPIAware.Call()
	hdc, _, _ := pGetDC.Call(0)
	dpi, _, _ := pGetDeviceCaps.Call(hdc, 90) // LOGPIXELSY
	pReleaseDC.Call(0, hdc)
	m.dpi = int(dpi)
	if m.dpi <= 0 {
		m.dpi = 96
	}
	m.zoom = 100

	// --web : 창 대신 브라우저로 연다 (창이 안 뜨는 컴퓨터용)
	// --repair : MIA 수리기사만 (「MIA 수리기사.bat」 — .mia 를 끌어다 놓아도 된다)
	web, repairOnly := false, false
	args := []string{os.Args[0]}
	for _, a := range os.Args[1:] {
		switch a {
		case "--web":
			web = true
		case "--repair":
			repairOnly = true
		default:
			args = append(args, a)
		}
	}
	if schoolMemo && (web || !schoolLetterArgs(args)) {
		msgBox("학교 배포판에서는 게임 저장 폴더의 편지만 열 수 있습니다.", mbIconWarning)
		os.Exit(2)
	}
	// 학교 배포판은 Zig 검증 도구로 배포 전체의 무결성을 한 번 더(독립적으로) 확인한다.
	// 검증 도구가 없거나·시간 초과·응답이 깨졌거나 하면 전부 거부로 본다 — 이 시점에는
	// 아직 어떤 편지도 읽거나 고치지 않았으므로, 거부돼도 잃는 파일이 없다.
	if schoolMemo {
		if err := verifyDeployment(); err != nil {
			msgBox(err.Error(), mbIconWarning)
			os.Exit(2)
		}
	}
	if repairOnly {
		p := findLetterForRepair(args)
		if p != "" {
			if err := verifyLetterFormat(p); err != nil {
				msgBox(err.Error(), mbIconWarning)
				os.Exit(2)
			}
		}
		runRepairUI(p)
		return
	}
	m.path = findLetter(args)
	if m.path == "" {
		m.path = findLetterForRepair(args) // 이름이 바뀐 편지·끊긴 저장본만 있으면 수리기사가 되돌린다
	}
	if m.path == "" {
		msgBox(letterName+notFoundText+"\n게임에서 엔딩을 보면 저장 폴더에 생깁니다.", mbIconWarning)
		return
	}
	if err := verifyLetterFormat(m.path); err != nil {
		msgBox(err.Error(), mbIconWarning)
		os.Exit(2)
	}
	m.name = filepath.Base(m.path)
	var text string
	var err error
	if !schoolMemo && web {
		// 브라우저 화면이 직접 말을 묻는다(안 열리면 수리기사가 같은 말로 살펴본다)
		var report string
		if text, m.path, report, err = prepareWeb(m.path); err != nil {
			msgBox(err.Error(), mbIconError)
			return
		}
		if report != "" {
			pMessageBoxW.Call(0, uintptr(unsafe.Pointer(u16(report))), uintptr(unsafe.Pointer(u16(repairTitle))), mbIconInfo)
		}
		if err := runWeb(m.path, text); err != nil {
			msgBox(err.Error(), mbIconError)
		}
		return
	}
	// 둘만 아는 말을 묻고 연다. 안 열리면(깨짐 · 이름이 바뀜 · 말은 맞는데 상함) MIA 수리기사가 살펴보고 고친다.
	var opened bool
	text, m.info, m.path, opened = openWithRepairman(m.path)
	if !opened {
		return
	}
	m.name = filepath.Base(m.path)
	var reply string
	m.body, reply = splitLetter(text)
	m.bodyLen = len(utf16.Encode([]rune(m.body)))
	setSaved(reply)

	inst, _, _ := pGetModuleHandleW.Call(0)
	cursor, _, _ := pLoadCursorW.Call(0, 32512)
	icon, _, _ := pLoadIconW.Call(0, 32512)
	cls := u16("MiaMemoWindow")
	wc := wndClassEx{
		lpfnWndProc:   syscall.NewCallback(wndProc),
		hInstance:     inst,
		hIcon:         icon,
		hIconSm:       icon,
		hCursor:       cursor,
		hbrBackground: 6, // COLOR_WINDOW + 1
		lpszClassName: cls,
	}
	wc.cbSize = uint32(unsafe.Sizeof(wc))
	if atom, _, _ := pRegisterClassExW.Call(uintptr(unsafe.Pointer(&wc))); atom == 0 {
		if schoolMemo {
			os.Exit(1)
		} else {
			runWeb(m.path, text) // 창을 못 만들면 브라우저로
		}
		return
	}

	// 작은 화면(1024×600 넷북 등)에서도 창이 화면을 넘지 않게
	sw, _, _ := pGetSystemMetrics.Call(0) // SM_CXSCREEN
	sh, _, _ := pGetSystemMetrics.Call(1) // SM_CYSCREEN
	ww, wh := scale(780), scale(580)
	if int(sw) > 0 {
		ww = imin(ww, int(sw)*9/10)
	}
	if int(sh) > 0 {
		wh = imin(wh, int(sh)*85/100)
	}
	m.hwnd, _, _ = pCreateWindowExW.Call(0, uintptr(unsafe.Pointer(cls)), uintptr(unsafe.Pointer(u16(m.name+" - MIA 메모장"))),
		wsOverlappedWindow, cwUseDefault, cwUseDefault, uintptr(ww), uintptr(wh), 0, buildMenu(), inst, 0)
	if m.hwnd == 0 {
		if schoolMemo {
			os.Exit(1)
		} else {
			runWeb(m.path, text) // 창을 못 만들면 브라우저로
		}
		return
	}

	m.edit, _, _ = pCreateWindowExW.Call(0, uintptr(unsafe.Pointer(u16("EDIT"))), 0,
		wsChild|wsVisible|wsVScroll|esMultiline|esAutoVScroll|esWantReturn|esNoHideSel,
		0, 0, 100, 100, m.hwnd, 0, inst, 0)
	m.status, _, _ = pCreateWindowExW.Call(0, uintptr(unsafe.Pointer(u16("STATIC"))), 0,
		wsChild|wsVisible|ssCenterImage, 0, 0, 100, 20, m.hwnd, 0, inst, 0)
	m.statusBg, _, _ = pCreateSolidBrush.Call(0xF3F3F3)
	m.uiFont = makeFont(scale(13))
	send(m.status, wmSetFont, m.uiFont, 1)

	send(m.edit, emSetLimitText, 0x7FFFFFFE, 0)
	pSetWindowTextW.Call(m.edit, uintptr(unsafe.Pointer(u16(m.body+reply))))
	send(m.edit, emEmptyUndoBuf, 0, 0)
	m.oldProc, _, _ = pSetWindowLongPtrW.Call(m.edit, ^uintptr(3), syscall.NewCallback(editProc)) // GWLP_WNDPROC = -4
	applyZoom()
	send(m.edit, emSetSel, 0, 0) // 처음엔 편지 맨 위부터 읽게
	refresh()

	text = ""
	releaseMemory() // 불러오기에 쓴 버퍼를 돌려준다
	pShowWindow.Call(m.hwnd, 1)
	pUpdateWindow.Call(m.hwnd)
	armFront(m.hwnd) // 게임이 꺼진 뒤 뜨므로 맨 앞으로 데려온다
	pSetFocus.Call(m.edit)

	var mm msg
	for {
		r, _, _ := pGetMessageW.Call(uintptr(unsafe.Pointer(&mm)), 0, 0, 0)
		if int32(r) <= 0 {
			break
		}
		if userTouched(mm.message) {
			stopFront(m.hwnd)
		}
		pTranslateMessage.Call(uintptr(unsafe.Pointer(&mm)))
		pDispatchMessageW.Call(uintptr(unsafe.Pointer(&mm)))
	}
}
