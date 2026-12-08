## 본편 연출 도구 — 몽 표지, 충돌, 신호음, 구석 글씨, 로고, 배경 색, 최종 보고서

default mia_mong_no = 0
default mia_tint_color = None

transform mia_fade_in(t=1.2):
    alpha 0.0
    linear t alpha 1.0

## 몽 표지: 화면 한가운데에 잠깐 떠오른다.
screen mia_mong_card(n, hanja, reading):
    zorder 120
    add Solid("#000000")
    vbox:
        xalign 0.5
        yalign 0.46
        spacing 16
        text "제[n]몽" size 26 color "#7a7a7a" xalign 0.5 at mia_fade_in(1.0)
        text hanja size 64 color "#e2e2e2" xalign 0.5 at mia_fade_in(1.8)
        text reading size 26 color "#a9a9a9" xalign 0.5 at mia_fade_in(2.4)

label mia_mong(n, hanja, reading):
    $ mia_mong_no = n
    $ mia_set_window_title(n)
    window hide
    show screen mia_mong_card(n, hanja, reading)
    with Dissolve(0.6)
    $ renpy.pause(3.0, hard=True)
    hide screen mia_mong_card
    with Dissolve(0.8)
    return

## 배경 색: 하얀 공간, 아침 햇살 같은 장면에 쓴다. None이면 끈다.
screen mia_tint_layer(color):
    zorder -90
    add Solid(color) at mia_fade_in(2.0)

init python:
    def mia_tint(color):
        store.mia_tint_color = color
        if color:
            renpy.show_screen("mia_tint_layer", color=color)
        else:
            renpy.hide_screen("mia_tint_layer")

## 화면 구석의 작은 글씨: 대사가 아니라서 클릭을 기다리지 않는다. 놓치는 사람도 있다.
screen mia_whisper(msg):
    zorder 130
    text msg size 17 color "#9a9a9a" xalign 0.985 yalign 0.965 at mia_fade_in(0.4)
    timer 3.2 action Hide("mia_whisper")

## 학교 로고 / FIN
screen mia_logo(word, glitch=False):
    zorder 125
    add Solid("#000000")
    text word size 46 color ("#c23b3b" if glitch else "#d8d8d8") xalign 0.5 yalign 0.45

## 최종 보고서: 한 장으로 보여 주고 클릭하면 닫힌다.
screen mia_report(lines):
    zorder 125
    modal True
    add Solid("#050505")
    vbox:
        xalign 0.5
        yalign 0.5
        spacing 10
        for i, line in enumerate(lines):
            if i == 0:
                text line size 34 color "#e6e6e6" xalign 0.5
                null height 16
            else:
                text line size 22 color "#bdbdbd" xalign 0.5
    key "dismiss" action Return()
    timer 0.1 action NullAction()

init python:
    def mia_clash(gain=0.55):
        """금속 충돌: 소리 + 짧은 흔들림."""
        cue.play("space.metal", gain=gain)
        mia_shake("h")

    def mia_ringback(times=1, spacing=3.0, gain=0.42):
        """전화 연결음(신호음). times번, spacing초 간격."""
        if "sfx.ringback" not in cue.cues:
            cue.register("sfx.ringback", files=["audio/mia_jolt/ringback.ogg"], bus="sfx", gain=0.42, max_instances=2)
        cue.sequence([dict(at=i * spacing, cue="sfx.ringback", gain=gain) for i in range(max(1, int(times)))],
                     group="__scene__", replace=False)

    def mia_whisper_show(msg):
        renpy.show_screen("mia_whisper", msg=msg)

    def mia_logo(word, glitch=False):
        renpy.show_screen("mia_logo", word=word, glitch=glitch)
