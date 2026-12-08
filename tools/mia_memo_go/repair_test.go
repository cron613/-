package main

import (
	"bytes"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

// 파이썬(mia_letter.py)이 만든 견본 편지를 다른 프로그램·사람·디스크가 내는 상처로 망가뜨린 뒤 수리기사에게 맡긴다.
// 고친 편지는 원래 견본과 바이트까지 같아야 한다 → 게임(파이썬)도 그대로 읽는다.

const vecWord = "계란말이"

func vector(t *testing.T, name string) []byte {
	b, err := os.ReadFile(filepath.Join("..", "..", "tests", "letter_vectors", name))
	if err != nil {
		t.Skip("견본 없음:", err)
	}
	return b
}

// place 는 임시 폴더에 「언니에게.mia」를 data 로 만든다.
func place(t *testing.T, data []byte) (dir, path string) {
	dir = t.TempDir()
	path = filepath.Join(dir, letterName)
	if data != nil {
		if err := os.WriteFile(path, data, 0o644); err != nil {
			t.Fatal(err)
		}
	}
	return
}

func hasLine(r *RepairResult, code string) bool {
	want := strings.SplitN(repairLines[code], "%s", 2)[0]
	for _, l := range r.Lines {
		if strings.HasPrefix(l, want) {
			return true
		}
	}
	return false
}

func keptCopies(dir, kind string) []string {
	m, _ := filepath.Glob(filepath.Join(dir, letterName+"."+kind+"-*"))
	return m
}

var wounds = map[string]func([]byte) []byte{
	"BOM":     func(b []byte) []byte { return append([]byte{0xEF, 0xBB, 0xBF}, b...) },
	"CRLF":    lfToCRLF, // Windows 메모장처럼: 혼자 있는 LF 만 CRLF 로(원래 CR LF 는 그대로)
	"끝에 빈 줄":  func(b []byte) []byte { return append(append([]byte(nil), b...), '\r', '\n') },
	"끝에 ^Z":   func(b []byte) []byte { return append(append([]byte(nil), b...), 0x1A) },
	"latin-1": func(b []byte) []byte { return latin1ToUTF8(b) },
	"cp1252":  func(b []byte) []byte { return cp1252ToUTF8(b) },
	"머리글자 긁힘": func(b []byte) []byte { c := append([]byte(nil), b...); copy(c, "XXXX"); return c },
	"판 번호 긁힘": func(b []byte) []byte { c := append([]byte(nil), b...); c[4], c[5] = 0, 0; return c },
	"BOM+CRLF+빈 줄": func(b []byte) []byte {
		return append(append([]byte{0xEF, 0xBB, 0xBF}, lfToCRLF(b)...), '\n')
	},
}

// DecodeWordOrText: 견본을 판에 맞게 연다(v3 은 말로, v1 은 그대로)
func DecodeWordOrText(b []byte, word string) (string, *sealInfo, error) {
	if len(b) > 4 && b[4] == 3 {
		return DecodeWord(append([]byte(nil), b...), word)
	}
	t, err := Decode(append([]byte(nil), b...))
	return t, nil, err
}

func lfToCRLF(b []byte) []byte {
	var out []byte
	for i, c := range b {
		if c == '\n' && (i == 0 || b[i-1] != '\r') {
			out = append(out, '\r')
		}
		out = append(out, c)
	}
	return out
}

func latin1ToUTF8(b []byte) []byte {
	var out []byte
	for _, c := range b {
		out = append(out, string(rune(c))...)
	}
	return out
}

func cp1252ToUTF8(b []byte) []byte {
	fwd := map[byte]rune{}
	for r, c := range cp1252Back {
		fwd[c] = r
	}
	var out []byte
	for _, c := range b {
		if r, ok := fwd[c]; ok {
			out = append(out, string(r)...)
		} else {
			out = append(out, string(rune(c))...)
		}
	}
	return out
}

func TestRepairHealthyLetterIsLeftAlone(t *testing.T) {
	orig := vector(t, "v3_word.mia")
	dir, path := place(t, orig)
	r := Repair(path, vecWord, false)
	if !r.OK || r.Changed || !hasLine(r, "healthy") || !hasLine(r, "sealed") {
		t.Fatalf("멀쩡한 편지: %+v\n%s", r, r.Report())
	}
	if got, _ := os.ReadFile(path); !bytes.Equal(got, orig) || len(keptCopies(dir, "고장")) != 0 {
		t.Fatal("멀쩡한 편지를 건드렸다")
	}
}

func TestRepairWounds(t *testing.T) {
	for _, vec := range []struct{ file, word string }{{"v3_word.mia", vecWord}, {"v1_plain.mia", ""}, {"v3_rule.mia", "rPfks akfdl"}} {
		orig := vector(t, vec.file)
		for name, wound := range wounds {
			t.Run(vec.file+"/"+name, func(t *testing.T) {
				want, _, err := DecodeWordOrText(orig, vec.word)
				if err != nil {
					t.Fatal(err)
				}
				dir, path := place(t, wound(orig))
				// 상처가 이 파일엔 닿지 않거나(바꿀 바이트가 없음) v1 처럼 끝의 군더더기를 무시하고 이미 열리는 경우
				alreadyFine := false
				if text, _, err := ReadLetter(path, vec.word); err == nil && text == want {
					alreadyFine = true
				}
				r := Repair(path, vec.word, false)
				if !r.OK || r.Text != want {
					t.Fatalf("고치지 못함:\n%s", r.Report())
				}
				got, _ := os.ReadFile(path)
				if alreadyFine {
					if text, _, err := ReadLetter(path, vec.word); err != nil || text != want {
						t.Fatalf("이미 열리던 편지가 안 열리게 됨: %v", err)
					}
					return
				}
				if !r.Changed {
					t.Fatalf("바꾸지 않음:\n%s", r.Report())
				}
				if text, _, err := ReadLetter(path, vec.word); err != nil || text != want {
					t.Fatalf("고친 뒤 안 열림: %v", err)
				}
				if !bytes.Equal(got, orig) && vec.file != "v1_plain.mia" {
					t.Fatalf("고친 편지가 원래와 다르다 (%d / %d 바이트)", len(got), len(orig))
				}
				if k := keptCopies(dir, "고장"); len(k) != 1 {
					t.Fatalf("상한 원본을 옆에 두지 않음: %v", k)
				} else if b, _ := os.ReadFile(k[0]); !bytes.Equal(b, wound(orig)) {
					t.Fatal("옆에 둔 원본이 상한 그대로가 아니다")
				}
				if _, _, err := ReadLetter(path, vec.word); err != nil {
					t.Fatalf("고친 뒤에도 안 열림: %v", err)
				}
			})
		}
	}
}

func TestRepairNeedsWordAndTouchesNothingWithoutIt(t *testing.T) {
	orig := vector(t, "v3_word.mia")
	wounded := wounds["CRLF"](orig)
	dir, path := place(t, wounded)
	r := Repair(path, "", false)
	if r.OK || r.Changed || !r.NeedWord || !hasLine(r, "need_word") {
		t.Fatalf("말 없이: %s", r.Report())
	}
	if got, _ := os.ReadFile(path); !bytes.Equal(got, wounded) || len(keptCopies(dir, "고장")) != 0 {
		t.Fatal("말 없이 편지를 바꿨다")
	}
}

func TestRepairWrongWordTouchesNothing(t *testing.T) {
	wounded := wounds["BOM"](vector(t, "v3_word.mia"))
	_, path := place(t, wounded)
	r := Repair(path, "틀린말", false)
	if r.OK || r.Changed || !hasLine(r, "wrong_word") || !hasLine(r, "unfixable") {
		t.Fatalf("틀린 말: %s", r.Report())
	}
	if got, _ := os.ReadFile(path); !bytes.Equal(got, wounded) {
		t.Fatal("틀린 말로 편지를 바꿨다")
	}
}

func TestRepairWithoutWordAnswersQuickly(t *testing.T) {
	// 말 없이 부르면(메모장이 처음 열 때) 말이 필요한 편지라는 것만 알고 바로 돌아와야 한다 — 몇 초씩 헛수고하지 않게
	_, path := place(t, wounds["BOM+CRLF+빈 줄"](vector(t, "v3_word.mia")))
	start := time.Now()
	r := Repair(path, "", false)
	if !r.NeedWord || r.Changed {
		t.Fatalf("%s", r.Report())
	}
	if d := time.Since(start); d > time.Second {
		t.Fatalf("말 없이 %v 나 걸림", d)
	}
}

func TestRepairWrongWordAnswersQuickly(t *testing.T) {
	_, path := place(t, wounds["BOM+CRLF+빈 줄"](vector(t, "v3_word.mia")))
	start := time.Now()
	if r := Repair(path, "틀린말", false); !r.WrongWord {
		t.Fatalf("%s", r.Report())
	}
	if d := time.Since(start); d > 2*time.Second {
		t.Fatalf("틀린 말에 %v 나 걸림", d)
	}
}

func TestRepairDryRun(t *testing.T) {
	wounded := wounds["BOM"](vector(t, "v3_word.mia"))
	dir, path := place(t, wounded)
	r := Repair(path, vecWord, true)
	if !r.OK || r.Changed || !hasLine(r, "dry_run") || !hasLine(r, "bom") {
		t.Fatalf("살펴보기만: %s", r.Report())
	}
	if got, _ := os.ReadFile(path); !bytes.Equal(got, wounded) || len(keptCopies(dir, "고장")) != 0 {
		t.Fatal("살펴보기만 했는데 바꿨다")
	}
}

func TestRepairRenamedLetter(t *testing.T) {
	orig := vector(t, "v3_word.mia")
	for _, name := range []string{letterName + ".txt", "언니에게 (1).mia", "언니에게.MIA"} {
		t.Run(name, func(t *testing.T) {
			dir, path := place(t, nil)
			if err := os.WriteFile(filepath.Join(dir, name), orig, 0o644); err != nil {
				t.Fatal(err)
			}
			// Some filesystems resolve the case-only spelling to the same file.
			// A valid letter found at the requested path needs no repair there.
			_, alreadyAtTarget := os.Stat(path)
			r := Repair(path, vecWord, false)
			if !r.OK || hasLine(r, "renamed") != os.IsNotExist(alreadyAtTarget) {
				t.Fatalf("이름이 바뀐 편지: %s", r.Report())
			}
			if got, _ := os.ReadFile(path); !bytes.Equal(got, orig) {
				t.Fatal("제 이름으로 돌아오지 않음")
			}
			if _, err := os.Stat(filepath.Join(dir, name)); os.IsNotExist(alreadyAtTarget) && !os.IsNotExist(err) {
				t.Fatal("바뀐 이름의 파일이 남음(고장 사본은 따로 있어야)")
			}
		})
	}
}

func TestRepairDraggedVariantDoesNotOverwriteRealLetter(t *testing.T) {
	real := vector(t, "v1_plain.mia")
	other := vector(t, "v3_word.mia")
	dir, path := place(t, real)
	variant := filepath.Join(dir, "언니에게 (1).mia")
	os.WriteFile(variant, wounds["BOM"](other), 0o644)
	r := Repair(variant, vecWord, false)
	if !r.OK {
		t.Fatalf("%s", r.Report())
	}
	if got, _ := os.ReadFile(path); !bytes.Equal(got, real) {
		t.Fatal("끌어다 놓은 편지를 고치다 진짜 편지를 덮었다")
	}
	if got, _ := os.ReadFile(variant); !bytes.Equal(got, other) {
		t.Fatal("끌어다 놓은 편지가 제자리에서 고쳐지지 않음")
	}
}

func TestRepairFromBackupWhenTruncated(t *testing.T) {
	orig := vector(t, "v3_word.mia")
	dir, path := place(t, orig[:len(orig)/2]) // 반쯤 잘림: 어떤 변환으로도 못 고침
	os.WriteFile(path+".bak", orig, 0o644)
	r := Repair(path, vecWord, false)
	if !r.OK || !hasLine(r, "from_bak") {
		t.Fatalf("예비본: %s", r.Report())
	}
	if got, _ := os.ReadFile(path); !bytes.Equal(got, orig) || len(keptCopies(dir, "고장")) != 1 {
		t.Fatal("예비본으로 바꾸지 않았거나 상한 것을 남기지 않음")
	}
}

func TestRepairAbortsIfItCannotKeepTheDamagedOriginal(t *testing.T) {
	// 「상한 원본은 버리지 않는다」 약속: 그 보존(.고장-날짜로 복사) 자체가 실패하면(디스크·권한),
	// 유일한 사본을 지우는 셈이니 제자리를 덮지 않고 그대로 멈춰야 한다.
	// 실패를 흉내 내려고 그 자리를 디렉터리로 미리 막아 둔다(copyFile 의 os.Rename 이 실패).
	damaged := append([]byte{0xEF, 0xBB, 0xBF}, vector(t, "v3_word.mia")...) // BOM 상처 — 고칠 거리가 있어야 이 경로를 탄다
	_, path := place(t, damaged)
	// Repair() 가 쓸 타임스탬프는 초 단위라 시각을 그대로 예측하면 초가 넘어가는 순간 놓친다(깜박이는 시험).
	// 지금 초의 앞뒤 1초까지 막아 두면, 호출이 그 안에서 끝나는 한 어느 초가 걸리든 반드시 걸린다.
	now := time.Now()
	for d := -1; d <= 1; d++ {
		blocked := path + ".고장-" + now.Add(time.Duration(d)*time.Second).Format("20060102-150405")
		if err := os.Mkdir(blocked, 0o755); err != nil && !os.IsExist(err) {
			t.Fatal(err)
		}
	}
	r := Repair(path, vecWord, false)
	if r.OK || r.Changed || !hasLine(r, "write_fail") {
		t.Fatalf("백업 실패를 write_fail 로 다루지 않음: %s", r.Report())
	}
	if got, err := os.ReadFile(path); err != nil || !bytes.Equal(got, damaged) {
		t.Fatal("백업에 실패했는데 제자리를 덮었다 — 유일한 사본을 지운 것과 같다")
	}
}

func TestRepairTruncatedWithoutBackupIsLeftAsIs(t *testing.T) {
	half := vector(t, "v3_word.mia")
	half = half[:len(half)/2]
	_, path := place(t, half)
	r := Repair(path, vecWord, false)
	if r.OK || r.Changed || !hasLine(r, "unfixable") {
		t.Fatalf("%s", r.Report())
	}
	if got, _ := os.ReadFile(path); !bytes.Equal(got, half) {
		t.Fatal("못 고치는 편지를 바꿨다")
	}
}

func TestRepairInterruptedSave(t *testing.T) {
	older := Encode("언니에게.\r\n"+replyMark+"\r\n예전 답장\r\n", 1000)
	newer := Encode("언니에게.\r\n"+replyMark+"\r\n새 답장\r\n", 2000)
	t.Run("원래 편지가 상하고 .tmp 가 온전", func(t *testing.T) {
		_, path := place(t, older[:10])
		os.WriteFile(path+".tmp", newer, 0o644)
		r := Repair(path, "", false)
		if !r.OK || !hasLine(r, "from_tmp") || !strings.Contains(r.Text, "새 답장") {
			t.Fatalf("%s", r.Report())
		}
		if _, err := os.Stat(path + ".tmp"); err == nil {
			t.Fatal(".tmp 가 남음")
		}
	})
	t.Run("둘 다 온전하고 .tmp 가 더 새것", func(t *testing.T) {
		_, path := place(t, older)
		os.WriteFile(path+".tmp", newer, 0o644)
		r := Repair(path, "", false)
		if !r.OK || !hasLine(r, "newer_tmp") || !strings.Contains(r.Text, "새 답장") {
			t.Fatalf("%s", r.Report())
		}
	})
	t.Run("원래 편지가 더 새것 — 끊긴 저장본은 옆으로", func(t *testing.T) {
		dir, path := place(t, newer)
		os.WriteFile(path+".tmp", older, 0o644)
		r := Repair(path, "", false)
		if !r.OK || r.Changed || !hasLine(r, "healthy") || len(keptCopies(dir, "끊긴저장")) != 1 {
			t.Fatalf("%s", r.Report())
		}
	})
}

func TestRepairNothingThere(t *testing.T) {
	_, path := place(t, nil)
	if r := Repair(path, vecWord, false); r.OK || !hasLine(r, "not_found") {
		t.Fatalf("%s", r.Report())
	}
}

func TestBinaryIsNeverShownAsText(t *testing.T) {
	// 예전에는 BOM 이 붙은 v3 편지를 「옛날 일반 텍스트 편지」로 보고 깨진 글자를 보여 줬다(그대로 저장하면 편지를 덮었다)
	_, path := place(t, wounds["BOM"](vector(t, "v3_word.mia")))
	if _, err := ReadText(path); err != errBroken {
		t.Fatalf("이진 파일을 글로 읽음: %v", err)
	}
	_, path2 := place(t, []byte("언니에게.\r\n옛날 일반 텍스트 편지\r\n"))
	if s, err := ReadText(path2); err != nil || !strings.Contains(s, "옛날") {
		t.Fatalf("옛날 일반 텍스트 편지는 그대로 읽어야: %q %v", s, err)
	}
}

func TestRepairIsQuick(t *testing.T) {
	// 복합 손상을 제한 시간 안에 되돌리고 손상본을 보존한다.
	original := vector(t, "v3_word.mia")
	damaged := wounds["BOM+CRLF+빈 줄"](original)
	_, path := place(t, damaged)
	start := time.Now()
	r := Repair(path, vecWord, false)
	if !r.OK {
		t.Fatalf("%s", r.Report())
	}
	d := time.Since(start)
	t.Logf("복합 손상 편지 복구: %v", d)
	if d > 10*time.Second {
		t.Fatalf("너무 오래 걸림: %v", d)
	}
	if restored, err := os.ReadFile(path); err != nil || !bytes.Equal(restored, original) {
		t.Fatalf("복구본이 원본과 다름: %v", err)
	}
	if kept, err := os.ReadFile(r.KeptAs); err != nil || !bytes.Equal(kept, damaged) {
		t.Fatalf("손상본이 그대로 보존되지 않음: %v", err)
	}
}

func TestRepairLinesAllExist(t *testing.T) {
	src, _ := os.ReadFile("repair.go")
	for _, code := range []string{"hello", "need_word", "healthy", "renamed", "bom", "crlf", "trailing", "mojibake", "header",
		"from_tmp", "newer_tmp", "from_bak", "readonly", "kept", "kept_tmp", "sealed", "seal_bad", "wrong_word",
		"unfixable", "not_found", "not_mia", "write_fail", "dry_run", "bye", "bye_unfixed"} {
		if _, ok := repairLines[code]; !ok {
			t.Errorf("대사 %q 가 repair_text.go 에 없음", code)
		}
	}
	if len(src) == 0 {
		t.Skip()
	}
}
