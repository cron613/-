"""의존성 관리자(game/mia_deps.rpy) 시험.

- 표가 빠짐없나: 게임이 불러오는 모듈(mia_import)·읽는 데이터 파일(renpy.file/loadable)·글꼴·메모장 프로그램이 모두 MIA_DEPS 에 있다
- 멀쩡하면 모두 있음
- 하나씩 빼면: 그 기능이 「없음」으로 보고되고, 게임은 켜지고 끝까지 간다
- 글꼴이 빠지면 글꼴 묶음에서 그 파일을 Ren'Py 기본 글꼴로 바꾼다(안 그러면 글자를 그릴 때마다 오류)

    python -m unittest tests.test_deps -v
"""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from chaos_harness import Stage, GAME, BrokenImports  # noqa: E402

KINDS = {'모듈', '데이터', '글꼴', '소리', '프로그램'}


def rpy_text():
    return '\n'.join(p.read_text(encoding='utf-8-sig') for p in sorted(GAME.glob('*.rpy')))


class TableTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.s = Stage()
        cls.deps = cls.s.ns['MIA_DEPS']
        cls.targets = {d['target'] for d in cls.deps}

    def test_table_is_well_formed(self):
        names = [d['name'] for d in self.deps]
        self.assertEqual(len(names), len(set(names)), '이름이 겹친다')
        for d in self.deps:
            with self.subTest(d['name']):
                self.assertIn(d['kind'], KINDS)
                self.assertTrue(d['feature'].strip() and d['without'].strip() and d['target'].strip())

    def test_every_mia_import_is_declared(self):
        used = set(re.findall(r'mia_import\("([\w\.]+)"', rpy_text()))
        self.assertTrue(used)
        self.assertEqual(sorted(used - self.targets), [], 'mia_import 로 불러오는데 MIA_DEPS 에 없는 모듈')

    def test_every_data_file_read_is_declared(self):
        used = set(re.findall(r'renpy\.(?:file|loadable)\("([^"%]+)"\)', rpy_text()))
        used = {u for u in used if not u.startswith('audio/voice/') or u.endswith('.ogg')}
        self.assertTrue(used)
        self.assertEqual(sorted(used - self.targets), [], 'renpy.file/loadable 로 읽는데 MIA_DEPS 에 없는 파일')

    def test_every_font_file_is_declared(self):
        fonts = {p for p, _, _ in self.s.ns['MIA_FONT_PARTS'] if p != 'DejaVuSans.ttf'}
        self.assertEqual(sorted(fonts - self.targets), [], '글꼴 묶음에 있는데 MIA_DEPS 에 없는 글꼴')

    def test_memo_program_is_declared(self):
        self.assertTrue(any(d.get('program') for d in self.deps))

    def test_declared_files_exist_in_repository(self):
        for d in self.deps:
            if d['kind'] in ('데이터', '글꼴') or (d['kind'] == '소리' and not d.get('audio')):
                with self.subTest(d['name']):
                    self.assertTrue((GAME / d['target']).is_file(), d['target'])


class HealthyTests(unittest.TestCase):

    def test_everything_present(self):
        s = Stage()
        status = s.ns['MIA_DEPS_STATUS']
        self.assertEqual(len(status), len(s.ns['MIA_DEPS']))
        missing = [r['name'] for r in status if not r['ok']]
        if not (GAME.parent / 'MIA 메모장').exists() and not (GAME.parent / 'MIA 메모장.exe').exists():
            missing = [m for m in missing if m != 'MIA 메모장']   # 실행 파일은 git 에 없다 — 받거나 빌드하기 전
            return
        self.assertEqual(missing, [])
        self.assertEqual(s.ns['mia_deps_summary'](), '의존성: %d개 모두 있음' % len(status))
        self.assertEqual(s.ns['MIA_DEPS_FIXES'], [])
        self.assertIn('의존성 점검', s.log_text())


class MissingTests(unittest.TestCase):
    """하나씩 빼 본다 — 보고되고, 켜지고, 끝까지 간다."""

    def check(self, s, name):
        self.assertEqual(s.load_errors, [], '켤 때 오류')
        bad = {r['name']: r for r in s.ns['MIA_DEPS_STATUS'] if not r['ok']}
        self.assertIn(name, bad, '%s 이(가) 없음으로 보고되지 않음' % name)
        feat = bad[name]['feature']
        self.assertIn(feat, s.ns['mia_deps_summary']())
        self.assertIn('%s 에 필요한 것이 빠졌어요' % feat, s.log_text(), '관찰 오류.txt 에 기능 이름으로 남는다')
        s.start()
        s.walk(read_seconds=0.3)
        self.assertTrue(s.alive, s.verdict())

    def test_each_module(self):
        for d in Stage().ns['MIA_DEPS']:
            if d['kind'] != '모듈':
                continue
            with self.subTest(d['name']):
                with BrokenImports({d['target']: ImportError}):
                    s = Stage()
                    self.check(s, d['name'])

    def test_each_file(self):
        for d in Stage().ns['MIA_DEPS']:
            if d['kind'] not in ('데이터', '글꼴') and not (d['kind'] == '소리' and not d.get('audio')):
                continue
            with self.subTest(d['name']):
                self.check(Stage(missing={d['target']}), d['name'])

    def test_sound_files(self):
        s = Stage(missing={'audio/bell_normal.ogg', 'audio/bell.ogg', 'audio/mia_original/bell_normal.ogg'})
        self.check(s, '소리 파일')
        self.assertIn('bell.normal', [r for r in s.ns['MIA_DEPS_STATUS'] if r['name'] == '소리 파일'][0]['detail'])

    def test_memo_program(self):
        s = Stage()
        s.ns['MIA_MEMO_LINUX'] = 'MIA 메모장 (없는 이름)'
        status = s.ns['mia_deps_check']()
        self.assertFalse([r for r in status if r['name'] == 'MIA 메모장'][0]['ok'])
        self.assertIn('메모장 창', s.ns['mia_deps_summary'](status))

    def test_missing_font_is_replaced_in_font_group(self):
        """글꼴 파일이 없으면 글꼴 묶음 mia 에서 그 파일을 Ren'Py 기본 글꼴로 — 안 그러면 글자를 그릴 때마다 오류."""
        for font in ('fonts/MiaCueUI.otf', 'fonts/MiaHanja.otf'):
            with self.subTest(font):
                s = Stage(missing={font})
                used = [p for p, _, _ in s.ns['config'].font_name_map['mia'].parts]
                self.assertNotIn(font, used, '없는 글꼴을 계속 쓴다')
                self.assertIn('DejaVuSans.ttf', used)
                self.assertTrue(s.ns['MIA_DEPS_FIXES'])

    def test_everything_missing_at_once(self):
        files = {d['target'] for d in Stage().ns['MIA_DEPS'] if d['kind'] in ('데이터', '글꼴')}
        with BrokenImports({m: ImportError for m in ('mia_cue', 'mia_letter', 'mia_guard', 'subprocess')}):
            s = Stage(missing=files)
            self.assertEqual(s.load_errors, [])
            s.start()
            s.walk(read_seconds=0.3)
        self.assertTrue(s.alive, s.verdict())


if __name__ == '__main__':
    unittest.main()
