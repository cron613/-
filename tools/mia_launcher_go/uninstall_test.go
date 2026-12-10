//go:build windows

package main

import (
	"strings"
	"testing"

	"golang.org/x/sys/windows/registry"
)

// registerUninstall/unregisterUninstall 은 MessageBox 를 띄우지 않으므로(그건
// runUninstall 쪽) 실제 HKCU 레지스트리로 직접 시험할 수 있다 — 테스트가 끝나면
// 항상 지운다.
func TestRegisterUninstallWritesExpectedValues(t *testing.T) {
	defer unregisterUninstall()

	registerUninstall(`C:\시험\MIA`, 92_400_000)

	k, err := registry.OpenKey(registry.CURRENT_USER, uninstallKeyPath, registry.QUERY_VALUE)
	if err != nil {
		t.Fatalf("레지스트리 키를 못 열었다: %v", err)
	}
	defer k.Close()

	name, _, err := k.GetStringValue("DisplayName")
	if err != nil || name == "" {
		t.Fatalf("DisplayName 이 비어있다: %v %q", err, name)
	}
	uninstallString, _, err := k.GetStringValue("UninstallString")
	if err != nil {
		t.Fatal(err)
	}
	if !strings.Contains(uninstallString, "--uninstall") {
		t.Fatalf("UninstallString 이 이상하다: %q", uninstallString)
	}
	quietUninstallString, _, err := k.GetStringValue("QuietUninstallString")
	if err != nil {
		t.Fatal(err)
	}
	if !strings.Contains(quietUninstallString, "--uninstall") || !strings.Contains(quietUninstallString, "--silent") {
		t.Fatalf("QuietUninstallString 이 이상하다: %q", quietUninstallString)
	}
	loc, _, err := k.GetStringValue("InstallLocation")
	if err != nil || loc != `C:\시험\MIA` {
		t.Fatalf("InstallLocation 이 안 맞는다: %v %q", err, loc)
	}
	noModify, _, err := k.GetIntegerValue("NoModify")
	if err != nil || noModify != 1 {
		t.Fatalf("NoModify 가 1이 아니다: %v %v", err, noModify)
	}
	size, _, err := k.GetIntegerValue("EstimatedSize")
	if err != nil || size != 92_400_000/1024 {
		t.Fatalf("EstimatedSize 가 안 맞는다: %v %v", err, size)
	}
}

func TestUnregisterUninstallRemovesTheKey(t *testing.T) {
	registerUninstall(`C:\시험\MIA`, 0)
	unregisterUninstall()

	_, err := registry.OpenKey(registry.CURRENT_USER, uninstallKeyPath, registry.QUERY_VALUE)
	if err == nil {
		t.Fatal("키가 아직 남아 있다")
	}
}
