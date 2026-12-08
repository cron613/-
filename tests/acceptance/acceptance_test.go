// These are product acceptance tests: Go launches the real Ren'Py process,
// drives its UI test protocol, then checks on-disk results and SQL reports.
// No fake Ren'Py, source-code pattern assertions, or Python unit-test harness.
package acceptance

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"runtime"
	"strings"
	"testing"
	"time"
)

func projectRoot(t *testing.T) string {
	t.Helper()
	p, err := filepath.Abs("../..")
	if err != nil {
		t.Fatal(err)
	}
	return p
}

func sdkCommand(t *testing.T) (string, string) {
	t.Helper()
	path := os.Getenv("MIA_RENPY")
	if path == "" {
		t.Fatal("Set MIA_RENPY to the Ren'Py SDK renpy.exe or renpy.sh; acceptance tests require the actual engine")
	}
	sdk := filepath.Dir(path)
	platform := "py3-linux-x86_64"
	binary := "python"
	if runtime.GOOS == "windows" {
		platform, binary = "py3-windows-x86_64", "python.exe"
	}
	if runtime.GOOS == "darwin" {
		platform = "py3-mac-universal"
	}
	python := filepath.Join(sdk, "lib", platform, binary)
	if _, err := os.Stat(python); err != nil {
		t.Fatal(err)
	}
	return python, filepath.Join(sdk, "renpy.py")
}

func sandbox(t *testing.T, root string) string {
	t.Helper()
	base := filepath.Join(root, "test-results")
	if err := os.MkdirAll(base, 0755); err != nil {
		t.Fatal(err)
	}
	dir, err := os.MkdirTemp(base, t.Name()+"-")
	if err != nil {
		t.Fatal(err)
	}
	// Keep artifacts for inspection. Only read-only assets are hard linked;
	// scripts are copied so compilation and test changes cannot touch the source.
	err = filepath.WalkDir(filepath.Join(root, "game"), func(path string, entry os.DirEntry, walkErr error) error {
		if walkErr != nil {
			return walkErr
		}
		rel, err := filepath.Rel(filepath.Join(root, "game"), path)
		if err != nil {
			return err
		}
		dest := filepath.Join(dir, "game", rel)
		if entry.IsDir() {
			if entry.Name() == "cache" || entry.Name() == "saves" || entry.Name() == "__pycache__" {
				return filepath.SkipDir
			}
			return os.MkdirAll(dest, 0755)
		}
		if strings.HasSuffix(path, ".rpyc") || strings.HasSuffix(path, ".pyc") {
			return nil
		}
		first := strings.Split(filepath.ToSlash(rel), "/")[0]
		if first == "audio" || first == "gui" || first == "fonts" {
			if os.Link(path, dest) == nil {
				return nil
			}
		}
		data, err := os.ReadFile(path)
		if err != nil {
			return err
		}
		return os.WriteFile(dest, data, 0644)
	})
	if err != nil {
		t.Fatal(err)
	}
	for _, name := range []string{"MIA 메모장", "MIA 메모장.exe"} {
		if _, err := os.Stat(filepath.Join(root, name)); err == nil {
			if err := os.Link(filepath.Join(root, name), filepath.Join(dir, name)); err != nil {
				t.Fatal(err)
			}
		}
	}
	t.Logf("Artifacts: %s", dir)
	return dir
}

func command(t *testing.T, dir string, timeout time.Duration, executable string, args ...string) []byte {
	t.Helper()
	ctx, cancel := context.WithTimeout(context.Background(), timeout)
	defer cancel()
	cmd := exec.CommandContext(ctx, executable, args...)
	cmd.Dir = dir
	cmd.Env = append(os.Environ(), "SDL_AUDIODRIVER=dummy", "PYTHONIOENCODING=utf-8", "PYTHONUTF8=1")
	output, err := cmd.CombinedOutput()
	if err != nil {
		t.Fatalf("Command failed (%v): %s\n%s", err, executable, output)
	}
	return output
}

func launch(t *testing.T, scenario string) string {
	t.Helper()
	return launchPrepared(t, scenario, nil)
}

func launchPrepared(t *testing.T, scenario string, prepare func(string)) string {
	t.Helper()
	root := projectRoot(t)
	python, launcher := sdkCommand(t)
	dir := sandbox(t, root)
	if prepare != nil {
		prepare(dir)
	}
	script, err := os.ReadFile(filepath.Join(root, "tests", "acceptance", scenario+".rpy"))
	if err != nil {
		t.Fatal(err)
	}
	header, err := os.ReadFile(filepath.Join(root, "tests", "acceptance", "support.rpy"))
	if err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(dir, "game", "zz_acceptance.rpy"), append(header, script...), 0644); err != nil {
		t.Fatal(err)
	}
	ctx, cancel := context.WithTimeout(context.Background(), 12*time.Minute)
	defer cancel()
	cmd := exec.CommandContext(ctx, python, launcher, dir, "--savedir", filepath.Join(dir, "saves"), "test", "acceptance", "--report-detailed")
	cmd.Env = append(os.Environ(), "SDL_AUDIODRIVER=dummy", "PYTHONIOENCODING=utf-8", "PYTHONUTF8=1")
	cmd.Dir = dir
	// Ren'Py's test command leaves its interactive window open after reporting.
	// Stop our isolated process after the framework has finished, or on traceback.
	done := make(chan struct{})
	defer close(done)
	go func() {
		ticker := time.NewTicker(time.Second)
		defer ticker.Stop()
		for {
			select {
			case <-done:
				return
			case <-ticker.C:
				if _, err := os.Stat(filepath.Join(dir, "traceback.txt")); err == nil {
					cancel()
					return
				}
				report, _ := os.ReadFile(filepath.Join(dir, "log.txt"))
				if strings.Contains(string(report), "[rpytest] Status:") {
					cancel()
					return
				}
			}
		}
	}()
	output, err := cmd.CombinedOutput()
	report, _ := os.ReadFile(filepath.Join(dir, "log.txt"))
	passed := regexp.MustCompile(`Test cases\s*:\s*1\s*\|\s*1 passed`).Match(report)
	_ = os.WriteFile(filepath.Join(dir, "runner.log"), output, 0644)
	if err != nil && !(ctx.Err() != nil && passed && strings.Contains(string(report), "Status: PASSED")) {
		trace, _ := os.ReadFile(filepath.Join(dir, "traceback.txt"))
		t.Fatalf("Real game scenario %s failed: %v\n%s\n%s", scenario, err, output, trace)
	}
	if !passed {
		t.Fatalf("Engine did not report a passed testcase:\n%s", report)
	}
	return dir
}

func readResult(t *testing.T, dir string) map[string]interface{} {
	t.Helper()
	data, err := os.ReadFile(filepath.Join(dir, "result.json"))
	if err != nil {
		t.Fatal(err)
	}
	var result map[string]interface{}
	if err := json.Unmarshal(data, &result); err != nil {
		t.Fatal(err)
	}
	return result
}

func TestGlitchStormContinuesThroughTimedChoice(t *testing.T) {
	root := projectRoot(t)
	original, err := os.ReadFile(filepath.Join(root, "tests", "letter_vectors", "v3_word.mia"))
	if err != nil {
		t.Fatal(err)
	}
	broken := []byte("MIA\x1a\x03 interrupted write")
	const name = "언니에게.mia"
	dir := launchPrepared(t, "glitch_storm", func(dir string) {
		saves := filepath.Join(dir, "saves")
		if err := os.Mkdir(saves, 0700); err != nil {
			t.Fatal(err)
		}
		if err := os.WriteFile(filepath.Join(saves, name), broken, 0600); err != nil {
			t.Fatal(err)
		}
		if err := os.WriteFile(filepath.Join(saves, name+".bak"), original, 0600); err != nil {
			t.Fatal(err)
		}
	})
	result := readResult(t, dir)
	if result["mong"] != float64(8) {
		t.Fatalf("The game did not reach dream 8: %v", result)
	}
	for file, expected := range map[string][]byte{name: original, name + ".broken": broken} {
		actual, err := os.ReadFile(filepath.Join(dir, "saves", file))
		if err != nil || !bytes.Equal(actual, expected) {
			t.Fatalf("Startup repair did not preserve the expected bytes in %s: %v", file, err)
		}
	}
	t.Logf("Reached dream 8 after bad delays %v; letter restored from backup", result["bad_delays"])
}

func TestAudioAndErrorStorageFailTogether(t *testing.T) {
	dir := launch(t, "storage_failure")
	if readResult(t, dir)["continued"] != true {
		t.Fatal("The player did not reach the next choice while audio and logging were failing")
	}
	for _, name := range []string{"mia_errors.jsonl", "mia_errors.sqlite3", "관찰 오류.txt"} {
		info, err := os.Stat(filepath.Join(dir, "saves", name))
		if err != nil || !info.IsDir() {
			t.Fatalf("Expected %s to remain blocked by a directory: %v", name, err)
		}
	}
}

func TestRepairRefusesWrongWordWithoutChangingDamagedLetter(t *testing.T) {
	root := projectRoot(t)
	name := "MIA 메모장"
	if runtime.GOOS == "windows" {
		name += ".exe"
	} else if runtime.GOOS != "linux" {
		t.Skip("Repository ships native memo executables for Windows and Linux")
	}
	original, err := os.ReadFile(filepath.Join(root, "tests", "letter_vectors", "v3_word.mia"))
	if err != nil {
		t.Fatal(err)
	}
	damaged := append([]byte{0xef, 0xbb, 0xbf}, original...)
	dir := t.TempDir()
	letter := filepath.Join(dir, "언니에게.mia")
	if err := os.WriteFile(letter, damaged, 0600); err != nil {
		t.Fatal(err)
	}
	ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
	defer cancel()
	cmd := exec.CommandContext(ctx, filepath.Join(root, name), "repair", letter, "--word", "wrong-word")
	cmd.Dir = dir
	output, err := cmd.CombinedOutput()
	if ctx.Err() != nil {
		t.Fatal(ctx.Err())
	}
	exit, ok := err.(*exec.ExitError)
	if !ok || exit.ExitCode() != 1 || !bytes.Contains(output, []byte("MIA 수리기사")) {
		t.Fatalf("Expected the repair tool to refuse the wrong word, got %v: %s", err, output)
	}
	after, err := os.ReadFile(letter)
	if err != nil || !bytes.Equal(after, damaged) {
		t.Fatalf("The refused repair did not preserve the damaged letter: %v", err)
	}
}

func TestJourneyFromStartToLetter(t *testing.T) {
	dir := launch(t, "journey")
	result := readResult(t, dir)
	if result["mong"] != float64(13) || result["observed"] != float64(1) || result["letter_locked"] != true {
		t.Fatalf("Expected completed 13-dream story and locked letter, got %v", result)
	}
	if _, err := os.Stat(filepath.Join(dir, "saves", "언니에게.mia")); err != nil {
		t.Fatal(err)
	}
	if runtime.GOOS == "windows" {
		memo := filepath.Join(projectRoot(t), "MIA 메모장.exe")
		letter := filepath.Join(dir, "saves", "언니에게.mia")
		decoded := command(t, dir, time.Minute, memo, "decode", letter, "--word", "PRIVATE_TEST_WORD")
		if len(decoded) == 0 {
			t.Fatal("The real memo executable could not open the game-generated letter")
		}
		ctx, cancel := context.WithTimeout(context.Background(), time.Minute)
		defer cancel()
		wrong := exec.CommandContext(ctx, memo, "decode", letter, "--word", "wrong-word")
		if err := wrong.Run(); err == nil {
			t.Fatal("The memo accepted the wrong word")
		}
		if ctx.Err() != nil {
			t.Fatal("Wrong-word rejection timed out")
		}
	}
	// A normal story must not silently succeed while its recovery layer logs errors.
	journal, err := os.ReadFile(filepath.Join(dir, "saves", "mia_errors.jsonl"))
	if err != nil && !os.IsNotExist(err) {
		t.Fatal(err)
	}
	if len(journal) != 0 {
		t.Fatalf("Normal play produced diagnostic errors:\n%s", journal)
	}
}

func TestSaveLoadRestoresPlayableChoice(t *testing.T) {
	result := readResult(t, launch(t, "save_load"))
	if result["restored"] != true || result["continued"] != true {
		t.Fatalf("Save/load contract failed: %v", result)
	}
}

func TestAudioFailureContinuesAndIsQueryableInSQL(t *testing.T) {
	dir := launch(t, "recovery")
	if readResult(t, dir)["continued"] != true {
		t.Fatal("A failed audio function blocked the player")
	}
	root := projectRoot(t)
	python := os.Getenv("MIA_TEST_PYTHON")
	if python == "" {
		python = "python"
	}
	output := command(t, root, time.Minute, python, filepath.Join(root, "tools", "mia_errors.py"), filepath.Join(dir, "saves"))
	if !strings.Contains(string(output), "cue.play | OSError") {
		t.Fatalf("Missing function in SQL report:\n%s", output)
	}
	// Use the public DB contract, independently of the Python recorder implementation.
	query := `import json,sqlite3,sys; c=sqlite3.connect(sys.argv[1]); print(json.dumps(c.execute("SELECT COUNT(*), COUNT(DISTINCT session_id) FROM error_events WHERE function_name='cue.play' AND exception_type='OSError'").fetchone()))`
	counts := command(t, root, time.Minute, python, "-c", query, filepath.Join(dir, "saves", "mia_errors.sqlite3"))
	if strings.TrimSpace(string(counts)) != "[3, 1]" {
		t.Fatalf("Expected all 3 failures in one session, got %s", counts)
	}
	again := command(t, root, time.Minute, python, filepath.Join(root, "tools", "mia_errors.py"), filepath.Join(dir, "saves"))
	if !strings.Contains(string(again), "Imported: 0;") {
		t.Fatalf("Reimport duplicated events: %s", again)
	}
	journal, err := os.ReadFile(filepath.Join(dir, "saves", "mia_errors.jsonl"))
	if err != nil {
		t.Fatal(err)
	}
	if strings.Contains(string(journal), "PRIVATE_TEST_WORD") || strings.Contains(string(journal), "private exception message") {
		t.Fatal("Diagnostics leaked player input or exception message")
	}
	t.Log(fmt.Sprintf("SQL acceptance verified: %s", counts))
}
