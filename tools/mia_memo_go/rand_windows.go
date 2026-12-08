//go:build windows

package main

import (
	"syscall"
	"unsafe"
)

var pRtlGenRandom = syscall.NewLazyDLL("advapi32.dll").NewProc("SystemFunction036")

func randOS(b []byte) bool {
	if len(b) == 0 || pRtlGenRandom.Find() != nil {
		return false
	}
	r, _, _ := pRtlGenRandom.Call(uintptr(unsafe.Pointer(&b[0])), uintptr(len(b)))
	return r != 0
}
