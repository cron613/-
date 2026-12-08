"""MIA 메모장 실행 파일 — 저장소에 커밋된 7개가 지금 소스로 빌드한 것과 바이트까지 같은가.

빌드는 -buildvcs=false -trimpath 라서 같은 소스·같은 Go 면 언제 빌드해도 같은 바이트다.
(예전에는 git 커밋 번호가 실행 파일에 들어가 다시 빌드할 때마다 바뀌어 저장소가 커졌다)
메모장 소스(tools/mia_memo_go)를 고치고 다시 빌드하지 않았으면 여기서 깨진다 → tools\\memo_build.bat

    python -m unittest tests.test_memo_release -v
"""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GO_DIR = ROOT / 'tools' / 'mia_memo_go'
BUILDS = ROOT / 'tools' / 'memo_builds'
# (운영체제, CPU, ARM, 링크 설정, 커밋된 파일) — tools/mia_memo_build.ps1 과 같다
TARGETS = [
    ('windows', 'amd64', '', '-H windowsgui', ROOT / 'MIA 메모장.exe'),
    ('linux', 'amd64', '', '-s -w', ROOT / 'MIA 메모장'),
    ('windows', '386', '', '-H windowsgui', BUILDS / 'MIA 메모장 - Windows 32비트.exe'),
    ('windows', 'arm64', '', '-H windowsgui', BUILDS / 'MIA 메모장 - Windows ARM.exe'),
    ('linux', '386', '', '-s -w', BUILDS / 'MIA 메모장 - Linux 32비트'),
    ('linux', 'arm', '6', '-s -w', BUILDS / 'MIA 메모장 - Linux ARM 라즈베리파이'),
    ('linux', 'arm64', '', '-s -w', BUILDS / 'MIA 메모장 - Linux ARM64'),
]


def built_with(path):
    """실행 파일 안에 적힌 Go 판 (go version -m)."""
    out = subprocess.run(['go', 'version', str(path)], capture_output=True, text=True).stdout
    m = re.search(r':\s+(go[\d\.]+)', out)
    return m.group(1) if m else None


class MemoBinaryTests(unittest.TestCase):

    def test_build_script_is_reproducible_and_matches_targets(self):
        src = (ROOT / 'tools' / 'mia_memo_build.ps1').read_text(encoding='utf-8-sig')
        self.assertIn('-buildvcs=false', src)
        self.assertIn('-trimpath', src)
        for goos, arch, arm, flags, path in TARGETS:
            self.assertIn(path.name, src)

    @unittest.skipUnless(shutil.which('go'), 'Go 가 있어야 한다')
    def test_committed_binaries_match_current_source(self):
        have = subprocess.run(['go', 'version'], capture_output=True, text=True).stdout.split()[2]
        tmp = Path(tempfile.mkdtemp())
        checked = 0
        for goos, arch, arm, flags, path in TARGETS:
            with self.subTest(path.name):
                if not path.exists():
                    self.fail('없음: %s (tools\\memo_build.bat)' % path.name)
                want_go = built_with(path)
                if want_go != have:
                    self.skipTest('%s 은 %s 로 빌드됨, 여기는 %s — 같은 Go 로만 바이트가 같다' % (path.name, want_go, have))
                out = tmp / path.name
                env = dict(os.environ, GOOS=goos, GOARCH=arch, GOARM=arm, CGO_ENABLED='0')
                r = subprocess.run(['go', 'build', '-buildvcs=false', '-trimpath', '-ldflags', flags, '-o', str(out), '.'],
                                   cwd=GO_DIR, env=env, capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual(out.read_bytes(), path.read_bytes(),
                                 '%s 이 지금 소스와 다르다 — 메모장 소스를 고쳤으면 tools\\memo_build.bat' % path.name)
                checked += 1
        self.assertEqual(checked, len(TARGETS))


if __name__ == '__main__':
    unittest.main()
