## MIA 기록 — 저장 폴더의 「관찰 오류.txt」에 무슨 일이 있었는지 친절하고 자세하게 남긴다.
##
## 남기는 것: 게임을 켠 환경, 자체 수리, 메모장을 여는 각 단계와 결과, 편지 저장, 소리 설정 문제,
##            예상하지 못한 오류(어느 파일 몇째 줄, 몇 번째 몽, 무엇이, 게임이 어떻게 넘어갔는지), 게임을 끈 때.
## 남기지 않는 것: 둘만 아는 말, 편지 내용, 답장 내용 — 플레이어의 것이니까. (말을 몇 번 틀렸는지 같은 횟수만)
##
## 형식 (사람이 그대로 읽게)
##   ──────── 2026-12-07 14:30:12 · 게임 시작 ────────
##   14:30:12 [알림] 게임을 켰어요.
##              · Ren'Py 8.5.3 · Windows-10-10.0.19045
##   14:41:03 [주의] 메모장 프로그램이 바로 꺼졌어요.
##              → 게임 자체 메모장으로 대신 열었어요.
##              → 확인해 볼 것: …
## 단계: 알림 · 주의 · 오류 · 수리
## 파일이 512KB 를 넘으면 「관찰 오류.old.txt」로 넘기고 새로 시작한다(하나만 남김). 기록하다 실패해도 게임은 그대로 간다.

init -40 python:
    import os as _ml_os, time as _ml_t
    _ml_pf = mia_import("platform", MiaMissingModule("platform"))
    _ml_errors = mia_import("mia_errors")
    _mia_error_recorder = (_ml_errors.ErrorRecorder(lambda: config.savedir)
                           if _ml_errors is not None else None)

    def mia_record_error(name, exc=None, source="exception", filename="", line_number=0, exception_type=None):
        try:
            if _mia_error_recorder is not None:
                return _mia_error_recorder.record(name, exc, source,
                    mong=getattr(store, "mia_mong_no", 0), filename=filename,
                    line_number=line_number, exception_type=exception_type)
        except Exception:
            pass
        return False

    MIA_LOG_NAME = "관찰 오류.txt"
    MIA_LOG_MAX = 512 * 1024
    _mia_log_buffer = []          # 저장 폴더를 아직 모를 때(초기화 중) 잠시 모아 둔다
    _mia_log_session = [False]

    def mia_log_path():
        try:
            return _ml_os.path.join(config.savedir, MIA_LOG_NAME)
        except Exception:
            return None

    def _mia_log_write(text):
        path = mia_log_path()
        if not path or not config.savedir:
            _mia_log_buffer.append(text)
            return
        try:
            if _ml_os.path.exists(path) and _ml_os.path.getsize(path) > MIA_LOG_MAX:
                _ml_os.replace(path, path[:-4] + ".old.txt")
            with open(path, "a", encoding="utf-8") as f:
                if _mia_log_buffer:
                    f.write("".join(_mia_log_buffer))
                    del _mia_log_buffer[:]
                f.write(text)
        except Exception:
            pass   # 기록을 못 남겨도 게임은 멈추지 않는다

    def mia_log(level, what, details=(), did=None, check=None):
        """level: 알림·주의·오류·수리. what: 한 줄 요약. details: 덧붙일 사실들.
        did: 게임이 어떻게 대처했는지. check: 사람이 확인해 볼 것."""
        if level in ("주의", "오류"):
            try:
                import sys as _ml_sys
                caller = _ml_sys._getframe(1)
                # Guard and global exception handler already record the actual exception.
                if caller.f_code.co_name not in ("_mia_guard_log", "mia_exception_handler"):
                    mia_record_error(caller.f_code.co_name, source="log", filename=caller.f_code.co_filename,
                                     line_number=caller.f_lineno, exception_type="LoggedWarning" if level == "주의" else "LoggedError")
            except Exception:
                pass
        if isinstance(details, str):
            details = [details]
        t = _ml_t.strftime("%H:%M:%S")
        lines = ["%s [%s] %s" % (t, level, what)]
        pad = " " * 11
        for d in details or ():
            for i, part in enumerate(str(d).splitlines() or [""]):
                lines.append(pad + ("· " if i == 0 else "  ") + part)
        if did:
            lines.append(pad + "→ " + did)
        if check:
            lines.append(pad + "→ 확인해 볼 것: " + check)
        _mia_log_write("\n".join(lines) + "\n")

    def mia_log_session(title):
        _mia_log_write("\n──────── %s · %s ────────\n" % (_ml_t.strftime("%Y-%m-%d %H:%M:%S"), title))

    def mia_log_where():
        """지금 이야기의 어디쯤인지: 파일·줄·몽."""
        out = []
        try:
            fn, ln = renpy.get_filename_line()
            out.append("어디서: %s %d번째 줄" % (fn, ln))
        except Exception:
            pass
        try:
            n = getattr(store, "mia_mong_no", 0) or 0
            out.append("이야기: 제%d몽" % n if n else "이야기: 시작 전이거나 메뉴")
        except Exception:
            pass
        return out

init 995 python:
    def _mia_log_startup():
        if _mia_log_session[0]:
            return
        _mia_log_session[0] = True
        memo = bool(getattr(store, "MIA_MEMO_MODE", False))
        mia_log_session("메모장 모드 시작 (편지를 열려고 게임을 메모장으로 다시 띄움)" if memo else "게임 시작")
        facts = []
        try:
            facts.append("Ren'Py %s · %s · 파이썬 %s" % (renpy.version_only, _ml_pf.platform(), _ml_pf.python_version()))
        except Exception:
            pass
        try:
            facts.append("게임 폴더: %s" % config.basedir)
        except Exception:
            pass
        # 저장 폴더에 쓸 수 있는지 — 편지·기록이 모두 여기에 간다
        writable = False
        try:
            probe = _ml_os.path.join(config.savedir, ".mia_write_test")
            with open(probe, "w") as f:
                f.write("ok")
            _ml_os.remove(probe)
            writable = True
        except Exception:
            pass
        facts.append("저장 폴더: %s (%s)" % (config.savedir, "쓰기 가능" if writable else "쓰기 안 됨"))
        try:
            facts.append("보존된 관찰 기록 %d건 · 편지 %s" % (persistent.mia_observed or 0,
                         "있음" if _ml_os.path.exists(mia_letter_path()) else "없음"))
        except Exception:
            pass
        facts.append("배포판" if not config.developer else "개발 모드")
        mia_log("알림", "메모장 모드로 켰어요." if memo else "게임을 켰어요.", facts)
        if not writable:
            mia_log("주의", "저장 폴더에 파일을 쓸 수 없어요.",
                    did="게임은 그대로 진행돼요. 다만 저장·편지·이 기록이 남지 않을 수 있어요.",
                    check="학교 컴퓨터의 쓰기 제한(복원 프로그램, 권한)이 있는지. 게임 폴더를 바탕화면에 복사해서 실행해 보기")

    _mia_log_renderer_done = [False]

    def _mia_log_renderer():
        """화면 그리기 방식은 창이 뜬 뒤에야 안다 — 처음 한 번만."""
        if _mia_log_renderer_done[0]:
            return
        _mia_log_renderer_done[0] = True
        try:
            info = renpy.get_renderer_info()
            mia_log("알림", "화면을 그리는 방식을 정했어요.",
                    ["%s (%s)" % (info.get("renderer", "?"), info.get("resizable", "") and "창 크기 조절 가능" or "고정")],
                    check=None)
        except Exception:
            pass

    def _mia_log_quit():
        mia_log("알림", "게임을 껐어요.")

    config.start_callbacks.insert(0, _mia_log_startup)
    config.start_interact_callbacks.append(_mia_log_renderer)
    config.quit_callbacks.insert(0, _mia_log_quit)
