//go:build !windows

package main

import (
	"io"
	"os"
)

func randOS(b []byte) bool {
	f, err := os.Open("/dev/urandom")
	if err != nil {
		return false
	}
	defer f.Close()
	_, err = io.ReadFull(f, b)
	return err == nil
}
