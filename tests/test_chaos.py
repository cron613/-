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
from chaos_harness import Stage, GAME  # noqa: E402
from mia_guard import Guard, ErrorBudget, wait_seconds, as_dict  # noqa: E402


class Boom(RuntimeError):
    pass


def boom(*a, **k):
    raise Boom('일부러 낸 고장')


def play(fault=None, guard=True, policy='new', read_seconds=0.3, when='before'):
    """고장을 넣고 대본을 끝까지 걷는다. 돌려줌: Stage."""
    stage = Stage(policy=policy)
    assert not stage.load_errors, stage.load_errors
    if fault and when == 'before':
        fault(stage)
    stage.start(install_guard=guard)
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
    cbs[:] = [boom if getattr(cb, '__name__', '') == 'cue_tick' else cb for cb in cbs]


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
        s = Stage()
        random_nan(s)
        s.start(install_guard=False)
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
