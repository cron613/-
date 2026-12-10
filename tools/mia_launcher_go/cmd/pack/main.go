// pack 은 Windows 배포 폴더 하나를 MIA 런처에 담을 묶음으로 만든다.
//   1. 폴더의 모든 파일을 SHA3-512 로 해시해 "해시 목록"(manifest.json) 을 만든다.
//   2. 그 해시 목록을 SLH-DSA-SHAKE-256s 비밀키로 서명한다(signing_key.bin, git 밖에만 있음).
//   3. 폴더 전체를 tar 로 묶고 Zstandard(레벨 19 급 "best") 로 압축한다(game.tar.zst).
// 런처(main_windows.go)는 공개키로 해시 목록의 서명을 확인한 뒤, 하나씩 풀면서
// 그 파일의 SHA3-512 가 목록과 맞는지 본다 — 서명도 해시도 가짜로 "되는 척"하지 않는다.
//
// 사용법: go run ./cmd/pack <배포_폴더> <signing_key.bin 경로>
package main

import (
	"archive/tar"
	"crypto/sha3"
	"encoding/hex"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"sort"
	"strings"

	"github.com/klauspost/compress/zstd"
	"mia/launcher/manifest"
	"mia/launcher/slhshake"
)

func main() {
	if len(os.Args) != 3 {
		fmt.Fprintln(os.Stderr, "usage: pack <배포_폴더> <signing_key.bin>")
		os.Exit(2)
	}
	srcDir, keyPath := os.Args[1], os.Args[2]

	sk, err := os.ReadFile(keyPath)
	must(err)
	if len(sk) != slhshake.SKBytes {
		fmt.Fprintf(os.Stderr, "비밀키 길이가 이상합니다: %d바이트(기대값 %d)\n", len(sk), slhshake.SKBytes)
		os.Exit(1)
	}

	var files []string
	must(filepath.Walk(srcDir, func(p string, info os.FileInfo, err error) error {
		if err != nil {
			return err
		}
		if !info.IsDir() {
			files = append(files, p)
		}
		return nil
	}))
	sort.Strings(files)

	fmt.Printf("파일 %d개 해시하는 중...\n", len(files))
	m := manifest.Manifest{}
	for _, p := range files {
		rel, err := filepath.Rel(srcDir, p)
		must(err)
		rel = strings.ReplaceAll(rel, "\\", "/")
		f, err := os.Open(p)
		must(err)
		h := sha3.New512()
		n, err := io.Copy(h, f)
		f.Close()
		must(err)
		m.Files = append(m.Files, manifest.Entry{
			Path: rel, Size: n, SHA3: hex.EncodeToString(h.Sum(nil)),
		})
	}

	manifestBytes, err := manifest.Marshal(m)
	must(err)
	must(os.WriteFile("manifest.json", manifestBytes, 0o644))

	fmt.Println("해시 목록에 서명하는 중 (SLH-DSA-SHAKE-256s)...")
	sig := slhshake.Sign(manifestBytes, sk, manifest.Context)
	must(os.WriteFile("manifest.sig", sig, 0o644))

	fmt.Println("tar + zstd(best) 로 묶는 중...")
	out, err := os.Create("game.tar.zst")
	must(err)
	defer out.Close()
	zw, err := zstd.NewWriter(out, zstd.WithEncoderLevel(zstd.EncoderLevelFromZstd(19)))
	must(err)
	tw := tar.NewWriter(zw)
	var totalRaw int64
	for _, p := range files {
		rel, _ := filepath.Rel(srcDir, p)
		rel = strings.ReplaceAll(rel, "\\", "/")
		info, err := os.Stat(p)
		must(err)
		hdr, err := tar.FileInfoHeader(info, "")
		must(err)
		hdr.Name = rel
		must(tw.WriteHeader(hdr))
		f, err := os.Open(p)
		must(err)
		n, err := io.Copy(tw, f)
		f.Close()
		must(err)
		totalRaw += n
	}
	must(tw.Close())
	must(zw.Close())

	stat, _ := os.Stat("game.tar.zst")
	fmt.Printf("완료: 원본 %d바이트 -> 압축 %d바이트 (%.1f%%)\n", totalRaw, stat.Size(),
		100*float64(stat.Size())/float64(totalRaw))
	fmt.Println("manifest.json, manifest.sig, game.tar.zst 를 만들었습니다.")
}

func must(err error) {
	if err != nil {
		fmt.Fprintln(os.Stderr, "오류:", err)
		os.Exit(1)
	}
}
