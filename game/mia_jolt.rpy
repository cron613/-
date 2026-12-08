## 놀람 연출 — 전화벨 · 진동 · 경고장
##
## 사용법
##   call mia_jolt("phone")                     정적 함정: 대사창이 사라지고, 모든 소리가 죽고,
##                                              예측할 수 없는 시간 뒤에 터진다.
##   call mia_jolt("alert", silence=False, ...)  끊기: 앞 대사를 {nw}로 끝내면 읽는 도중에 터진다.
##
## 알고 있어도 놀라게 하는 장치
##   1. 대기 시간이 매번 무작위다. 두 번째 이후로는 아주 짧거나 아주 길어져 몸이 박자를 익히지 못한다.
##   2. 정적 중에 아주 작은 소리가 먼저 지나가기도 한다. 그 소리에 한 번 움찔한 뒤에 진짜가 온다.
##   3. 터지는 순간 죽였던 소리가 한꺼번에 돌아오고, 화면이 번쩍이며 흔들린다.
##   4. 터지는 동안에는 클릭으로 넘길 수 없다.
##
## 효과음은 audio/mia_jolt/ 의 직접 합성음이다(약 −15 LUFS, 최대 −2 dBTP).
## 헤드폰 청취를 기준으로 귀에 무리가 가지 않는 선에서 기존 음향보다 약 11 dB 크다.

default persistent.mia_jolts = None
default persistent.mia_no_flash = False

transform mia_flash_fade(t=0.5):
    alpha 0.82
    linear t alpha 0.0

screen mia_flash(color="#ffffff"):
    zorder 210
    if not persistent.mia_no_flash:
        add Solid(color) at mia_flash_fade
    timer 0.6 action Hide("mia_flash")

## 경고장: 화면 한가운데에 잠깐 떴다가 사라진다.
screen mia_alert(title, body=""):
    zorder 215
    frame:
        xalign 0.5
        yalign 0.42
        xsize 760
        padding (44, 30)
        background Frame(Solid("#160000ee"), 0, 0)
        foreground Frame(Solid("#ff3b3044"), 0, 0)
        vbox:
            spacing 12
            xalign 0.5
            text title size 60 color "#ff3b30" xalign 0.5
            if body:
                text body size 24 color "#f3d2d2" xalign 0.5 text_align 0.5
    timer 1.9 action Hide("mia_alert")

init python:
    import random as _jolt_random

    MIA_JOLT = {
        # follow: 터진 뒤 이어서 울릴 기존 효과음(기존 cue.stop 호출이 그대로 동작하도록)
        "phone": dict(file="audio/mia_jolt/phone.ogg", follow="phone_ring", flash="#ffffff", shake="v"),
        "buzz":  dict(file="audio/mia_jolt/buzz.ogg",  follow=None,         flash=None,      shake="h"),
        "alert": dict(file="audio/mia_jolt/alert.ogg", follow=None,         flash="#ff1a1a", shake="h"),
        "reject": dict(file="audio/mia_original/reject.ogg", follow=None,   flash=None,      shake="v"),
    }

    _JOLT_HUSH_BUSES = ("music", "ambience", "foley", "bell", "voice")

    def mia_jolt_seen(key):
        ## 저장값이 깨져 있어도(문자열·목록·None) 처음 겪는 것으로 친다
        return mia_as_dict(persistent.mia_jolts).get(key, 0)

    def mia_jolt_wait(key, lo, hi):
        """처음에는 lo~hi초. 이미 겪어 본 사람에게는 박자를 일부러 어긋나게 준다."""
        if mia_jolt_seen(key):
            if _jolt_random.random() < 0.5:
                return _jolt_random.uniform(0.25, 0.6)
            return _jolt_random.uniform(max(hi, 3.0), hi + 1.8)
        return _jolt_random.uniform(lo, hi)

    def mia_jolt_hush(key, lo, hi):
        """소리를 죽이고 기다릴 시간을 정한다. 가끔 먼저 지나가는 작은 소리를 심어 둔다."""
        wait = mia_jolt_wait(key, lo, hi)
        cue.duck("__jolt__", buses=_JOLT_HUSH_BUSES, amount=0.02, seconds=0.35)
        if wait > 1.4 and _jolt_random.random() < 0.45:
            decoy = _jolt_random.choice(["detail.drop", "detail.tick", "detail.breath"])
            if decoy in cue.cues:
                cue.schedule(_jolt_random.uniform(0.5, wait * 0.55), decoy, group="__jolt__", gain=0.14)
        return wait

    def mia_jolt_fire(kind, key, title="", body=""):
        spec = MIA_JOLT[kind]
        cue_id = "sfx.jolt_" + kind
        if cue_id not in cue.cues:
            cue.register(cue_id, files=[spec["file"]], bus="sfx", gain=1.0, max_instances=1, priority=10)
        cue.cancel("__jolt__")
        cue.unduck("__jolt__", seconds=0.02)
        cue.play(cue_id, gain=0.55 if persistent.mia_jolt_soft else 1.0)
        if spec["follow"]:
            sfx(spec["follow"])
        if spec["flash"] and not persistent.mia_no_flash:
            renpy.show_screen("mia_flash", color=spec["flash"])
        if kind == "alert" and title:
            renpy.show_screen("mia_alert", title=title, body=body)
        seen = mia_as_dict(persistent.mia_jolts)
        try:
            seen[key] = int(seen.get(key, 0)) + 1
        except (TypeError, ValueError):
            seen[key] = 1
        persistent.mia_jolts = seen

    def mia_jolt_line(who, what, key, lo=0.5, hi=1.6):
        """앞 대사를 읽는 도중에 끊고 들어오게 한다: 무작위 시간 뒤 자동으로 넘어간다."""
        who(what + "{w=%.2f}{nw}" % mia_wait_seconds(mia_jolt_wait(key, lo, hi), 0.0, 6.0, 1.0))

label mia_jolt(kind="phone", lo=1.0, hi=3.2, key=None, silence=True, title="", body=""):
    $ _jolt_key = key or kind
    if silence:
        window hide
        ## 못 건너뛰는 pause — 값이 깨져도(NaN·무한대·None) 0~6초 안에서만 기다린다
        $ renpy.pause(mia_wait_seconds(mia_jolt_hush(_jolt_key, lo, hi), 0.0, 6.0, 1.0), hard=True)
    $ mia_jolt_fire(kind, _jolt_key, title, body)
    $ mia_shake(MIA_JOLT[kind]["shake"])
    $ renpy.pause(0.3, hard=True)
    return
