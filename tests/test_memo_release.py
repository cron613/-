"""MIA 메모장 실행 파일 배포 — git 대신 GitHub Releases (v3.51~).

- 빌드(mia_memo_build.ps1)·받기(mia_memo_get.ps1)·해시 목록(memo_sha256.txt)이 같은 7개 이름을 쓴다
- 실행 파일은 git 에 없다(.gitignore)
- 같은 Go 면 지금 소스로 빌드한 것이 memo_sha256.txt 와 바이트까지 같다 → 받는 파일이 지금 소스로 만든 것
  (-buildvcs=false 덕분. 없으면 커밋할 때마다 실행 파일이 바뀐다)

    python -m unittest tests.test_memo_release -v
"""
import hashlib
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / 'tools'


def sums():
    out = {}
    for line in (TOOLS / 'memo_sha256.txt').read_text(encoding='utf-8').splitlines():
        m = re.match(r'^([0-9a-f]{64})\s+(\S+)$', line)
        if m:
            out[m.group(2)] = m.group(1)
    return out


class ReleaseTests(unittest.TestCase):

    def test_build_get_and_sums_agree(self):
        build = re.findall(r"'(mia-memo-[\w\-\.]+)'\)", (TOOLS / 'mia_memo_build.ps1').read_text(encoding='utf-8-sig'))
        get = re.findall(r"'(mia-memo-[\w\-\.]+)'\s*=", (TOOLS / 'mia_memo_get.ps1').read_text(encoding='utf-8-sig'))
        self.assertEqual(len(build), 7)
        self.assertEqual(sorted(build), sorted(get))
        self.assertEqual(sorted(build), sorted(sums()))

    def test_build_is_reproducible(self):
        self.assertIn('-buildvcs=false', (TOOLS / 'mia_memo_build.ps1').read_text(encoding='utf-8-sig'))

    def test_binaries_are_not_tracked(self):
        ignore = (ROOT / '.gitignore').read_text(encoding='utf-8')
        for line in ('/MIA 메모장.exe', '/MIA 메모장', 'tools/memo_builds/'):
            self.assertIn(line, ignore)
        if shutil.which('git') and (ROOT / '.git').exists():
            tracked = subprocess.run(['git', 'ls-files', '-z'], cwd=ROOT, capture_output=True).stdout.decode('utf-8').split('\0')
            self.assertEqual([t for t in tracked if t in ('MIA 메모장.exe', 'MIA 메모장') or t.startswith('tools/memo_builds/')], [])

    def test_release_tag_is_pinned(self):
        lines = [l for l in (TOOLS / 'memo_release.txt').read_text(encoding='utf-8').splitlines() if l and not l.startswith('#')]
        self.assertRegex(lines[0], r'^memo-v[\d\.]+$')

    @unittest.skipUnless(shutil.which('go'), 'Go 가 있어야 한다')
    def test_current_source_matches_listed_sha256(self):
        want_go = re.search(r'# go: (\S+)', (TOOLS / 'memo_release.txt').read_text(encoding='utf-8')).group(1)
        have_go = subprocess.run(['go', 'version'], capture_output=True, text=True).stdout.split()[2]
        if have_go != want_go:
            self.skipTest('Go 판이 다르다(%s / %s) — 같은 Go 로만 바이트가 같다' % (have_go, want_go))
        out = Path(tempfile.mkdtemp()) / 'memo'
        env = dict(__import__('os').environ, GOOS='linux', GOARCH='amd64', CGO_ENABLED='0')
        r = subprocess.run(['go', 'build', '-buildvcs=false', '-trimpath', '-ldflags', '-s -w', '-o', str(out), '.'],
                           cwd=TOOLS / 'mia_memo_go', env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(hashlib.sha256(out.read_bytes()).hexdigest(), sums()['mia-memo-linux-amd64'],
                         '메모장 소스를 고쳤으면 tools\\memo_build.bat 으로 다시 빌드하고 Releases 에 올린 뒤 memo_release.txt 를 바꾸세요')


if __name__ == '__main__':
    unittest.main()
