## 게임 밖으로 새어 나오는 것들
##   1. 엔딩 뒤 저장 폴더에 "언니에게.mia"를 남기고, 게임을 끈 직후에 연다. 답장·삭제를 기억한다.
##      편지는 엔딩에서 플레이어가 정한 "둘만 아는 말"로 잠기고 미아의 인장(SLH-DSA 양자내성 서명)이 찍힌다.
##      열쇠는 어디에도 저장하지 않으므로, 게임을 뜯어봐도 말을 모르면 열 수 없다.
##   2. 종료(창의 X, 하교, 종료 버튼)를 한 번은 거부한다. 8초 안에 한 번 더 누르면 나갈 수 있다.
##   3. 창 제목이 몽에 따라 조용히 바뀐다: MIA → MeeA → Mee-A → S-07 → H-01
##   + 설정 화면의 "관찰 기록 초기화" 버튼 하나로 모든 기록·저장·편지를 지운다(축제용).

default persistent.mia_letter_extra = None
default persistent.mia_letter_written = False
default persistent.mia_letter_pending = False
default persistent.mia_letter_reply = ""
default persistent.mia_letter_reply_new = False
default persistent.mia_letter_lost = False
default persistent.mia_letter_digest = None
default persistent.mia_letter_touched = False
default persistent.mia_letter_forgot = False
default persistent.mia_letter_reply_forged = False
default mia_letter_whisper = ""

init python:
    import os as _mia_os, sys as _mia_sys, time as _mia_time2
    _mia_sp = mia_import("subprocess", MiaMissingModule("subprocess"))
    ## 편지 모듈을 못 불러오면 편지만 빠진다(이야기는 끝까지) — game/mia_fallback.rpy
    _mia_letter_codec = mia_import("mia_letter") or MiaLetterUnavailable()
    _mia_authz = mia_import("mia_authz")  # 못 불러와도 편지는 그대로 동작한다(이 확인 없이도)

    # ---------- 1. 편지 ----------
    ## 엔딩을 보면 저장 폴더에 "언니에게.mia"를 쓴다. 다른 폴더는 절대 건드리지 않는다.
    ## 열리는 건 엔딩 직후가 아니라 게임을 끈 직후. 창이 닫히고 나서 편지가 뜬다.
    ## 다시 엔딩을 볼 때마다 49번째, 50번째 편지가 이어 붙는다. 그 회차의 기록(건너뛴 대사, 망설인 시간)이 들어간다.
    ## 파일 맨 아래에 답장을 쓰면 다음 편지에서 미아가 그 말을 인용한다. 편지를 지우면 그것도 안다.
    ## 파일의 수정 날짜는 이번 달 17일 17:07로 맞춘다.
    ## 편지 이름·답장 표시 줄·안내 문구는 mia_letter.py 한 곳에서만 정한다 (Go 메모장도 시험으로 맞춰 봄)
    MIA_LETTER_NAME = _mia_letter_codec.NAME
    MIA_LETTER_OLD = "언니에게.txt"   # v3.6까지 쓰던 이름. 새 편지를 쓸 때 지운다.
    MIA_REPLY_MARK = _mia_letter_codec.MARK
    MIA_LETTER_PLAIN = [
        "언니, 또 왔네.",
        "언니, 이번에도 끝까지 있어 줬어.",
        "언니, 문 닫지 마.",
        "언니, 17일이 또 왔어.",
        "언니, 계란말이 식었어.",
        "언니, 나 이제 왼손으로도 글씨 잘 써.",
        "언니.",
    ]

    def mia_letter_path():
        return _mia_os.path.join(config.savedir, MIA_LETTER_NAME)

    def mia_letter_load(word=None):
        """편지 내용(문자열). 없으면 None, 말이 없거나 틀리면 False, 깨졌으면 빈 문자열."""
        if _mia_authz is not None:
            ok, _reason = _mia_authz.check_letter_request(mia_letter_path(), config.savedir)
            if not ok:
                return None   # 기존 "파일을 찾을 수 없음" 문구와 같은 자리로 — 새 문구를 만들지 않는다
        try:
            return _mia_letter_codec.read_text(mia_letter_path(), word=word)
        except _mia_letter_codec.MiaWordError:
            return False
        except _mia_letter_codec.MiaFormatError:
            return ""
        except OSError:
            return None

    def mia_letter_needs_word():
        """이전 편지가 둘만 아는 말로 잠겨 있는가."""
        return _mia_letter_codec.is_word_locked(mia_letter_path())

    ## ---------- 한글 조합 중인 글자까지 받기 ----------
    ## Ren'Py 입력 칸은 한글을 조합하는 동안의 글자(예: 「계란말이」의 마지막 「이」)를 내용에 넣지 않고 따로 들고 있다.
    ## 그 상태에서 「적었다」/「열기」를 누르면 마지막 글자가 빠진 말로 편지가 잠겨, 메모장에서 말을 그대로 적어도 열리지 않았다.
    ## 버튼·Enter 로 말을 받을 때는 조합 중인 글자를 붙여서 돌려준다.
    def mia_ime_pending():
        try:
            ed = renpy.display.interface.text_editing
            return (getattr(ed, "text", "") or "") if ed is not None else ""
        except Exception:
            return ""

    def _mia_ime_clear():
        try:
            renpy.display.interface.text_editing = None
        except Exception:
            pass

    def mia_word_now(word):
        """지금 칸에 보이는 말(조합 중인 글자 포함)."""
        return (word or "") + mia_ime_pending()

    def mia_word_submit(word):
        """버튼 action 용: Function(mia_word_submit, word). 비어 있으면 아무것도 안 한다."""
        w = mia_word_now(word)
        _mia_ime_clear()
        return w if w.strip() else None

    def mia_word_finish(ret):
        """call screen 이 돌려준 말에, 아직 조합 중이던 글자가 남아 있으면 붙인다(Enter 로 낸 경우)."""
        if ret is None:
            return None
        w = ret + mia_ime_pending()
        _mia_ime_clear()
        return w

    def mia_letter_word_ok(word):
        if not word:
            return False
        text = mia_letter_load(word)
        return isinstance(text, str) and text != ""

    def _mia_letter_digest():
        import hashlib
        try:
            with open(mia_letter_path(), "rb") as f:
                return hashlib.sha256(f.read()).hexdigest()
        except OSError:
            return None

    def _mia_letter_mtime():
        lt = _mia_time2.localtime()
        return _mia_time2.mktime((lt.tm_year, lt.tm_mon, 17, 17, 7, 0, 0, 0, -1))

    def mia_letter_save(text, word=None, remember=True):
        """word 가 있으면 둘만 아는 말로 잠그고 미아의 인장(SLH-DSA)을 찍는다.
        remember=False: 메모장에서 저장할 때. 게임은 파일이 바뀐 것을 '답장'으로 알아채야 하므로 기억하지 않는다."""
        if _mia_authz is not None:
            ok, reason = _mia_authz.check_letter_request(mia_letter_path(), config.savedir)
            if not ok:
                raise _mia_authz.MiaAuthzError(reason)   # 부른 쪽이 이미 Exception 을 narrative-safe 하게 처리한다
        _mia_letter_codec.write_text(mia_letter_path(), text, mtime=_mia_letter_mtime(), word=word)
        try:   # 자체 수리용 예비본 (mia_repair.rpy)
            import shutil as _mia_sh
            _mia_sh.copy2(mia_letter_path(), mia_letter_path() + _mia_letter_codec.BACKUP_SUFFIX)
        except Exception:
            pass
        if remember:
            persistent.mia_letter_digest = _mia_letter_digest()
        old = _mia_os.path.join(config.savedir, MIA_LETTER_OLD)
        if _mia_os.path.exists(old):
            try:
                _mia_os.remove(old)
            except Exception:
                pass

    def _mia_letter_store():
        # is None 이 아니라 isinstance: mia_self_repair 가 고치기 전에 이 함수가 먼저 불리는 경우에도
        # .append() 가 깨진 값(글자 등) 위에서 터지지 않게.
        if not isinstance(persistent.mia_letter_extra, list):
            persistent.mia_letter_extra = []
        return persistent.mia_letter_extra

    def _mia_clean_reply(raw):
        out = "".join(ch for ch in raw if ch >= " " and ch not in "\u200b\ufeff").strip()
        out = " ".join(out.split())
        if len(out) > 40:
            out = out[:40].rstrip() + "…"
        return out

    def mia_letter_reply_signed(word):
        """답장에 언니의 서명(메모장이 자동으로 찍는 서명)이 있는가. 답장이 없으면 None."""
        try:
            return _mia_letter_codec.read_sealed(mia_letter_path(), word)[1]["reply_signed"]
        except Exception:
            return None

    def mia_letter_read_reply(word=None):
        """파일 맨 아래 답장 칸에 적힌 첫 줄을 읽는다. 없으면 None, 못 열면 빈 문자열."""
        text = mia_letter_load(word)
        if text is None:
            return None
        if not text or MIA_REPLY_MARK not in text:
            return ""
        below = text.split(MIA_REPLY_MARK, 1)[1]
        for line in below.splitlines():
            line = _mia_clean_reply(line)
            if line and not set(line) <= set("-─—=_ "):
                return line
        return ""

    _mia_letter_checked = [False]

    def mia_letter_check():
        """실행할 때 한 번: 답장이 있는지, 편지가 사라졌는지 본다."""
        if _mia_letter_checked[0] or renpy.emscripten or renpy.mobile:
            return
        _mia_letter_checked[0] = True
        if not persistent.mia_letter_written:
            return
        if mia_letter_needs_word() or (persistent.mia_letter_digest and _mia_os.path.exists(mia_letter_path())):
            # 둘만 아는 말로 잠긴 편지는 게임도 못 연다. 파일이 바뀌었는지만 안다. 읽는 건 다음 엔딩에서 말을 들은 뒤.
            if _mia_letter_digest() != persistent.mia_letter_digest:
                persistent.mia_letter_touched = True
                store.mia_letter_whisper = "답장 받았어."
            return
        reply = mia_letter_read_reply()
        if reply is None:
            persistent.mia_letter_lost = True
            store.mia_letter_whisper = "편지, 어디 갔어?"
        elif reply and reply != persistent.mia_letter_reply:
            persistent.mia_letter_reply = reply
            persistent.mia_letter_reply_new = True
            store.mia_letter_whisper = "답장 받았어."

    def _mia_new_letter_line():
        extra = _mia_letter_store()
        if persistent.mia_letter_reply_new and persistent.mia_letter_reply:
            persistent.mia_letter_reply_new = False
            if persistent.mia_letter_reply_forged:
                persistent.mia_letter_reply_forged = False
                return "「%s」… 이거 언니 글씨 아니지. 서명이 없어. 누가 썼어?" % persistent.mia_letter_reply
            return "언니가 「%s」라고 썼어. 서명도 언니 거 맞아. 근데 왜 아직 안 와?" % persistent.mia_letter_reply
        if persistent.mia_letter_forgot:
            return "언니, 그 말 잊어버렸구나. 괜찮아. 새 말로 다시 썼어."
        if persistent.mia_letter_lost:
            persistent.mia_letter_lost = False
            return "언니, 저번 편지 못 받았어? 괜찮아. 다시 썼어."
        skipped = int(getattr(store, "mia_skipped", 0) or 0)
        hes = int(getattr(store, "mia_hes_total", 0) or 0)
        if skipped > 0 and not any("줄 넘겼지" in x for x in extra[-2:]):
            return "언니, 내 말 %d줄 넘겼지. 괜찮아. 다 적어 뒀어." % skipped
        if hes >= 20 and not any("초 있었지" in x for x in extra[-2:]):
            return "언니, 고르기 전에 %d초 있었지. 나도 그동안 기다렸어." % hes
        used = sum(1 for x in extra if x in MIA_LETTER_PLAIN)
        return MIA_LETTER_PLAIN[min(used, len(MIA_LETTER_PLAIN) - 1)]

    def mia_letter_text():
        extra = _mia_letter_store()
        total = 48 + len(extra)
        skipped = int(getattr(store, "mia_skipped", 0) or 0)
        hes = int(getattr(store, "mia_hes_total", 0) or 0)
        lt = _mia_time2.localtime()
        lines = [
            "MIA 보존 기록 — S-07",
            "미전송 서신 %d건  /  작성일: 전부 17일" % total,
            "열람 권한: 관찰자  /  열람 %d회차" % max(1, persistent.mia_observed or 1),
            "",
            "[01] 언니, 나 여기 있어.",
            "[02] 언니, 오늘은 전화 받을 수 있을 줄 알았어.",
            "[03] 언니, 집에 가면 계란말이 해줄게.",
            "[04] ~ [29]  연구에 불필요한 내용으로 분류되어 보존되지 않았습니다.",
        ]
        for i in range(30, 48):
            lines.append("[%02d] 언니." % i)
        lines.append("[48] 언니, 나 아직 기다리고 있어.")
        for i, line in enumerate(extra):
            lines.append("[%02d] %s" % (49 + i, line))
        lines += [
            "",
            "비고: 왼손으로 작성됨. 글씨가 많이 삐뚤어져 있음.",
            "      마지막 서신 작성 시각  17일 %02d:%02d" % (lt.tm_hour, lt.tm_min),
            "      이번 관찰자가 건너뛴 대사  %s" % ("없음" if not skipped else "%d줄" % skipped),
            "      이번 관찰자가 망설인 시간  %d초" % hes,
            "본교는 모든 기록을 보존합니다.",
        ]
        lines += [""] * 4
        lines.append("나 언니랑 밥 먹는 시간이 제일 좋아.")
        lines += [""] * 24
        lines += ["────────────────────────", MIA_REPLY_MARK, "", ""]
        return "\r\n".join(lines)

    def mia_open_file(path):
        try:
            if renpy.windows:
                _mia_os.startfile(path)
            elif renpy.macintosh:
                _mia_sp.Popen(["open", path])
            elif renpy.linux:
                _mia_sp.Popen(["xdg-open", path], stdout=_mia_sp.DEVNULL, stderr=_mia_sp.DEVNULL)
        except Exception:
            pass

    def _mia_letter_stamp(path):
        """수정한 날짜를 이번 달 17일 17:07로."""
        try:
            lt = _mia_time2.localtime()
            t = _mia_time2.mktime((lt.tm_year, lt.tm_mon, 17, 17, 7, 0, 0, 0, -1))
            _mia_os.utime(path, (t, t))
        except Exception:
            pass

    def mia_leave_letter(open_it=False, word=None):
        """엔딩 때 부른다. 저장 폴더에만 쓴다. 실패해도 게임은 계속된다.
        word: 플레이어가 정한 둘만 아는 말. 이 말로 잠그고 미아의 인장을 찍는다(열쇠는 어디에도 저장하지 않음).
        open_it=False면 바로 열지 않고, 게임을 끌 때 연다."""
        if renpy.emscripten or renpy.mobile:
            return None
        mia_letter_check()
        reply = None
        if persistent.mia_letter_written:
            if persistent.mia_letter_forgot:
                reply = ""   # 말을 잊어 옛 편지는 열 수 없다
            else:
                reply = mia_letter_read_reply(word)
                if reply and word and _mia_letter_codec.is_word_locked(mia_letter_path()):
                    persistent.mia_letter_reply_forged = (mia_letter_reply_signed(word) is False)
        if reply and reply != persistent.mia_letter_reply:
            persistent.mia_letter_reply = reply
            persistent.mia_letter_reply_new = True
        if persistent.mia_letter_written and reply is None:
            persistent.mia_letter_lost = True
        persistent.mia_letter_touched = False
        if persistent.mia_letter_written:
            _mia_letter_store().append(_mia_new_letter_line())
        persistent.mia_letter_forgot = False
        try:
            path = mia_letter_path()
            mia_letter_save(mia_letter_text(), word=word)
            persistent.mia_letter_written = True
            persistent.mia_letter_pending = True
            renpy.save_persistent()
            mia_log("알림", "엔딩에서 편지를 남겼어요.",
                    ["편지 %d번째까지 · %s · 예비본도 함께 저장" % (48 + len(_mia_letter_store()),
                     "둘만 아는 말로 잠금" if word else "잠그지 않음")],
                    did="게임을 끄면 메모장으로 열어요. (말과 편지 내용은 기록하지 않아요)")
            if open_it:
                mia_open_memo(path)
            return path
        except Exception as e:
            mia_log("주의", "편지를 남기지 못했어요.", ["%s: %s" % (type(e).__name__, e)],
                    did="미아가 「…편지 둘 데가 없네.」라고 말하고 그대로 끝났어요.",
                    check="저장 폴더에 쓸 수 있는지 (맨 위 「게임을 켰어요」의 저장 폴더 줄)")
            return None

    ## 게임을 끌 때: 남겨 둔 편지가 있으면 창이 닫힌 뒤에 연다.
    _mia_open_on_quit = [False]

    def mia_letter_arm_quit():
        if persistent.mia_letter_pending and not (renpy.emscripten or renpy.mobile):
            persistent.mia_letter_pending = False
            renpy.save_persistent()
            _mia_open_on_quit[0] = True

    def _mia_letter_on_quit():
        if _mia_open_on_quit[0]:
            _mia_open_on_quit[0] = False
            p = mia_letter_path()
            if _mia_os.path.exists(p):
                mia_open_memo(p)

    config.quit_callbacks.append(_mia_letter_on_quit)

    def mia_quit_with_letter():
        """「관찰을 중단합니다」 뒤: 남겨 둔 편지를 메모장으로 열고 끈다.
        메모장이 어떤 방법으로도 안 뜨면, 끄기 전에 게임 화면 자체가 메모장이 된다(연출처럼)."""
        if _mia_open_on_quit[0]:
            _mia_open_on_quit[0] = False
            p = mia_letter_path()
            if not _mia_os.path.exists(p):
                mia_log("주의", "끄면서 열 편지가 없어요.", did="그냥 껐어요.",
                        check="저장 폴더에서 편지가 지워졌는지 (플레이어가 지웠다면 연출의 일부예요)")
            elif not mia_open_memo(p):
                mia_log("주의", "메모장을 어떤 방법으로도 띄우지 못했어요.",
                        did="끄기 전에 게임 화면을 메모장으로 바꿔 편지를 보여 줬어요. 플레이어에게는 연출처럼 보여요.")
                try:
                    renpy.call_in_new_context("mia_memo_inline")
                except Exception as e:
                    mia_log("오류", "게임 화면 메모장도 열지 못했어요.", ["%s: %s" % (type(e).__name__, e)],
                            did="편지는 저장 폴더에 그대로 있어요. 그냥 껐어요.")
        renpy.quit()


    # ---------- 2. 종료 거부 ----------
    _mia_quit_last = [0.0]

    def mia_quit_attempt():
        now = _mia_time2.time()
        if now - _mia_quit_last[0] <= 8.0:
            _mia_quit_last[0] = 0.0
            mia_letter_arm_quit()
            renpy.hide_screen("mia_refuse")
            renpy.show_screen("mia_leave")
            renpy.restart_interaction()
            return
        _mia_quit_last[0] = now
        try:
            cue.play("detail.relay", gain=0.35)
        except Exception:
            pass
        renpy.show_screen("mia_refuse")
        renpy.restart_interaction()

    config.quit_action = Function(mia_quit_attempt)

    # ---------- 3. 창 제목 ----------
    def mia_title_for(n):
        if n >= 13:
            return "H-01"
        if n >= 10:
            return "S-07"
        if n >= 8:
            return "Mee-A"
        if n >= 6:
            return "MeeA"
        return "MIA"

    def mia_set_window_title(n=None):
        if n is None:
            n = getattr(store, "mia_mong_no", 0) or 0
        config.window_title = mia_title_for(n)

    def _mia_title_after_load():
        mia_set_window_title()
    config.after_load_callbacks.append(_mia_title_after_load)

    # ---------- 초기화 ----------
    def mia_reset_all():
        # 저장 슬롯 전부
        for slot in list(renpy.list_saved_games(regexp=r".", fast=True)):
            try:
                renpy.unlink_save(slot)
            except Exception:
                pass
        # 편지
        for name in (MIA_LETTER_NAME, MIA_LETTER_OLD, _mia_letter_codec.KEY_NAME,
                     MIA_LETTER_NAME + _mia_letter_codec.BACKUP_SUFFIX, MIA_LETTER_NAME + ".tmp"):
            try:
                p = _mia_os.path.join(config.savedir, name)
                if _mia_os.path.exists(p):
                    _mia_os.remove(p)
            except Exception:
                pass
        # 영구 기록(놀람 연출 회차, 보존된 관찰 기록, 읽은 대사 표시 등)
        persistent._clear(progress=True)
        renpy.save_persistent()
        config.window_title = "MIA"
        renpy.notify("관찰 기록이 초기화되었습니다.")

## "하교는 허가되지 않았습니다."
screen mia_refuse():
    zorder 400
    frame:
        xalign 0.5
        yalign 0.5
        padding (48, 26)
        background Solid("#0a0a12ee")
        vbox:
            spacing 10
            text "하교는 허가되지 않았습니다." font "mia" size 28 color "#ff3b4f" xalign 0.5
            text "한 번 더 누르면 관찰을 중단합니다." font "mia" size 15 color "#9a96b8" xalign 0.5
    timer 2.6 action Hide("mia_refuse")

## "관찰을 중단합니다. 기록은 보존됩니다." → 종료
screen mia_leave():
    zorder 401
    modal True
    add Solid("#000000")
    vbox:
        xalign 0.5
        yalign 0.5
        spacing 12
        text "관찰을 중단합니다." font "mia" size 28 color "#ece8e1" xalign 0.5
        text "기록은 보존됩니다." font "mia" size 22 color "#ff3b4f" xalign 0.5
    timer 1.8 action Function(mia_quit_with_letter)


## ---------- 예기치 못한 오류: Ren'Py 오류 화면 대신 "기록 손상" 연출 ----------
## 배포판(config.developer 가 False)에서만. 오류 내용은 저장 폴더의 「관찰 오류.txt」에 남기고, 화면 구석에
## 「기록 일부가 손상되었습니다.」만 띄운 뒤 다음 줄로 넘어간다. 짧은 시간에 여러 번 나면(같은 곳에서 반복)
## 무한히 넘기지 않도록 Ren'Py 기본 오류 화면으로 보낸다.
init python:
    _mia_err_budget = _MiaErrorBudget(window=10.0, same_limit=4, total_limit=40)

    def mia_exception_handler(te, *more):
        import time as _et
        try:
            frames = _ml_errors.safe_frames(te) if _ml_errors is not None else []
            fn, ln = renpy.get_filename_line()
            mia_record_error(frames[-1]["function"] if frames else "renpy.script", te,
                             source="renpy", filename=fn, line_number=ln)
        except Exception:
            pass
        try:
            text = "".join(str(x) for x in te.format())
        except Exception:
            text = "\n".join(str(x) for x in (te,) + more)
        last = [l for l in text.strip().splitlines() if l.strip()][-1:] or ["(내용 없음)"]
        if config.developer:
            mia_log("오류", "예상하지 못한 문제가 생겼어요. (개발 모드라 Ren'Py 오류 화면을 띄웠어요)",
                    mia_log_where() + ["무엇이: " + last[0].strip(), "자세한 내용:\n" + text.strip()])
            return False
        ## 같은 줄이 10초에 다섯 번째로 터지면(진짜 무한 반복) 또는 10초에 40번이 넘으면(전체가 무너짐) 멈춘다.
        ## 이야기가 앞으로 가며 서로 다른 줄이 하나씩 터지는 것은 건너뛰고 계속 간다.
        try:
            where = "%s:%s" % renpy.get_filename_line()
        except Exception:
            where = last[0].strip()
        many = not _mia_err_budget.allow(where)
        mia_log("오류", "예상하지 못한 문제가 생겼어요.",
                mia_log_where() + ["무엇이: " + last[0].strip(), "자세한 내용:\n" + text.strip()],
                did=("10초 안에 같은 줄이 계속(또는 너무 많은 곳이) 터져, 무한히 건너뛰지 않도록 Ren'Py 오류 화면을 띄웠어요."
                     if many else
                     "그 줄을 건너뛰고 이야기를 이어 갔어요. 화면에는 「기록 일부가 손상되었습니다.」만 보였어요."),
                check="위 「어디서」의 줄을 열어 보기. 같은 줄이 여러 번 나오면 그 줄이 원인이에요")
        if many:
            return False
        try:
            mia_whisper_show("기록 일부가 손상되었습니다.")
        except Exception:
            pass
        return True

    config.exception_handler = mia_exception_handler
