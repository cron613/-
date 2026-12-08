## MIA 대체물 — 무엇을 불러오지 못해도 게임은 켜진다.
##
## init 블록 안의 import 가 실패하면(파일이 없음·깨짐·축제 컴퓨터의 Ren'Py 에 없는 모듈) Ren'Py 는 게임을 켜지도 못하고
## 오류 화면을 띄운다. 이 단계는 오류 처리기·퓨즈가 받아 줄 수 없다.
## 그래서 import 는 mia_import() 로 하고, 실패하면 그 자리를 아래 대체물로 채운다.
##   - 소리 엔진·사건·화면 감독 AI → MiaNull (무엇을 해도 조용한 빈 것 — 소리 없이 진행)
##   - 화면 감독 설정 → 기본 화면 (MIA_DIRECTOR_SCENES·MIA_DIRECTOR_DEFAULTS = director.py 와 같아야 한다)
##   - 편지 → MiaLetterUnavailable (편지만 안 남고 이야기는 끝까지)
##   - 퓨즈 → 아주 작은 대체 퓨즈
## 이 파일은 python-packages 를 하나도 쓰지 않는다. 그래서 그 폴더가 통째로 없어도 돈다.
## 무엇이 빠졌는지는 「관찰 오류.txt」에 [오류] 로 남는다.
## 시험: tests/test_chaos.py ImportFailureTests · DataCorruptionTests

init -995 python:
    import sys as _mf_sys

    mia_import_failures = []      # (모듈, 무엇이) — 기록(mia_log)이 생기기 전에 난 것은 여기 모아 둔다

    class MiaFallbackError(Exception):
        """대체물이 대신하는 기능을 쓰려 했을 때."""

    def _mia_import_note(name, exc):
        what = "%s: %s" % (type(exc).__name__, exc)
        mia_import_failures.append((name, what))
        log = globals().get("mia_log")
        if log is not None:
            try:
                log("오류", "%s 을(를) 불러오지 못했어요." % name, ["무엇이: " + what],
                    did="그 기능은 빼고 게임을 켰어요. 이야기는 끝까지 진행돼요.",
                    check="game/python-packages 가 온전한지 (설정 › 기록 › 「파일 검사」)")
            except Exception:
                pass

    def mia_import(name, fallback=None):
        """import 를 해 본다. 실패하면(ImportError·SyntaxError·그 모듈 안에서 난 무엇이든) fallback 을 돌려준다."""
        try:
            __import__(name)
            return _mf_sys.modules[name]
        except Exception as exc:
            for k in [k for k in _mf_sys.modules if k == name or k.startswith(name + ".")]:
                _mf_sys.modules.pop(k, None)     # 반쯤 불러온 것을 남기지 않는다
            _mia_import_note(name, exc)
            return fallback

    class MiaMissingModule(object):
        """불러오지 못한 모듈 대신. 켤 때는 조용하고, 무엇이든 꺼내 쓰는 순간 ImportError.
        → 쓰는 자리의 try/except(메모장 띄우기 실패 → 게임 화면 메모장 등)가 원래대로 받는다.
        MiaNull 과 달리 「성공한 척」을 하지 않는다."""
        def __init__(self, name):
            object.__setattr__(self, "_name", name)
        def __getattr__(self, attr):
            if attr.startswith("__"):
                raise AttributeError(attr)
            raise ImportError("%s 을(를) 불러오지 못해 %s 을(를) 쓸 수 없어요." % (object.__getattribute__(self, "_name"), attr))
        def __bool__(self):
            return False
        __nonzero__ = __bool__
        def __repr__(self):
            return "<없는 모듈 %s>" % object.__getattribute__(self, "_name")

    class MiaNull(object):
        """무엇을 해도 조용한 빈 것. 부르면 빈 것, 꺼내면 빈 것, 돌리면 아무것도 없음, 참거짓은 거짓."""
        def __init__(self, *args, **kwargs):
            pass
        def __call__(self, *args, **kwargs):
            return MiaNull()
        def __getattr__(self, name):
            if name.startswith("__"):
                raise AttributeError(name)
            return MiaNull()
        def __iter__(self):
            return iter(())
        def __len__(self):
            return 0
        def __bool__(self):
            return False
        __nonzero__ = __bool__
        def __contains__(self, item):
            return False
        def __getitem__(self, key):
            return MiaNull()
        def __setitem__(self, key, value):
            pass
        def __enter__(self):
            return self
        def __exit__(self, *exc):
            return False
        def __float__(self):
            return 0.0
        def __int__(self):
            return 0
        def __repr__(self):
            return "<MiaNull>"

    ## ---- 화면 감독: director.py 와 같은 기본 화면 (tests/test_chaos.py 가 맞춰 본다)
    MIA_DIRECTOR_SCENES = [("prologue", "프롤로그"), ("lab", "연구실"), ("memory", "과거 · 부엌"),
                           ("phone", "통화"), ("corridor", "복도"), ("eden", "에덴"), ("tail", "여백")]
    MIA_DIRECTOR_DEFAULTS = dict(dialogue_x=.13, dialogue_y=.75, dialogue_w=.74, dialogue_h=.22,
                                 padding=24, text_size=26, name_size=28, line_spacing=8,
                                 box_opacity=.72, text_color="#EEEEEE", name_color="#FFFFFF",
                                 box_color="#101010", show_name=True, show_clock=True,
                                 clock_x=.98, clock_y=.035, clock_size=22, clock_color="#999999",
                                 choice_x=.5, choice_y=.45, choice_size=26, choice_spacing=18,
                                 background="", overlay="", overlay_opacity=.3, dim=0.,
                                 fit="cover", quick_menu=False)

    class MiaFallbackDirectorDocument(object):
        """화면 감독 설정을 못 불러왔을 때: 모든 장면이 기본 화면. 편집 기능은 조용히 아무것도 안 한다."""
        def __init__(self, source=None):
            self.document = {"scenes": dict((k, dict(MIA_DIRECTOR_DEFAULTS)) for k, _ in MIA_DIRECTOR_SCENES)}
            self.selected = "prologue"
            self.undo_stack, self.redo_stack = [], []
            self.dirty = False
        @property
        def settings(self):
            return self.document["scenes"].get(self.selected) or dict(MIA_DIRECTOR_DEFAULTS)
        def __getattr__(self, name):
            if name.startswith("__"):
                raise AttributeError(name)
            return MiaNull()

    ## ---- 편지: mia_letter.py 를 못 불러왔을 때 (글자는 mia_letter.py 와 같아야 한다 — 시험이 맞춰 본다)
    class MiaLetterUnavailable(object):
        NAME = "언니에게.mia"
        MARK = "답장은 이 줄 아래에 쓰면 전해집니다."
        KEY_NAME = "관찰자의 열쇠.key"
        BACKUP_SUFFIX = ".bak"
        BROKEN_TEXT = "파일이 손상되었습니다."
        NOT_FOUND_TEXT = "를 찾을 수 없습니다."
        WORD_TEXT = "이 편지는 둘만 아는 말로 잠겨 있습니다."
        WRONG_WORD_TEXT = "말이 맞지 않습니다."
        WRONG_WORD_RETRY = "말이 맞지 않습니다. 다시 적어 주세요."

        class MiaFormatError(ValueError):
            pass
        MiaWordError = MiaFormatError
        MiaLockedError = MiaFormatError

        def is_word_locked(self, path):
            return False
        def looks_valid(self, path):
            return False
        def __getattr__(self, name):
            if name.startswith("__"):
                raise AttributeError(name)
            def unavailable(*args, **kwargs):
                raise MiaFallbackError("편지 모듈(mia_letter)을 불러오지 못해 %s 을(를) 할 수 없어요." % name)
            return unavailable

    ## ---- 퓨즈: mia_guard.py 를 못 불러왔을 때의 아주 작은 대체 (끊기·다시 시도 없이 실패만 삼킨다)
    class MiaFallbackGuard(object):
        def __init__(self, *args, **kwargs):
            self.fuses = {}
            self.passthrough = kwargs.get("passthrough", ())
        def wrap(self, name, fn, fallback=None, **kwargs):
            def guarded(*args, **kw):
                try:
                    return fn(*args, **kw)
                except self.passthrough:
                    raise
                except Exception:
                    return fallback(*args, **kw) if callable(fallback) else fallback
            guarded.__name__ = getattr(fn, "__name__", name)
            guarded.__wrapped__ = fn
            self.fuses[name] = guarded
            return guarded
        def call(self, name, fn, *args, **kwargs):
            return self.wrap(name, fn)(*args, **kwargs)
        def proxy(self, target, name, fallbacks=None):
            return target
        def tripped(self):
            return []
        def report(self):
            return []

    class MiaFallbackErrorBudget(object):
        """같은 줄이 10초에 다섯 번째로 터지면 멈춘다(그 밖에는 건너뛴다)."""
        def __init__(self, window=10.0, same_limit=4, total_limit=40, clock=None):
            import time as _t
            self.window, self.same_limit, self.total_limit = window, same_limit, total_limit
            self.clock, self.events = clock or _t.time, []
        def allow(self, where):
            now = self.clock()
            self.events = [(t, w) for t, w in self.events if now - t < self.window] + [(now, where)]
            return sum(1 for _, w in self.events if w == where) <= self.same_limit and len(self.events) <= self.total_limit

    def mia_fallback_wait_seconds(value, lo=0.0, hi=6.0, default=1.0):
        try:
            v = float(value)
        except Exception:
            v = default
        if v != v or v in (float("inf"), float("-inf")):
            v = default
        return max(lo, min(hi, v))

    def mia_fallback_as_dict(value):
        return value if isinstance(value, dict) else {}


init -39 python:
    ## 기록(mia_log, init -40)이 생기기 전에 실패한 import 를 이제 남긴다
    for _mf_name, _mf_what in list(mia_import_failures):
        try:
            mia_log("오류", "%s 을(를) 불러오지 못했어요." % _mf_name, ["무엇이: " + _mf_what],
                    did="그 기능은 빼고 게임을 켰어요. 이야기는 끝까지 진행돼요.",
                    check="game/python-packages 가 온전한지 (설정 › 기록 › 「파일 검사」)")
        except Exception:
            pass
