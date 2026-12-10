package main

import (
	"archive/zip"
	"bytes"
	"os"
	"path/filepath"
	"testing"
)

func buildTestZip(t *testing.T, files map[string]string) []byte {
	var buf bytes.Buffer
	w := zip.NewWriter(&buf)
	for name, content := range files {
		f, err := w.Create(name)
		if err != nil {
			t.Fatal(err)
		}
		if _, err := f.Write([]byte(content)); err != nil {
			t.Fatal(err)
		}
	}
	if err := w.Close(); err != nil {
		t.Fatal(err)
	}
	return buf.Bytes()
}

func TestExtractZipWritesAllFilesAndReportsFinalProgress(t *testing.T) {
	data := buildTestZip(t, map[string]string{
		"a.txt":        "hello",
		"sub/b.txt":    "world, a bit longer",
		"sub/deep/c.txt": "x",
	})
	dir := t.TempDir()
	var lastDone, lastTotal int64
	calls := 0
	err := extractZip(data, dir, func(done, total int64) {
		calls++
		lastDone, lastTotal = done, total
		if done > total {
			t.Fatalf("done(%d) > total(%d)", done, total)
		}
	})
	if err != nil {
		t.Fatal(err)
	}
	if calls == 0 {
		t.Fatal("progress callback never called")
	}
	if lastDone != lastTotal {
		t.Fatalf("extraction didn't finish at 100%%: %d/%d", lastDone, lastTotal)
	}

	for name, want := range map[string]string{
		"a.txt":          "hello",
		"sub/b.txt":       "world, a bit longer",
		"sub/deep/c.txt":  "x",
	} {
		got, err := os.ReadFile(filepath.Join(dir, name))
		if err != nil {
			t.Fatalf("%s: %v", name, err)
		}
		if string(got) != want {
			t.Fatalf("%s: got %q want %q", name, got, want)
		}
	}
}

// 디렉터리 항목(이름 끝에 /, 내용 없음)이 맨 앞에 와도 감싼 폴더를 제대로 벗겨내는지.
// 실제 Ren'Py 배포판 zip 이 꼭 이 모양이다: "MIA-x.xx-win/" 디렉터리 항목이 먼저 나온다.
func TestCommonTopDirIgnoresLeadingDirEntry(t *testing.T) {
	var buf bytes.Buffer
	w := zip.NewWriter(&buf)
	if _, err := w.Create("MIA-3.44-win/"); err != nil {
		t.Fatal(err)
	}
	f, err := w.Create("MIA-3.44-win/MIA.exe")
	if err != nil {
		t.Fatal(err)
	}
	f.Write([]byte("exe"))
	if err := w.Close(); err != nil {
		t.Fatal(err)
	}
	dir := t.TempDir()
	if err := extractZip(buf.Bytes(), dir, nil); err != nil {
		t.Fatal(err)
	}
	if _, err := os.Stat(filepath.Join(dir, "MIA.exe")); err != nil {
		t.Fatalf("감싼 폴더가 안 벗겨짐: %v", err)
	}
}

func TestExtractZipRejectsZipSlip(t *testing.T) {
	data := buildTestZip(t, map[string]string{
		"../../evil.txt": "pwned",
	})
	dir := t.TempDir()
	err := extractZip(data, dir, nil)
	if err != errZipSlip {
		t.Fatalf("expected errZipSlip, got %v", err)
	}
	if _, statErr := os.Stat(filepath.Join(filepath.Dir(filepath.Dir(dir)), "evil.txt")); statErr == nil {
		t.Fatal("zip-slip file escaped the destination directory")
	}
}

// 실제로 내장된 게임 아카이브(game.zip)가 끝까지 풀리고, 알려진 파일들이 나오는지.
// 느리면(큰 파일) 짧게 건너뛸 수 있게 -short 지원.
func TestEmbeddedGameZipExtractsCompletely(t *testing.T) {
	if testing.Short() {
		t.Skip("-short: 큰 임베드 아카이브 풀기 건너뜀")
	}
	dir := t.TempDir()
	var last int64
	err := extractZip(gameZip, dir, func(done, total int64) { last = done })
	if err != nil {
		t.Fatal(err)
	}
	if last == 0 {
		t.Fatal("풀린 바이트가 0 — 압축 파일이 비어 있는 것 같다")
	}
	for _, want := range []string{"MIA.exe", "읽어주세요.txt", "LICENSE"} {
		if _, err := os.Stat(filepath.Join(dir, want)); err != nil {
			t.Fatalf("%s 가 없음: %v", want, err)
		}
	}
	if _, err := os.Stat(filepath.Join(dir, "MIA 메모장")); err == nil {
		t.Fatal("Windows 전용 꾸러미인데 Linux 메모장이 들어있음")
	}
}
