//go:build windows

// 윈도우 "설정 > 앱"에 MIA 가 보통 설치된 프로그램처럼 나타나게 한다 — 레지스트리
// 등록은 HKEY_CURRENT_USER 아래라 관리자 권한이 필요 없다. 거기서 "제거"를 누르면
// Windows 가 "launcher.exe --uninstall" 을 실행한다.
//
// 제거는 OS 수준 동작이라 설치 마법사의 MIA 말투를 쓰지 않는다 — 보통 프로그램을
// 지울 때 보는 것과 같은 평범한 확인/완료 대화상자만 보여준다.
package main

import (
	"fmt"
	"os"
	"path/filepath"
	"unsafe"

	"golang.org/x/sys/windows/registry"
)

const uninstallKeyPath = `Software\Microsoft\Windows\CurrentVersion\Uninstall\MIA_가몽`

// registerUninstall 은 최초 설치가 끝난 뒤 한 번 불린다. 등록에 실패해도(레지스트리를
// 못 쓰는 환경 등) 게임 실행에는 지장이 없으므로 조용히 넘어간다.
func registerUninstall(destDir string, installedBytes int64) {
	exe, err := os.Executable()
	if err != nil {
		return
	}
	k, _, err := registry.CreateKey(registry.CURRENT_USER, uninstallKeyPath, registry.WRITE)
	if err != nil {
		return
	}
	defer k.Close()
	k.SetStringValue("DisplayName", "MIA — 嘉夢(가몽)")
	k.SetStringValue("UninstallString", fmt.Sprintf(`"%s" --uninstall`, exe))
	k.SetStringValue("QuietUninstallString", fmt.Sprintf(`"%s" --uninstall --silent`, exe))
	k.SetStringValue("DisplayIcon", exe)
	k.SetStringValue("InstallLocation", destDir)
	k.SetStringValue("Publisher", "cron613")
	k.SetDWordValue("NoModify", 1)
	k.SetDWordValue("NoRepair", 1)
	if installedBytes > 0 {
		k.SetDWordValue("EstimatedSize", uint32(installedBytes/1024)) // KB 단위(윈도우 관례)
	}
}

func unregisterUninstall() {
	registry.DeleteKey(registry.CURRENT_USER, uninstallKeyPath)
}

// runUninstall 은 "launcher.exe --uninstall[ --silent]" 로 실행됐을 때 돈다 —
// 설치 마법사 창은 전혀 띄우지 않는다. silent 면 확인·완료 대화상자를 건너뛴다
// (레지스트리의 QuietUninstallString, 자동/무인 제거용). 실패했을 때의 오류
// 창은 silent 에서도 보여준다 — 달리 알릴 방법(로그 파일 등)이 없어서, 조용히
// 삼키면 사용자가 왜 폴더가 안 지워졌는지 알 길이 없어진다.
func runUninstall(silent bool) {
	exe, err := os.Executable()
	if err != nil {
		exe, _ = filepath.Abs(os.Args[0])
	}
	destDir := filepath.Join(filepath.Dir(exe), "MIA")

	if !silent {
		r, _, _ := pMessageBoxW.Call(0,
			uintptr(unsafe.Pointer(u16("\"MIA — 嘉夢(가몽)\"을 제거하시겠습니까?\n\""+destDir+"\" 폴더가 지워집니다."))),
			uintptr(unsafe.Pointer(u16("MIA 제거"))),
			mbYesNo|mbIconQuestion)
		if r != idYes {
			return
		}
	}

	unregisterUninstall()
	if err := os.RemoveAll(destDir); err != nil {
		pMessageBoxW.Call(0,
			uintptr(unsafe.Pointer(u16("일부 파일을 지우지 못했습니다(다른 프로그램이 쓰고 있을 수 있습니다).\n\""+destDir+"\" 폴더를 직접 지워 주세요.\n("+err.Error()+")"))),
			uintptr(unsafe.Pointer(u16("MIA 제거"))), mbIconError)
		return
	}
	if !silent {
		pMessageBoxW.Call(0,
			uintptr(unsafe.Pointer(u16("제거를 마쳤습니다."))),
			uintptr(unsafe.Pointer(u16("MIA 제거"))), mbIconInfo)
	}
}
