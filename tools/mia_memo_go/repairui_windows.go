//go:build windows

package main

// MIA 수리기사 — Windows 창.
//   메모장이 편지를 못 열면(깨짐 · 말이 안 맞음 · 이름이 바뀜) 수리기사가 같은 말로 살펴보고, 고치면 그대로 연다.
//   「MIA 수리기사.bat」(= MIA 메모장.exe --repair)로 따로 띄우면 진단·수리만 하고 보고한다.

import "unsafe"

func repairBox(r *RepairResult) {
	flags := uintptr(mbIconInfo)
	if !r.OK {
		flags = mbIconWarning
	}
	pMessageBoxW.Call(m.hwnd, uintptr(unsafe.Pointer(u16(r.Report()))), uintptr(unsafe.Pointer(u16(repairTitle))), flags)
}

// openWithRepairman 은 편지를 연다. 안 열리면 수리기사를 부른다. 돌려줌: 글, v3 정보, (고친 뒤의) 경로, 열렸나.
func openWithRepairman(path string) (string, *sealInfo, string, bool) {
	prompt := wordText
	if !isWordLocked(path) {
		if t, err := ReadText(path); err == nil {
			return t, nil, path, true
		}
		r := Repair(path, "", false) // 말 없이 고칠 수 있는 것(v1 · 이름 · 끊긴 저장 …)
		if r.OK {
			repairBox(r)
			return r.Text, r.Info, r.Path, true
		}
		if !r.NeedWord {
			repairBox(r)
			return "", nil, path, false
		}
		prompt = repairLine("need_word")
	}
	// 둘만 아는 말을 묻는다. 맞을 때까지(또는 닫을 때까지). 말은 맞는데 편지가 상했으면 수리기사가 고친다.
	for {
		word, ok := askWord(prompt)
		if !ok {
			return "", nil, path, false
		}
		if t, info, err := ReadLetter(path, word); err == nil {
			return t, info, path, true
		}
		r := Repair(path, word, false)
		if r.OK {
			repairBox(r)
			return r.Text, r.Info, r.Path, true
		}
		if r.WrongWord {
			prompt = wrongRetry
			continue
		}
		repairBox(r)
		return "", nil, path, false
	}
}

// runRepairUI: 따로 띄운 수리기사. 고치고 보고만 한다(메모장은 열지 않는다).
func runRepairUI(path string) {
	if path == "" {
		r := &RepairResult{}
		r.say("hello")
		r.say("not_found")
		repairBox(r)
		return
	}
	r := Repair(path, "", false)
	prompt := repairLine("need_word")
	for r.NeedWord || (r.WrongWord && !r.OK) {
		word, ok := askWord(prompt)
		if !ok {
			break
		}
		r = Repair(path, word, false)
		prompt = wrongRetry
	}
	repairBox(r)
}
