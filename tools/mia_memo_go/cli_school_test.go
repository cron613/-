//go:build mia_school

package main

import (
	"path/filepath"
	"testing"
)

func TestSchoolMemoArguments(t *testing.T) {
	appData := t.TempDir()
	t.Setenv("APPDATA", appData)
	gameLetter := filepath.Join(appData, "RenPy", "MIA-gamong", letterName)
	if !schoolLetterArgs([]string{"memo"}) || !schoolLetterArgs([]string{"memo", gameLetter}) {
		t.Fatal("the school memo must accept the game's own letter")
	}
	for _, args := range [][]string{
		{"memo", filepath.Join(appData, letterName)},
		{"memo", filepath.Join(filepath.Dir(gameLetter), "other.mia")},
		{"memo", "encode", "input.txt", "output.mia"},
		{"memo", "decode", gameLetter},
		{"memo", "reply", gameLetter, "reply"},
		{"memo", "repair", gameLetter},
	} {
		if runCLI(args) || schoolLetterArgs(args) {
			t.Errorf("school memo accepted arguments %q", args)
		}
	}
}
