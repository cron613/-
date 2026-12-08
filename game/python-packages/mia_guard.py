"""mia_guard — 함수 하나가 고장 나도 이야기는 끝까지 가게 하는 안전장치. 표준 라이브러리만 쓴다.

왜 필요한가
    Ren'Py 는 초당 수십 번 부르는 함수(소리 틱, 시계, 건너뛰기 감시, 선택지 시간…)가 예외를 내면
    그때마다 오류 처리기로 간다. MIA 의 처리기는 10초 안에 오류가 계속되면 오류 화면을 띄우므로,
    "핫" 함수 하나가 고장 나면 몇 초 만에 게임이 멈춘다 — 핫 코드가 데스 코드가 된다.

무엇을 하나
    Fuse        함수 하나를 감싼다. 연달아 limit 번 실패하면 끊어져(tripped) 더는 부르지 않고 대체값을 준다.
                cooldown 초마다 한 번 다시 시도해, 잠깐 끊겼던 것(소리 장치 등)은 저절로 돌아온다.
    Guard       퓨즈 모음 + 기록. wrap() · proxy() · call().
    SafeProxy   객체(소리 엔진 cue 등)의 메서드 호출을 모두 퓨즈로 감싼다. 값 읽기·쓰기는 그대로.
    ErrorBudget 오류 처리기가 「건너뛰고 계속」과 「멈춤」을 고르는 기준.
                같은 줄이 짧은 시간에 계속 터질 때만 멈춘다(진짜 무한 반복). 다른 줄들이 하나씩 터지는 건 건너뛴다.
    wait_seconds / as_dict  깨진 값(NaN·무한대·문자열·None)을 안전한 값으로.
"""
import functools
import math
import time
import types
from collections import deque

_CALLS = (types.MethodType, types.FunctionType, types.BuiltinFunctionType, types.BuiltinMethodType, functools.partial)

__all__ = ['Fuse', 'Guard', 'SafeProxy', 'ErrorBudget', 'wait_seconds', 'as_dict']


class Fuse:
    """함수 하나를 지키는 퓨즈.

    closed  : 정상. 부른다.
    tripped : 연달아 limit 번 실패. 부르지 않고 fallback 을 돌려준다(cooldown 초마다 한 번만 다시 시도).
    """

    def __init__(self, name, fn, fallback=None, limit=3, cooldown=30.0, clock=time.monotonic, log=None, strict=False, on_error=None, passthrough=()):
        self.name, self.fn, self.fallback = name, fn, fallback
        self.limit, self.cooldown, self.clock = max(1, int(limit)), float(cooldown), clock
        self.log, self.strict = log, strict
        self.on_error = on_error
        self.passthrough = passthrough
        self.failures = 0          # 연달아 실패한 수
        self.total_failures = 0
        self.calls = 0
        self.tripped_at = None
        self.last_error = None
        self.__name__ = getattr(fn, '__name__', name)
        self.__doc__ = getattr(fn, '__doc__', None)
        self.__wrapped__ = fn

    @property
    def tripped(self):
        return self.tripped_at is not None

    def _value(self, args, kwargs):
        fb = self.fallback
        return fb(*args, **kwargs) if callable(fb) else fb

    def _say(self, kind, exc=None):
        if self.log is None:
            return
        try:
            self.log(kind, self.name, exc, self)
        except Exception:
            pass   # 기록이 고장 나도 퓨즈는 계속 일한다

    def __call__(self, *args, **kwargs):
        if self.tripped:
            if self.clock() - self.tripped_at < self.cooldown:
                return self._value(args, kwargs)
            self.tripped_at = self.clock()    # 다시 시도하는 동안에도 끊긴 상태 유지(실패하면 다시 cooldown)
        self.calls += 1
        try:
            result = self.fn(*args, **kwargs)
        except self.passthrough:
            raise
        except Exception as exc:
            if self.on_error is not None:
                try:
                    self.on_error(self.name, exc)
                except Exception:
                    pass
            if self.strict:
                raise
            self.failures += 1
            self.total_failures += 1
            self.last_error = exc
            if self.total_failures == 1:
                self._say('fail', exc)
            if self.tripped:
                self.tripped_at = self.clock()
            elif self.failures >= self.limit:
                self.tripped_at = self.clock()
                self._say('trip', exc)
            return self._value(args, kwargs)
        if self.tripped:
            self._say('recover')
        self.failures = 0
        self.tripped_at = None
        return result

    def reset(self):
        self.failures = 0
        self.tripped_at = None


class Guard:
    """퓨즈 모음. log(kind, name, exc, fuse) — kind: fail(처음 실패) · trip(끊김) · recover(돌아옴)."""

    def __init__(self, log=None, limit=3, cooldown=30.0, clock=time.monotonic, strict=False, on_error=None, passthrough=()):
        self.log, self.limit, self.cooldown, self.clock, self.strict = log, limit, cooldown, clock, strict
        self.on_error = on_error
        self.passthrough = passthrough
        self.fuses = {}

    def wrap(self, name, fn, fallback=None, limit=None, cooldown=None):
        """fn 을 퓨즈로 감싼다. 이미 감싼 것을 또 감싸지 않는다."""
        if isinstance(fn, Fuse):
            return fn
        fuse = Fuse(name, fn, fallback=fallback,
                    limit=self.limit if limit is None else limit,
                    cooldown=self.cooldown if cooldown is None else cooldown,
                    clock=self.clock, log=self.log, strict=self.strict,
                    on_error=self.on_error, passthrough=self.passthrough)
        self.fuses[name] = fuse
        return fuse

    def call(self, name, fn, *args, **kwargs):
        """한 번 부르기. 같은 name 이면 같은 퓨즈를 쓴다. fallback 은 None."""
        fuse = self.fuses.get(name)
        if fuse is None or fuse.fn is not fn:
            fuse = self.wrap(name, fn)
        return fuse(*args, **kwargs)

    def proxy(self, target, name, fallbacks=None):
        return SafeProxy(self, target, name, fallbacks or {})

    def tripped(self):
        return sorted(n for n, f in self.fuses.items() if f.tripped)

    def report(self):
        """(이름, 실패 수, 끊김 여부, 마지막 오류) — 실패가 있었던 것만."""
        return [(n, f.total_failures, f.tripped, repr(f.last_error))
                for n, f in sorted(self.fuses.items()) if f.total_failures]


class SafeProxy:
    """target 의 메서드 부르기를 메서드마다 퓨즈로 감싼다. 값(속성)은 그대로 읽고 쓴다."""

    __slots__ = ('_guard', '_target', '_name', '_fallbacks', '_cache')

    def __init__(self, guard, target, name, fallbacks):
        object.__setattr__(self, '_guard', guard)
        object.__setattr__(self, '_target', target)
        object.__setattr__(self, '_name', name)
        object.__setattr__(self, '_fallbacks', fallbacks)
        object.__setattr__(self, '_cache', {})

    def __getattr__(self, attr):
        target = object.__getattribute__(self, '_target')
        value = getattr(target, attr)
        # 메서드·함수만 감싼다. 값(사전·목록·빈 것 MiaNull 처럼 부를 수도 있는 물건)은 그대로 — `x in cue.cues` 가 되도록
        if attr.startswith('__') or not isinstance(value, _CALLS):
            return value
        cache = object.__getattribute__(self, '_cache')
        fuse = cache.get(attr)
        if fuse is None:
            # 부를 때마다 target 에서 메서드를 새로 찾는다 — 누가 target.method 를 갈아 끼워도 그것을 부른다
            def call(*args, **kwargs):
                return getattr(target, attr)(*args, **kwargs)
            call.__name__ = attr
            guard = object.__getattribute__(self, '_guard')
            fuse = guard.wrap('%s.%s' % (object.__getattribute__(self, '_name'), attr), call,
                              fallback=object.__getattribute__(self, '_fallbacks').get(attr))
            cache[attr] = fuse
        return fuse

    def __setattr__(self, attr, value):
        setattr(object.__getattribute__(self, '_target'), attr, value)

    def __repr__(self):
        return '<SafeProxy %s>' % object.__getattribute__(self, '_name')


class ErrorBudget:
    """오류 처리기용: 이 오류를 건너뛸까(True), 멈출까(False)?

    같은 자리(파일:줄)가 window 초 안에 same_limit 번을 넘게 터지면 → 멈춤 (무한히 같은 줄을 건너뛰는 것을 막는다)
    서로 다른 자리라도 window 초 안에 total_limit 번을 넘으면 → 멈춤 (게임 전체가 무너진 것)
    그 밖에는 건너뛰고 계속.
    """

    def __init__(self, window=10.0, same_limit=4, total_limit=40, clock=time.monotonic):
        self.window, self.same_limit, self.total_limit, self.clock = window, same_limit, total_limit, clock
        self.events = deque()

    def allow(self, where):
        now = self.clock()
        self.events.append((now, where))
        while self.events and now - self.events[0][0] >= self.window:
            self.events.popleft()
        same = sum(1 for _, w in self.events if w == where)
        return same <= self.same_limit and len(self.events) <= self.total_limit


def wait_seconds(value, lo=0.0, hi=6.0, default=1.0):
    """기다릴 시간을 lo~hi 로. 숫자가 아니거나 NaN·무한대면 default. (못 건너뛰는 pause 에 넣기 전에)"""
    try:
        v = float(value)
    except (TypeError, ValueError, OverflowError):
        v = default
    if math.isnan(v) or math.isinf(v):
        v = default
    return max(lo, min(hi, v))


def as_dict(value):
    """persistent 에 저장된 값이 깨져(None·문자열·목록) 있어도 dict 로."""
    if isinstance(value, dict):
        return value
    try:
        return dict(value) if value is not None and not isinstance(value, (str, bytes)) else {}
    except Exception:
        return {}
