## 아주 작은 자체 수리 — 게임을 켤 때 한 번. 고칠 수 있는 것만 조용히 고치고, 고친 것은 기록만 남긴다.
##   1. 편지가 깨졌으면(머리말·길이가 틀림) 마지막으로 게임이 쓴 예비본으로 되돌린다.
##      ※ 편지가 '지워진' 것은 고치지 않는다 — 플레이어가 지운 것도 이야기의 일부(「편지, 어디 갔어?」).
##   2. 저장하다 끊겨 남은 임시 파일(.tmp)을 치운다.
##   3. 설정 값이 이상하면(글자 크기, 소리 음량, 기록 목록의 형식) 기본값으로 돌린다.
##   4. 소리 조정 파일이 깨졌으면 옆으로 치우고 기본 소리로 (mia_cue.rpy cue_reload).
## 고친 내용은 저장 폴더 「관찰 오류.txt」에 [수리] 로 남는다(mia_log.rpy). 화면에는 아무것도 띄우지 않는다.

init -30 python:
    _mia_repairs = []

    def mia_repair_note(msg):
        _mia_repairs.append(msg)
        mia_log("수리", msg, did="게임이 스스로 고쳤어요. 플레이어 화면에는 아무것도 뜨지 않았어요.")

init 990 python:
    import os as _mr_os, time as _mr_t
    _mr_sh = mia_import("shutil", MiaMissingModule("shutil"))

    def _mr_num(v, lo, hi):
        try:
            v = float(v)
        except Exception:
            return None
        return v if lo <= v <= hi else None

    def mia_self_repair():
        if renpy.emscripten or renpy.mobile:
            return
        try:
            letter = mia_letter_path()
            bak = letter + _mia_letter_codec.BACKUP_SUFFIX
            # 1. 깨진 편지 → 예비본
            if _mr_os.path.exists(letter) and not _mia_letter_codec.looks_valid(letter):
                if _mr_os.path.exists(bak) and _mia_letter_codec.looks_valid(bak):
                    _mr_os.replace(letter, letter + ".broken")
                    _mr_sh.copy2(bak, letter)
                    mia_repair_note("깨진 편지를 예비본으로 되돌림 (깨진 것은 %s.broken)" % MIA_LETTER_NAME)
            # 2. 끊긴 저장의 임시 파일 — 지우지 않고 옆으로(원래 편지가 상했을 때 MIA 수리기사가 쓸 수 있게)
            tmp = letter + ".tmp"
            if _mr_os.path.exists(tmp):
                kept = letter + ".끊긴저장-" + _mr_t.strftime("%Y%m%d-%H%M%S")
                _mr_os.replace(tmp, kept)
                mia_repair_note("저장하다 끊긴 임시 파일을 옆으로 치움 (%s)" % _mr_os.path.basename(kept))
        except Exception as e:
            mia_log("주의", "켤 때 편지를 점검하지 못했어요.", ["%s: %s" % (type(e).__name__, e)],
                    did="편지는 건드리지 않고 그대로 두었어요.")

        # 3. 설정 값
        p = persistent
        if _mr_num(p.mia_text_scale, 0.5, 2.0) is None:
            p.mia_text_scale = 1.0
            mia_repair_note("글자 크기 값을 기본으로")
        for name in ("mia_bus", "mia_bus_mute", "mia_jolts"):
            v = getattr(p, name)
            if v is not None and not isinstance(v, dict):
                setattr(p, name, None)
                mia_repair_note("%s 형식이 틀려 기본으로" % name)
        if isinstance(p.mia_bus, dict) and any(_mr_num(g, 0.0, 1.0) is None for g in p.mia_bus.values()):
            p.mia_bus = None
            mia_repair_note("소리 음량 값을 기본으로")
        if p.mia_letter_extra is not None and not (isinstance(p.mia_letter_extra, list)
                                                    and all(isinstance(x, str) for x in p.mia_letter_extra)):
            p.mia_letter_extra = [x for x in (p.mia_letter_extra or []) if isinstance(x, str)] \
                if isinstance(p.mia_letter_extra, list) else None
            mia_repair_note("편지 기록 목록의 형식을 바로잡음")
        if not isinstance(p.mia_observed, int) or p.mia_observed < 0:
            p.mia_observed = 0
            mia_repair_note("관찰 횟수 값을 바로잡음")

        # 기록은 mia_repair_note 가 바로 남긴다 (mia_log.rpy)
        if not _mia_repairs:
            mia_log("알림", "켤 때 점검: 고칠 것이 없었어요.")
        del _mia_repairs[:]

    config.start_callbacks.append(mia_self_repair)
