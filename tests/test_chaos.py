"""장애 주입 시험 — 함수 하나가 고장 났을 때 이야기가 끝까지 가는가.

명세(무엇이 있어야 하나)가 아니라 극단적인 상황(무엇이 망가져도 되나)을 시험한다.
각 상황마다 일부러 고장을 넣고, 진짜 .rpy 코드로 13몽 → 폐막 → 편지 → 쿠키 이야기까지 걷는다.
걷는 동안 Ren'Py 가 하듯 프레임마다(0.05초) 핫 함수를 부르고, 빠져나온 예외는 게임의 진짜 오류 규칙에 넣는다.

    진행 불가(오류 화면) : 오류 처리기가 「멈춤」을 고름 — 축제에서 Ren'Py 오류 화면이 뜬다
    진행 불가(갇힘)      : 못 건너뛰는 pause 에 깨진 값 등 — 아무 오류 없이 영원히 멈춘다

「퓨즈 없이」 시험은 고치기 전 코드가 정말 죽는다는 것을 보여 준다(시험이 헛돌지 않는다는 증거).
「퓨즈」 시험은 고친 코드가 같은 고장에서 끝까지 간다는 것을 보여 준다.

    python -m unittest tests.test_chaos -v
"""
import math
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from chaos_harness import Stage, GAME, BrokenImports  # noqa: E402
from mia_guard import Guard, ErrorBudget, wait_seconds, as_dict  # noqa: E402


class Boom(RuntimeError):
    pass


def boom(*a, **k):
    raise Boom('일부러 낸 고장')


def play(fault=None, guard=True, policy='new', read_seconds=0.3, when='before'):
    """고장을 넣고 대본을 끝까지 걷는다. 돌려줌: Stage."""
    stage = Stage(policy=policy, install_guard=guard)
    assert not stage.load_errors, stage.load_errors
    if fault and when == 'before':
        fault(stage)
    stage.start()
    if fault and when == 'after':
        fault(stage)
    stage.walk(read_seconds=read_seconds)
    return stage


# ------------------------------------------------------------------ 고장들
def sound_device_dead(stage):
    """소리 장치가 통째로 죽음: renpy.music 의 모든 호출이 예외."""
    m = stage.ns['renpy'].music
    for name in ('play', 'stop', 'set_volume', 'set_pan', 'set_pause', 'get_playing', 'get_pos', 'register_channel'):
        setattr(m, name, boom)


def cue_engine_broken(stage):
    """소리 엔진(CueEngine) 자체가 고장: 대본과 틱이 부르는 메서드가 모두 예외."""
    engine = stage.real('cue')
    for name in ('play', 'place', 'scene', 'stop', 'stop_all', 'silence', 'set_tension', 'sequence', 'moment',
                 'duck', 'unduck', 'cancel', 'schedule', 'register', 'update', 'reset', 'crossfade'):
        setattr(engine, name, boom)


def cue_tick_broken(stage):
    """매 프레임 도는 소리 틱 자체가 고장(엔진 안쪽의 update 가 예외를 내고 틱이 그걸 못 잡는 경우)."""
    cbs = stage.ns['config'].periodic_callbacks
    for i, cb in enumerate(cbs):
        if getattr(cb, '__name__', '') == 'cue_tick':
            if hasattr(cb, 'fn'):
                cb.fn = boom      # 퓨즈 안의 함수가 고장(퓨즈는 init 끝에 이미 감싸 둠)
            else:
                cbs[i] = boom     # 퓨즈 없이(고치기 전)


def clock_broken(stage):
    """경과 시간 계산이 고장: 시계·건너뛰기 감시·선택지 시간이 모두 이 함수를 쓴다."""
    stage.ns['mia_elapsed'] = boom


def director_methods_broken(stage):
    """화면 감독이 고장: 장면 바꾸기·시작이 예외."""
    d = stage.real('screen_director')
    d.scene = boom
    d.begin = boom


def director_settings_corrupt(stage):
    """화면 감독 설정이 깨짐: 장면마다 키가 빠져 있다(옛 판 저장 파일·잘못 고친 director.json)."""
    doc = stage.real('screen_director').model.document
    for scene in doc['scenes'].values():
        for k in ('choice_x', 'clock_x', 'quick_menu', 'show_clock'):
            scene.pop(k, None)


def screens_broken(stage):
    """화면 띄우기·숨기기가 고장(예: 화면 이름 오타, 글꼴 문제)."""
    r = stage.ns['renpy']
    r.show_screen = boom
    r.hide_screen = boom


def persistent_corrupt(stage):
    """저장값이 깨짐: 놀람 기록이 dict 가 아니라 글자."""
    stage.ns['persistent'].mia_jolts = 'garbage'


def random_nan(stage):
    """무작위 값이 NaN — 놀람 직전 「못 건너뛰는 pause」에 들어간다."""
    class NanRandom:
        def uniform(self, a, b): return float('nan')
        def random(self): return 0.9
        def choice(self, seq): return seq[0]
    stage.ns['_jolt_random'] = NanRandom()


def logger_broken(stage):
    """기록(관찰 오류.txt) 자체가 고장 — 고장을 기록하려다 또 고장."""
    stage.ns['mia_log'] = boom


def character_callback_broken(stage):
    """대사마다 도는 콜백이 고장."""
    stage.ns['config'].all_character_callbacks.append(boom)


def everything_at_once(stage):
    for f in (sound_device_dead, cue_engine_broken, clock_broken, director_methods_broken, screens_broken,
              persistent_corrupt, random_nan, character_callback_broken):
        f(stage)


# ------------------------------------------------------------------ 시험
class GuardUnitTests(unittest.TestCase):
    """퓨즈 자체."""

    def setUp(self):
        self.t = [0.0]
        self.logged = []
        self.guard = Guard(log=lambda kind, name, exc, fuse: self.logged.append((kind, name)),
                           limit=3, cooldown=30.0, clock=lambda: self.t[0])

    def test_fuse_trips_after_three_failures_and_stops_calling(self):
        calls = []
        f = self.guard.wrap('f', lambda: calls.append(1) or boom(), fallback='대체')
        results = [f() for _ in range(1000)]
        self.assertEqual(set(results), {'대체'})
        self.assertEqual(len(calls), 3, '끊긴 뒤에는 부르지 않는다(핫 코드 → 찬 코드)')
        self.assertEqual(self.logged, [('fail', 'f'), ('trip', 'f')], '1000번 실패해도 기록은 두 줄')

    def test_fuse_retries_after_cooldown_and_recovers(self):
        state = {'broken': True}
        f = self.guard.wrap('f', lambda: boom() if state['broken'] else '정상')
        for _ in range(5):
            f()
        self.assertTrue(f.tripped)
        self.t[0] += 10
        self.assertIsNone(f(), '쉬는 동안은 부르지 않는다')
        state['broken'] = False
        self.t[0] += 25
        self.assertEqual(f(), '정상', '30초 뒤 다시 시도 → 돌아옴')
        self.assertFalse(f.tripped)
        self.assertIn(('recover', 'f'), self.logged)

    def test_fuse_stays_off_if_retry_fails(self):
        f = self.guard.wrap('f', boom)
        for _ in range(3):
            f()
        self.t[0] += 31
        f()
        self.assertTrue(f.tripped)
        self.t[0] += 5
        calls_before = f.calls
        f()
        self.assertEqual(f.calls, calls_before, '다시 시도가 실패하면 또 30초 쉰다')

    def test_success_resets_consecutive_count(self):
        n = {'i': 0}
        def flaky():
            n['i'] += 1
            if n['i'] % 2:
                boom()
            return 'ok'
        f = self.guard.wrap('flaky', flaky)
        for _ in range(100):
            f()
        self.assertFalse(f.tripped, '가끔 실패하는 것은 끊지 않는다')

    def test_callable_fallback_gets_same_arguments(self):
        f = self.guard.wrap('finish', boom, fallback=lambda ret: ret)
        self.assertEqual(f('계란말이'), '계란말이')

    def test_broken_logger_does_not_break_fuse(self):
        g = Guard(log=boom)
        f = g.wrap('f', boom, fallback=1)
        self.assertEqual([f() for _ in range(10)], [1] * 10)

    def test_strict_mode_reraises(self):
        g = Guard(strict=True)
        with self.assertRaises(Boom):
            g.wrap('f', boom)()

    def test_wrap_is_idempotent(self):
        f = self.guard.wrap('f', boom)
        self.assertIs(self.guard.wrap('f', f), f)

    def test_proxy_guards_methods_but_passes_values(self):
        class Engine:
            def __init__(self): self.cues = {'a': 1}
            def play(self, x): return 'play ' + x
        e = Engine()
        p = self.guard.proxy(e, 'cue')
        self.assertEqual(p.cues, {'a': 1})
        self.assertEqual(p.play('a'), 'play a')
        p.volume = 3
        self.assertEqual(e.volume, 3, '값 쓰기는 속으로 간다')
        e.play = boom
        self.assertIsNone(p.play('a'), '속의 메서드를 갈아 끼워도 퓨즈가 지킨다')
        p.play = lambda x: 'new ' + x
        self.assertEqual(p.play('a'), 'new a')

    def test_error_budget_skips_scattered_errors_but_stops_a_loop(self):
        t = [0.0]
        b = ErrorBudget(window=10, same_limit=4, total_limit=40, clock=lambda: t[0])
        self.assertTrue(all(b.allow('story:%d' % i) for i in range(30)), '서로 다른 줄 30개는 건너뛴다')
        t[0] = 100
        results = [b.allow('loop:1') for _ in range(5)]
        self.assertEqual(results, [True] * 4 + [False], '같은 줄 다섯 번째에 멈춘다')
        t[0] = 200
        self.assertFalse(all(b.allow('x:%d' % i) for i in range(41)), '전체가 무너지면 멈춘다')

    def test_wait_seconds_and_as_dict_survive_garbage(self):
        for bad in (float('nan'), float('inf'), -float('inf'), None, 'abc', [], object()):
            v = wait_seconds(bad, 0, 6, 1.0)
            self.assertTrue(0 <= v <= 6 and not math.isnan(v), (bad, v))
        self.assertEqual(wait_seconds(1e9, 0, 6), 6)
        self.assertEqual(wait_seconds(-3, 0, 6), 0)
        for bad in (None, 'garbage', b'x', 3, [1, 2], object()):
            self.assertEqual(as_dict(bad), {}, bad)
        self.assertEqual(as_dict([('a', 1)]), {'a': 1})


class HealthyTests(unittest.TestCase):

    def test_healthy_game_reaches_the_end_with_no_errors(self):
        s = play()
        self.assertTrue(s.alive, s.verdict())
        self.assertEqual(s.escaped, [])
        self.assertEqual(s.ns['mia_guard'].report(), [], '멀쩡할 때는 퓨즈가 한 번도 안 터진다')
        self.assertIsNotNone(s.ns['part_start'])


class DeathWithoutFuseTests(unittest.TestCase):
    """고치기 전(퓨즈 없음·옛 오류 규칙): 핫 함수 하나가 고장 나면 몇 초 만에 멈춘다."""

    def assertDies(self, fault, **kw):
        s = play(fault, guard=False, policy='old', **kw)
        self.assertFalse(s.alive, '고장을 넣었는데 죽지 않음 — 시험이 고장을 못 넣고 있다')
        return s

    def test_broken_sound_tick_kills_the_game(self):
        s = self.assertDies(cue_tick_broken)
        self.assertLess(s.now - 1000, 2.0, '소리 틱 고장 → 2초 안에 오류 화면')

    def test_broken_clock_kills_the_game(self):
        self.assertDies(clock_broken)

    def test_broken_sound_engine_kills_the_game(self):
        self.assertDies(cue_engine_broken)

    def test_broken_screens_kill_the_game(self):
        self.assertDies(screens_broken)

    def test_broken_character_callback_kills_the_game(self):
        self.assertDies(character_callback_broken)

    def test_nan_wait_traps_the_player_in_hard_pause(self):
        """고치기 전 label mia_jolt: renpy.pause(mia_jolt_hush(...), hard=True) — 값을 그대로 넣었다."""
        s = Stage(install_guard=False)
        random_nan(s)
        s.start()
        s.run('mia_jolt.rpy', lambda: s.ns['renpy'].pause(s.ns['mia_jolt_hush']('prologue', 1.0, 3.2), hard=True))
        self.assertIsNotNone(s.hung, '깨진 값이 못 건너뛰는 pause 에 들어가 갇힌다')


class SurviveWithFuseTests(unittest.TestCase):
    """고친 뒤: 같은 고장에서도 끝까지 간다."""

    def assertSurvives(self, fault, when='before', **kw):
        s = play(fault, when=when, **kw)
        self.assertTrue(s.alive, s.verdict())
        self.assertIsNotNone(s.ns['part_start'], '시계는 언제나 시작한다')
        return s

    def test_sound_device_dead(self):
        self.assertSurvives(sound_device_dead)

    def test_sound_engine_broken(self):
        s = self.assertSurvives(cue_engine_broken, when='after')
        self.assertTrue(s.ns['mia_guard'].tripped(), '소리 엔진 퓨즈가 끊겼다')
        self.assertIn('[오류]', s.log_text(), '끊긴 것은 관찰 오류.txt 에 남는다')

    def test_sound_tick_broken(self):
        s = self.assertSurvives(cue_tick_broken)
        self.assertLess(len(s.escaped), 5, '틱은 세 번 실패한 뒤 끊겨 더는 처리기로 가지 않는다')

    def test_clock_broken(self):
        self.assertSurvives(clock_broken)

    def test_director_methods_broken(self):
        self.assertSurvives(director_methods_broken, when='after')

    def test_director_settings_corrupt(self):
        s = self.assertSurvives(director_settings_corrupt)
        self.assertEqual(s.escaped, [], '선택지·시계는 기본값으로 그려진다')

    def test_screens_broken(self):
        self.assertSurvives(screens_broken)

    def test_persistent_corrupt(self):
        s = self.assertSurvives(persistent_corrupt)
        self.assertIsInstance(s.ns['persistent'].mia_jolts, dict, '깨진 저장값은 고쳐서 다시 쓴다')

    def test_random_nan_never_reaches_hard_pause(self):
        s = self.assertSurvives(random_nan)
        hard = [d for d, h in s.pauses if h]
        self.assertTrue(hard)
        self.assertTrue(all(isinstance(d, float) and 0 <= d <= 6 for d in hard), hard)

    def test_logger_broken(self):
        self.assertSurvives(logger_broken, when='after')

    def test_character_callback_broken(self):
        self.assertSurvives(character_callback_broken, when='after')

    def test_everything_broken_at_once(self):
        s = self.assertSurvives(everything_at_once, when='after')
        self.assertGreater(len(s.ns['mia_guard'].tripped()), 3, '여러 퓨즈가 끊긴 채로도 끝까지 갔다')

    def test_fast_reader_with_broken_sound(self):
        """대사를 빨리 넘기는 사람(줄마다 0.05초) — 오류가 몰려도 같은 줄이 아니면 멈추지 않는다."""
        self.assertSurvives(cue_engine_broken, when='after', read_seconds=0.05)

    def test_start_story_survives_broken_first_step(self):
        """start_story 의 첫 단계(cue.reset)가 고장 나도 시계·기록은 시작하고 나머지 단계도 한다."""
        s = Stage()
        s.start()
        s.real('cue').reset = boom
        s.ns['mia_apply_bus'] = boom          # 소리 엔진 프록시 밖의 단계도
        s.real('screen_director').begin = boom
        s.run('mia_story.rpy', s.ns['start_story'])
        self.assertEqual(s.escaped, [], 'start_story 밖으로 예외가 나가지 않는다')
        self.assertIsNotNone(s.ns['part_start'])
        self.assertIn('mia_clock', s.ns['renpy'].stage.screens, '시계 화면은 띄운다')
        self.assertIn('mia_watch', s.ns['renpy'].stage.screens)

    def test_sound_device_comes_back(self):
        """소리 장치가 20초 끊겼다가 돌아오면 퓨즈도 다시 붙는다."""
        s = Stage()
        s.start()
        engine = s.real('cue')
        original = engine.play
        engine.play = boom
        for _ in range(5):
            s.ns['cue'].play('bell.normal')
        self.assertIn('cue.play', s.ns['mia_guard'].tripped())
        engine.play = original
        s.advance(31)
        s.ns['cue'].play('bell.normal')
        self.assertNotIn('cue.play', s.ns['mia_guard'].tripped())
        self.assertIn('[수리]', s.log_text())


# ------------------------------------------------------------------ 불러오기·데이터 고장
GAME_MODULES = ['mia_guard', 'mia_cue', 'mia_cue.engine', 'mia_cue.spaces', 'mia_cue.events', 'mia_cue.director',
                'mia_cue.director_ai', 'mia_letter']
# 운영체제·빌드에 따라 빠질 수 있는 표준 모듈(웹·모바일 판, OpenSSL 없는 빌드 등)
OPTIONAL_STDLIB = ['csv', 'io', 'ctypes', 'subprocess', 'shutil', 'tempfile', 'platform', 'getpass', 'hashlib', 'hmac',
                   'zlib', 'struct', 'errno', 'heapq', 'pygame_sdl2']
# 시험하지 않는 것: json·copy·os·sys·time·random·re·math·collections — Ren'Py 자체가 이것 없이는 켜지지 않는다


def boot(broken=None, corrupt=None):
    """고장을 넣은 채 켜고(init) 끝까지 걷는다. Ren'Py 에서 init 블록의 예외 = 게임이 켜지지 않음."""
    with BrokenImports(broken or {}):
        s = Stage(corrupt=corrupt)
        s.start()
        s.walk(read_seconds=0.3)
    return s


class ImportFailureTests(unittest.TestCase):
    """모듈을 못 불러와도(파일 없음·파일 깨짐·없는 모듈) 게임은 켜지고 이야기는 끝까지 간다."""

    def assertBootsAndFinishes(self, s, what):
        self.assertEqual(s.load_errors, [], '%s → 켤 때 오류(게임이 안 켜짐)' % what)
        self.assertTrue(s.alive, '%s → %s' % (what, s.verdict()))
        self.assertIsNotNone(s.ns['part_start'])

    def test_each_game_module_missing_or_corrupt(self):
        for name in GAME_MODULES:
            for exc in (ImportError, SyntaxError):
                with self.subTest(name, error=exc.__name__):
                    s = boot({name: exc})
                    self.assertBootsAndFinishes(s, '%s %s' % (name, exc.__name__))
                    failed = [n for n, _ in s.ns['mia_import_failures']]
                    self.assertTrue(failed, '실패가 기록되지 않음')
                    self.assertIn('불러오지 못했어요', s.log_text(), '관찰 오류.txt 에 남는다')

    def test_each_optional_stdlib_module_missing(self):
        for name in OPTIONAL_STDLIB:
            with self.subTest(name):
                self.assertBootsAndFinishes(boot({name: ImportError}), name)

    def test_whole_python_packages_folder_gone(self):
        """압축을 반만 풀었거나 백신이 python-packages 를 통째로 치운 경우."""
        s = boot({m: ImportError for m in ('mia_guard', 'mia_cue', 'mia_letter')})
        self.assertBootsAndFinishes(s, 'python-packages 전체')
        self.assertEqual(sorted({n.split('.')[0] for n, _ in s.ns['mia_import_failures']}), ['mia_cue', 'mia_guard', 'mia_letter'])

    def test_everything_optional_gone_at_once(self):
        broken = {m: ImportError for m in OPTIONAL_STDLIB}
        broken.update({m: SyntaxError for m in ('mia_guard', 'mia_cue', 'mia_letter')})
        self.assertBootsAndFinishes(boot(broken), '전부')

    def test_letter_module_missing_skips_letter_only(self):
        s = boot({'mia_letter': ImportError})
        self.assertBootsAndFinishes(s, 'mia_letter')
        self.assertEqual(s.ns['MIA_LETTER_NAME'], '언니에게.mia')
        self.assertFalse(list(Path(s.tmp.name).glob('*.mia')), '편지 모듈이 없으면 편지는 남기지 않는다')

    def test_missing_subprocess_does_not_pretend_to_succeed(self):
        """없는 subprocess 는 「성공한 척」하지 않고 쓰는 순간 실패한다 → 메모장 띄우기가 게임 화면 메모장으로 넘어간다."""
        s = boot({'subprocess': ImportError})
        with self.assertRaises(ImportError):
            s.ns['_memo_sp'].Popen(['x'])

    def test_init_blocks_import_game_and_optional_modules_only_through_mia_import(self):
        """init 블록에서 게임 모듈·선택 모듈을 그냥 import 하면, 그 모듈이 없을 때 게임이 안 켜진다."""
        risky = set(OPTIONAL_STDLIB) | {'mia_guard', 'mia_cue', 'mia_letter'}
        bad = []
        for path in sorted(GAME.glob('*.rpy')):
            top = ''
            for no, line in enumerate(path.read_text(encoding='utf-8-sig').splitlines(), 1):
                if line and not line[0].isspace():
                    top = line
                if not re.match(r'^init\b.*python', top) or not line.startswith('    ') or line.startswith('     '):
                    continue    # init 블록의 맨 바깥(켤 때 바로 실행되는) 줄만 — 함수 안 import 는 쓸 때 실패
                m = re.match(r'^    (?:from\s+([\w\.]+)\s+import|import\s+(.+))', line)
                if not m:
                    continue
                names = [m.group(1)] if m.group(1) else [x.split(' as ')[0].strip() for x in m.group(2).split(',')]
                for n in names:
                    if n.split('.')[0] in risky and 'mia_import' not in line:
                        # mia_import 로 먼저 확인한 뒤 if 블록 안에서 from-import 하는 것은 괜찮다(그 줄은 들여쓰기가 더 깊다)
                        bad.append('%s:%d %s' % (path.name, no, line.strip()))
        self.assertEqual(bad, [], 'mia_import 없이 불러오는 곳')


class DataCorruptionTests(unittest.TestCase):
    """게임이 읽는 데이터 파일이 깨져도(빈 파일·반쯤 잘림·쓰레기·엉뚱한 모양) 켜지고 끝까지 간다."""

    FILES = ['audio/cues.json', 'audio/events.json', 'audio/cues_v1_defaults.json',
             'mia_director/director.json', 'mia_director/actions.json']
    KINDS = {'빈 파일': b'', '반쯤 잘림': b'{"schema": 1, "cues": {"bell.normal": {"files": [',
             '쓰레기': b'\xff\xfe\x00garbage', '엉뚱한 모양': b'[1, 2, 3]'}

    def test_every_data_file_corrupted(self):
        for path in self.FILES:
            for kind, data in self.KINDS.items():
                with self.subTest(path, kind=kind):
                    s = boot(corrupt={path: data})
                    self.assertEqual(s.load_errors, [], '켤 때 오류(게임이 안 켜짐)')
                    self.assertTrue(s.alive, s.verdict())

    def test_all_data_files_corrupted_at_once(self):
        s = boot(corrupt={p: b'' for p in self.FILES})
        self.assertEqual(s.load_errors, [])
        self.assertTrue(s.alive, s.verdict())


class SaveSafetyTests(unittest.TestCase):
    """Ren'Py 는 세이브할 때 「게임이 켜진 뒤 바뀐 store 이름」을 pickle 로 저장한다.
    그 값이 함수·람다·퓨즈·프록시면 저장할 수 없어 세이브가 실패한다 → 그런 것은 init 안에서만 바꾼다."""

    UNSAVEABLE = ('Fuse', 'SafeProxy', 'function', 'builtin_function_or_method', 'method', 'MiaNull', 'guarded')

    def changed_unsaveable(self, s):
        out = []
        for k, v in s.ns.items():
            if k in s.init_ids and s.init_ids[k] == id(v):
                continue
            if type(v).__name__ in self.UNSAVEABLE or (callable(v) and not isinstance(v, type)):
                out.append('%s (%s)' % (k, type(v).__name__))
        return sorted(out)

    def test_nothing_unsaveable_changes_after_start(self):
        s = Stage()
        s.start()
        s.walk(read_seconds=0.3)
        self.assertEqual(self.changed_unsaveable(s), [], '게임 시작 뒤 바뀐, 저장할 수 없는 store 값')

    def test_same_with_modules_missing(self):
        with BrokenImports({'mia_cue': ImportError, 'mia_guard': ImportError, 'mia_letter': ImportError}):
            s = Stage()
            s.start()
            s.walk(read_seconds=0.3)
        self.assertEqual(self.changed_unsaveable(s), [])


class TitleScreenBeforeRepairTests(unittest.TestCase):
    """타이틀 화면의 「설정」(ShowMenu("preferences"))은 mia_self_repair(start_callback)보다 먼저 열릴 수 있다 —
    즉 세션을 시작하기 전(자체 수리 전)에도 깨진 persistent 값을 직접 맞닥뜰 수 있는 함수들."""

    def test_bus_values_survive_corrupt_type_before_self_repair(self):
        s = Stage()   # .start() 를 부르지 않음 — 자체 수리가 아직 돌지 않은 상태
        s.ns['persistent'].mia_bus = 'garbage'
        s.ns['persistent'].mia_bus_mute = 123
        self.assertEqual(s.ns['mia_bus_values'](), s.ns['MIA_BUS_DEFAULT'])
        self.assertEqual(s.ns['mia_bus_muted'](), {})

    def test_letter_store_survives_corrupt_type_before_self_repair(self):
        s = Stage()
        s.ns['persistent'].mia_letter_extra = 'garbage'
        self.assertEqual(s.ns['_mia_letter_store'](), [])


class EndingWithDamagedLetterTests(unittest.TestCase):
    """우선순위: 손상된 편지가 있어도 엔딩은 끝까지 간다 — mia_leave_letter() 자체(퓨즈를 걷어낸 맨 함수)가 살아남는지."""

    def test_leave_letter_survives_a_truncated_v3_file_on_disk(self):
        """예전 엔딩이 남긴 편지가 디스크에서(또는 악의적으로) 짤려 있어도, 다음 엔딩에서 또 터지지 않는다.
        mia_letter.header() 가 짧은 v2·v3 머리말에 struct.error 를 던지던 버그의 회귀 시험."""
        s = Stage(install_guard=False)   # 퓨즈가 가리지 않게 — 맨 함수 자체를 본다
        s.start()
        letter = Path(s.tmp.name) / '언니에게.mia'
        letter.write_bytes(b"MIA\x1a" + bytes([3]) + b"\x00" * 30)   # >=20바이트, 84바이트 v3 머리말엔 못 미침
        s.ns['persistent'].mia_letter_written = True
        s.ns['persistent'].mia_letter_digest = None   # 예전 판 저장(digest 필드가 생기기 전)을 흉내
        path = s.ns['mia_leave_letter'](open_it=False, word='계란말이')
        self.assertIsNotNone(path, '손상된 편지 때문에 새 편지를 남기지 못했다')
        self.assertTrue(Path(path).exists())


class SelfRepairTests(unittest.TestCase):

    def test_interrupted_save_is_kept_for_the_repairman(self):
        """게임이 켤 때 끊긴 저장(.tmp)을 지우지 않고 옆으로 치운다 — 원래 편지가 상했으면 MIA 수리기사가 쓴다."""
        s = Stage()
        tmp = Path(s.tmp.name) / '언니에게.mia.tmp'
        tmp.write_bytes(b'MIA\x1a partial')
        s.start()
        self.assertFalse(tmp.exists())
        kept = list(Path(s.tmp.name).glob('언니에게.mia.끊긴저장-*'))
        self.assertEqual(len(kept), 1)
        self.assertEqual(kept[0].read_bytes(), b'MIA\x1a partial')


class FallbackParityTests(unittest.TestCase):
    """대체물 안의 글자·기본값이 진짜 모듈과 같은지 — 한쪽만 고치면 깨진다."""

    def setUp(self):
        self.s = Stage()

    def test_director_fallback_matches_director_py(self):
        from mia_cue import director
        self.assertEqual(self.s.ns['MIA_DIRECTOR_SCENES'], director.SCENES)
        self.assertEqual(self.s.ns['MIA_DIRECTOR_DEFAULTS'], director.DEFAULTS)

    def test_letter_fallback_texts_match_mia_letter_py(self):
        import mia_letter
        fb = self.s.ns['MiaLetterUnavailable']
        for k in ('NAME', 'MARK', 'KEY_NAME', 'BACKUP_SUFFIX', 'BROKEN_TEXT', 'NOT_FOUND_TEXT', 'WORD_TEXT',
                  'WRONG_WORD_TEXT', 'WRONG_WORD_RETRY'):
            self.assertEqual(getattr(fb, k), getattr(mia_letter, k), k)

    def test_letter_fallback_refuses_politely(self):
        fb = self.s.ns['MiaLetterUnavailable']()
        self.assertFalse(fb.is_word_locked('x'))
        with self.assertRaises(self.s.ns['MiaFallbackError']):
            fb.write_text('x', 'y')

    def test_null_is_quiet(self):
        n = self.s.ns['MiaNull']()
        self.assertFalse(n)
        self.assertEqual(list(n.active.values()), [])
        self.assertNotIn('a', n.cues)
        self.assertFalse(n.play('bell.normal', gain=1)(1, 2).anything)
        with n.whatever() as m:
            self.assertEqual(len(m), 0)


class NoEndlessLoopTests(unittest.TestCase):
    """대본 안의 while — 입력이 고장 나도 끝나는가."""

    ESCAPE = re.compile(r'if\s+_return\s+is\s+None\s*:\s*\n\s+(?:jump\s+\w+|return\b|\$\s*(\w+)\(\))')

    def story_loops(self):
        """(파일, 줄, 조건, 반복 몸통) — label 안의 while 만."""
        loops = []
        for path in sorted(GAME.glob('*.rpy')):
            lines = path.read_text(encoding='utf-8-sig').splitlines()
            top = ''
            for i, line in enumerate(lines):
                if line and not line[0].isspace():
                    top = line.split()[0]
                m = re.match(r'^(\s+)while\s+(.+):\s*$', line)
                if m and top == 'label':
                    ind, body = len(m.group(1)), []
                    for nxt in lines[i + 1:]:
                        if nxt.strip() and len(nxt) - len(nxt.lstrip()) <= ind:
                            break
                        body.append(nxt)
                    loops.append((path.name, i + 1, m.group(2), '\n'.join(body)))
        return loops

    def test_every_story_loop_ends_even_if_input_breaks(self):
        """반복은 ① 횟수 상한이 있거나 ② 「취소」로 빠져나가는 길이 있어야 한다.
        ②의 탈출구가 함수라면 그 함수가 고장 나도 동작해야 한다(퓨즈의 대체값이 끄기)."""
        guarded = (GAME / 'mia_guard.rpy').read_text(encoding='utf-8')
        loops = self.story_loops()
        self.assertGreaterEqual(len(loops), 4)
        bad = []
        for fname, no, cond, body in loops:
            if re.search(r'\w+\s*<\s*\d+', cond):
                continue
            esc = self.ESCAPE.search(body)
            if esc is None:
                bad.append('%s:%d while %s — 상한도 탈출구도 없음' % (fname, no, cond))
            elif esc.group(1) and not re.search(r'\("%s",\s*lambda: renpy\.quit\(\)\)' % esc.group(1), guarded):
                bad.append('%s:%d 탈출구 %s() 가 고장 나면 갇힘' % (fname, no, esc.group(1)))
        self.assertEqual(bad, [], '입력이 고장 나면 영원히 도는 반복')

    def test_word_loop_gives_up_after_five_and_leaves_unlocked_letter(self):
        body = (GAME / 'mia_closing.rpy').read_text(encoding='utf-8')
        label = body[body.index('label mia_letter_word:'):body.index('## ---------- 마지막 목소리')]
        self.assertRegex(label, r'while not _mia_w and _mia_ask < 5:')
        self.assertRegex(label, r'if not _mia_w:\n(?:.*\n){1,4}\s+return ""')


if __name__ == '__main__':
    unittest.main()
