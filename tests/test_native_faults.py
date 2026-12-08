"""운영체제 수준 장애 주입 시험 — C 로 만든 LD_PRELOAD 라이브러리(tests/native/mia_faultfs.c)로
진짜 시스템 호출(open·write·fsync·rename)을 실패시키고, 편지와 기록이 버티는지 본다.

축제 컴퓨터에서 실제로 날 수 있는 일:
    디스크가 꽉 참 · 저장 폴더 쓰기 금지 · 디스크 오류 · 쓰다가 전원/강제 종료 · 반만 써짐
지켜야 할 것:
    1. 원래 편지는 절대 망가지지 않는다(반쯤 쓴 편지가 원래 편지를 덮지 않는다)
    2. 실패해도 반쯤 쓴 .tmp 를 남기지 않는다(죽은 경우 빼고 — 그때도 다음 저장은 된다)
    3. 게임 안에서는 예외가 밖으로 나가지 않는다(이야기는 계속된다)

Linux + C 컴파일러(cc/gcc/clang)가 있을 때만 돈다. 없으면 건너뛴다(Windows 축제 컴퓨터는 해당 없음).

    python -m unittest tests.test_native_faults -v
"""
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / 'tests' / 'native'
sys.path.insert(0, str(ROOT / 'game' / 'python-packages'))
import mia_letter  # noqa: E402

CC = next((c for c in ('cc', 'gcc', 'clang') if shutil.which(c)), None)
WORD = '계란말이'
OLD = '언니에게.\n어제 쓴 편지.'
NEW = '언니에게.\n오늘 새로 쓴 편지. ' + '긴 글 ' * 4000     # 여러 번 나눠 써지도록 길게


@unittest.skipUnless(sys.platform.startswith('linux') and CC, 'Linux 와 C 컴파일러가 있어야 한다')
class NativeFaultTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.build = tempfile.TemporaryDirectory()
        cls.lib = Path(cls.build.name) / 'mia_faultfs.so'
        out = subprocess.run([CC, '-shared', '-fPIC', '-O2', '-Wall', '-Wextra', '-Werror',
                              '-o', str(cls.lib), str(NATIVE / 'mia_faultfs.c'), '-ldl'],
                             capture_output=True, text=True)
        if out.returncode != 0:
            raise AssertionError('mia_faultfs.c 컴파일 실패:\n' + out.stderr)

    @classmethod
    def tearDownClass(cls):
        cls.build.cleanup()

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.path = self.dir / '언니에게.mia'
        self.faultlog = self.dir / 'faults.log'

    # ---- 도구
    def target(self, fault, *args):
        env = dict(os.environ, LD_PRELOAD=str(self.lib), MIA_FAULT=fault, MIA_FAULT_LOG=str(self.faultlog),
                   PYTHONDONTWRITEBYTECODE='1')
        return subprocess.run([sys.executable, '-I', str(NATIVE / 'fault_target.py')] + [str(a) for a in args],
                              capture_output=True, text=True, env=env, timeout=120)

    def write_old_letter(self):
        mia_letter.write_text(str(self.path), OLD, word=WORD)
        return self.path.read_bytes()

    def read(self):
        text, _ = mia_letter.read_sealed(str(self.path), WORD)
        return text

    def fired(self):
        return self.faultlog.read_text() if self.faultlog.exists() else ''

    def assertOldLetterIntact(self, before):
        self.assertEqual(self.path.read_bytes(), before, '원래 편지가 바뀌었다')
        self.assertEqual(self.read(), OLD)

    def assertNoTmp(self):
        self.assertEqual(sorted(p.name for p in self.dir.glob('*.tmp')), [], '반쯤 쓴 .tmp 가 남았다')

    # ---- 라이브러리 자체
    def test_shim_is_transparent_without_rules(self):
        r = self.target('', 'letter', self.path, NEW, WORD)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.read(), NEW)
        self.assertEqual(self.fired(), '')

    # ---- 편지: 실패해도 원래 편지는 그대로
    def test_disk_full_while_writing(self):
        before = self.write_old_letter()
        r = self.target('write:ENOSPC:match=.tmp', 'letter', self.path, NEW, WORD)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('No space left', r.stderr)
        self.assertIn('write No space left', self.fired())
        self.assertOldLetterIntact(before)
        self.assertNoTmp()

    def test_disk_full_after_some_bytes(self):
        """앞부분은 써지고 중간에 꽉 참 — 반쯤 쓴 편지가 가장 위험한 경우."""
        before = self.write_old_letter()
        # 첫 write 는 절반만 들어가고, 나머지를 쓰려는 순간 디스크가 꽉 찬다
        r = self.target('write:short:match=.tmp:count=1;write:ENOSPC:match=.tmp', 'letter', self.path, NEW, WORD)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('write short', self.fired())
        self.assertIn('write No space left', self.fired())
        self.assertOldLetterIntact(before)
        self.assertNoTmp()

    def test_save_folder_read_only(self):
        before = self.write_old_letter()
        r = self.target('open:EACCES:match=.tmp', 'letter', self.path, NEW, WORD)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('Permission denied', r.stderr)
        self.assertOldLetterIntact(before)
        self.assertNoTmp()

    def test_disk_error_on_fsync_does_not_replace(self):
        """fsync 가 실패했다 = 디스크에 다 내려갔는지 모른다 → 바꿔치기하면 안 된다."""
        before = self.write_old_letter()
        r = self.target('fsync:EIO:match=.tmp', 'letter', self.path, NEW, WORD)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('fsync Input/output error', self.fired())
        self.assertOldLetterIntact(before)
        self.assertNoTmp()

    def test_rename_refused(self):
        before = self.write_old_letter()
        r = self.target('rename:EXDEV:match=.tmp', 'letter', self.path, NEW, WORD)
        self.assertNotEqual(r.returncode, 0)
        self.assertOldLetterIntact(before)
        self.assertNoTmp()

    def test_short_writes_are_completed(self):
        """write() 가 매번 절반만 써도 끝까지 써져야 한다(파이썬이 나머지를 다시 쓴다)."""
        r = self.target('write:short:match=.tmp', 'letter', self.path, NEW, WORD)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('write short', self.fired())
        self.assertEqual(self.read(), NEW)
        self.assertNoTmp()

    # ---- 편지: 쓰다가 죽음(정전·강제 종료)
    def test_killed_while_writing(self):
        before = self.write_old_letter()
        r = self.target('write:kill:match=.tmp', 'letter', self.path, NEW, WORD)
        self.assertEqual(r.returncode, -signal.SIGKILL)
        self.assertOldLetterIntact(before)
        # 죽은 프로세스는 .tmp 를 못 지운다 — 그래도 다음 저장은 된다
        r = self.target('', 'letter', self.path, NEW, WORD)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.read(), NEW)
        self.assertNoTmp()

    def test_killed_right_before_replace(self):
        before = self.write_old_letter()
        r = self.target('rename:kill:match=.tmp', 'letter', self.path, NEW, WORD)
        self.assertEqual(r.returncode, -signal.SIGKILL)
        self.assertOldLetterIntact(before)

    def test_killed_right_after_replace_has_complete_new_letter(self):
        self.write_old_letter()
        r = self.target('rename:killafter:match=.tmp', 'letter', self.path, NEW, WORD)
        self.assertEqual(r.returncode, -signal.SIGKILL)
        self.assertEqual(self.read(), NEW, '바꿔치기 직후 죽어도 새 편지는 온전하다')

    # ---- 게임 안: 예외가 이야기 밖으로 나가지 않는다
    def test_game_leave_letter_with_full_disk_keeps_story_going(self):
        r = self.target('write:ENOSPC:match=.mia', 'leave', self.dir, WORD)
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        self.assertIn('ESCAPED 0', r.stdout, '편지를 못 남겨도 이야기 밖으로 예외가 나가지 않는다')
        self.assertIn('write No space left', self.fired())
        self.assertNoTmp()

    def test_game_leave_letter_in_read_only_folder(self):
        r = self.target('open:EROFS:match=.mia', 'leave', self.dir, WORD)
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        self.assertIn('ESCAPED 0', r.stdout)

    def test_game_log_with_full_disk(self):
        """관찰 오류.txt 를 못 써도 기록 함수는 조용히 넘어간다(고장을 기록하다 또 고장 나지 않게)."""
        r = self.target('write:ENOSPC:match=관찰 오류', 'log', self.dir)
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        self.assertIn('ESCAPED 0', r.stdout)
        self.assertIn('write No space left', self.fired())


if __name__ == '__main__':
    unittest.main()
