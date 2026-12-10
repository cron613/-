package main

import (
	"archive/tar"
	"bytes"
	"crypto/rand"
	"crypto/sha3"
	"encoding/hex"
	"os"
	"path/filepath"
	"testing"

	"github.com/klauspost/compress/zstd"
	"mia/launcher/manifest"
	"mia/launcher/slhshake"
)

// buildFixture 는 작은 가짜 설치 묶음(tar+zstd, 해시 목록, 서명, 공개키)을 만든다 —
// 실제 36MB 짜리 임베드 데이터 없이도 서명·무결성 검증 경로를 빠르게 시험하려고.
func buildFixture(t *testing.T, files map[string]string) (archive, manifestJSON, sig, pk []byte) {
	t.Helper()
	var tarBuf bytes.Buffer
	tw := tar.NewWriter(&tarBuf)
	var m manifest.Manifest
	for name, content := range files {
		hdr := &tar.Header{Name: name, Mode: 0o644, Size: int64(len(content))}
		if err := tw.WriteHeader(hdr); err != nil {
			t.Fatal(err)
		}
		if _, err := tw.Write([]byte(content)); err != nil {
			t.Fatal(err)
		}
		h := sha3.Sum512([]byte(content))
		m.Files = append(m.Files, manifest.Entry{Path: name, Size: int64(len(content)), SHA3: hex.EncodeToString(h[:])})
	}
	if err := tw.Close(); err != nil {
		t.Fatal(err)
	}

	var zBuf bytes.Buffer
	zw, err := zstd.NewWriter(&zBuf)
	if err != nil {
		t.Fatal(err)
	}
	zw.Write(tarBuf.Bytes())
	zw.Close()

	manifestJSON, err = manifest.Marshal(m)
	if err != nil {
		t.Fatal(err)
	}

	skSeed, skPRF, pkSeed := make([]byte, slhshake.N), make([]byte, slhshake.N), make([]byte, slhshake.N)
	for _, b := range [][]byte{skSeed, skPRF, pkSeed} {
		rand.Read(b)
	}
	sk, pk := slhshake.Keypair(skSeed, skPRF, pkSeed)
	sig = slhshake.Sign(manifestJSON, sk, manifest.Context)
	return zBuf.Bytes(), manifestJSON, sig, pk
}

func TestRestoreArchiveHappyPath(t *testing.T) {
	archive, man, sig, pk := buildFixture(t, map[string]string{
		"MIA.exe":     "fake exe bytes",
		"game/a.rpy":  "label start:\n    return",
		"읽어주세요.txt": "안내문",
	})
	dir := t.TempDir()
	var lastProgress Progress
	calls := 0
	err := restoreArchive(archive, man, sig, pk, dir, func(p Progress) {
		calls++
		lastProgress = p
	})
	if err != nil {
		t.Fatal(err)
	}
	if calls == 0 {
		t.Fatal("progress callback never called")
	}
	if lastProgress.Stage != StageDone || lastProgress.BytesDone != lastProgress.BytesTotal {
		t.Fatalf("didn't report completion: %+v", lastProgress)
	}
	for name, want := range map[string]string{
		"MIA.exe":    "fake exe bytes",
		"game/a.rpy": "label start:\n    return",
	} {
		got, err := os.ReadFile(filepath.Join(dir, name))
		if err != nil {
			t.Fatal(err)
		}
		if string(got) != want {
			t.Fatalf("%s: got %q want %q", name, got, want)
		}
	}
}

func TestRestoreArchiveRejectsBadSignature(t *testing.T) {
	archive, man, sig, pk := buildFixture(t, map[string]string{"a.txt": "hello"})
	sig[0] ^= 1 // 서명 변조
	err := restoreArchive(archive, man, sig, pk, t.TempDir(), nil)
	if err != ErrBadSignature {
		t.Fatalf("got %v, want ErrBadSignature", err)
	}
}

func TestRestoreArchiveRejectsTamperedManifest(t *testing.T) {
	archive, man, sig, pk := buildFixture(t, map[string]string{"a.txt": "hello"})
	tampered := append([]byte(nil), man...)
	tampered[len(tampered)-5] ^= 1 // 해시 목록 자체를 건드림(서명이 지키는 바로 그것)
	err := restoreArchive(archive, tampered, sig, pk, t.TempDir(), nil)
	if err != ErrBadSignature {
		t.Fatalf("got %v, want ErrBadSignature", err)
	}
}

// 서명은 맞는데, 압축 안의 실제 파일 내용이 해시 목록과 다른 경우(예: 압축 파일만 따로
// 손상됨) — "청크 단위 인증"이 실제로 걸려야 한다.
func TestRestoreArchiveRejectsFileNotMatchingManifestHash(t *testing.T) {
	files := map[string]string{"a.txt": "original content"}
	archive, man, sig, pk := buildFixture(t, files)

	// 서명은 "original content" 에 대한 것으로 그대로 두고, tar 안의 실제 바이트만 바꾼
	// 새 압축을 만든다 — manifest/sig 는 원래 것을 쓴다.
	var tarBuf bytes.Buffer
	tw := tar.NewWriter(&tarBuf)
	tw.WriteHeader(&tar.Header{Name: "a.txt", Mode: 0o644, Size: int64(len("tampered content!"))})
	tw.Write([]byte("tampered content!"))
	tw.Close()
	var zBuf bytes.Buffer
	zw, _ := zstd.NewWriter(&zBuf)
	zw.Write(tarBuf.Bytes())
	zw.Close()

	err := restoreArchive(zBuf.Bytes(), man, sig, pk, t.TempDir(), nil)
	if err == nil {
		t.Fatal("expected an integrity error, got nil")
	}
	_ = archive // (원래 압축은 이 시험에서 안 씀 — 변조된 쪽을 검사)
}

func TestRestoreArchiveRejectsPathEscape(t *testing.T) {
	var tarBuf bytes.Buffer
	tw := tar.NewWriter(&tarBuf)
	content := "pwned"
	tw.WriteHeader(&tar.Header{Name: "../../evil.txt", Mode: 0o644, Size: int64(len(content))})
	tw.Write([]byte(content))
	tw.Close()
	var zBuf bytes.Buffer
	zw, _ := zstd.NewWriter(&zBuf)
	zw.Write(tarBuf.Bytes())
	zw.Close()

	h := sha3.Sum512([]byte(content))
	m := manifest.Manifest{Files: []manifest.Entry{{Path: "../../evil.txt", Size: int64(len(content)), SHA3: hex.EncodeToString(h[:])}}}
	manifestJSON, _ := manifest.Marshal(m)

	skSeed, skPRF, pkSeed := make([]byte, slhshake.N), make([]byte, slhshake.N), make([]byte, slhshake.N)
	for _, b := range [][]byte{skSeed, skPRF, pkSeed} {
		rand.Read(b)
	}
	sk, pk := slhshake.Keypair(skSeed, skPRF, pkSeed)
	sig := slhshake.Sign(manifestJSON, sk, manifest.Context)

	dir := t.TempDir()
	err := restoreArchive(zBuf.Bytes(), manifestJSON, sig, pk, dir, nil)
	if err != errPathEscape {
		t.Fatalf("got %v, want errPathEscape", err)
	}
	if _, statErr := os.Stat(filepath.Join(filepath.Dir(filepath.Dir(dir)), "evil.txt")); statErr == nil {
		t.Fatal("path-escape file landed outside the destination directory")
	}
}

// 실제로 내장된(go:embed) 진짜 게임 묶음이 끝까지 복원되는지 — 느리므로 -short 로 건너뛸 수 있다.
func TestRestoreRealEmbeddedArchive(t *testing.T) {
	if testing.Short() {
		t.Skip("-short: 진짜 임베드 묶음 복원 건너뜀")
	}
	dir := t.TempDir()
	var done int64
	err := restore(dir, func(p Progress) { done = p.BytesDone })
	if err != nil {
		t.Fatal(err)
	}
	if done == 0 {
		t.Fatal("복원된 바이트가 0")
	}
	for _, want := range []string{"MIA.exe", "읽어주세요.txt", "LICENSE"} {
		if _, err := os.Stat(filepath.Join(dir, want)); err != nil {
			t.Fatalf("%s 가 없음: %v", want, err)
		}
	}
}
