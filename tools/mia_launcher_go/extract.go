package main

// 게임 전체(MIA_축제_Windows만.zip)를 실행 파일 안에 그대로 넣어 두고(go:embed),
// 실행할 때 옆 폴더에 푼다. 네트워크 접속은 전혀 없다 — 그래서 화면 문구도
// "다운로드"가 아니라 "설치"/"푸는 중"으로 둔다(실제로 하는 일과 다른 말을 하지 않는다).
//
// 진행률은 실제로 푼 바이트 수 / 압축 풀린 전체 바이트 수로 계산한다(꾸며낸 숫자가 아니다).

import (
	"archive/zip"
	"bytes"
	_ "embed"
	"errors"
	"io"
	"os"
	"path/filepath"
	"strings"
)

//go:embed game.zip
var gameZip []byte

var errZipSlip = errors.New("압축 파일 안의 경로가 이상합니다")

// extractZip 은 data(zip 바이트)를 destDir 에 푼다. progress(done, total) 는
// 지금까지 쓴 바이트 수와 압축 풀린 전체 바이트 수로, 실제 진행 상황 그대로를 알린다.
func extractZip(data []byte, destDir string, progress func(done, total int64)) error {
	r, err := zip.NewReader(bytes.NewReader(data), int64(len(data)))
	if err != nil {
		return err
	}

	strip := commonTopDir(r.File)

	var total, done int64
	for _, f := range r.File {
		total += int64(f.UncompressedSize64)
	}
	if progress != nil {
		progress(0, total)
	}

	destAbs, err := filepath.Abs(destDir)
	if err != nil {
		return err
	}

	for _, f := range r.File {
		name := f.Name
		if strip != "" {
			rest := strings.TrimPrefix(strings.ReplaceAll(name, "\\", "/"), strip+"/")
			if rest == "" {
				continue // 그 폴더 자체를 가리키는 항목 — 만들 것이 없다
			}
			name = rest
		}
		target, err := safeJoin(destAbs, name)
		if err != nil {
			return err
		}
		if f.FileInfo().IsDir() {
			if err := os.MkdirAll(target, 0o755); err != nil {
				return err
			}
			continue
		}
		if err := os.MkdirAll(filepath.Dir(target), 0o755); err != nil {
			return err
		}
		if err := extractOne(f, target, &done, total, progress); err != nil {
			return err
		}
	}
	if progress != nil {
		progress(total, total) // 끝까지: 마지막 조각이 0바이트였어도 100%를 분명히 알린다
	}
	return nil
}

func extractOne(f *zip.File, target string, done *int64, total int64, progress func(done, total int64)) error {
	src, err := f.Open()
	if err != nil {
		return err
	}
	defer src.Close()

	mode := f.Mode()
	if mode == 0 {
		mode = 0o644
	}
	dst, err := os.OpenFile(target, os.O_WRONLY|os.O_CREATE|os.O_TRUNC, mode.Perm()|0o200)
	if err != nil {
		return err
	}
	defer dst.Close()

	buf := make([]byte, 256*1024)
	for {
		n, rerr := src.Read(buf)
		if n > 0 {
			if _, werr := dst.Write(buf[:n]); werr != nil {
				return werr
			}
			*done += int64(n)
			if progress != nil {
				progress(*done, total)
			}
		}
		if rerr == io.EOF {
			break
		}
		if rerr != nil {
			return rerr
		}
	}
	return nil
}

// commonTopDir 은 압축 안의 모든 항목이 같은 폴더 하나(예: "MIA-3.44-win/") 안에
// 들어 있으면 그 이름을, 아니면 ""을 돌려준다. Ren'Py 배포판은 늘 이렇게 판 이름
// 폴더로 한 겹 감싸는데, 그 겹은 실행 파일을 둔 자리에서는 필요 없다.
func commonTopDir(files []*zip.File) string {
	var top string
	seen := false
	for _, f := range files {
		name := strings.ReplaceAll(f.Name, "\\", "/")
		name = strings.TrimSuffix(name, "/")
		if name == "" {
			continue
		}
		first, _, _ := strings.Cut(name, "/")
		if !seen {
			top, seen = first, true
		} else if first != top {
			return ""
		}
	}
	return top
}

// safeJoin 은 base 밖으로 나가는 경로(zip slip)를 막는다.
func safeJoin(base, name string) (string, error) {
	name = strings.ReplaceAll(name, "\\", "/")
	clean := filepath.Join(base, filepath.FromSlash(name))
	if clean != base && !strings.HasPrefix(clean, base+string(os.PathSeparator)) {
		return "", errZipSlip
	}
	return clean, nil
}
