## 제???몽 · 家夢 — 쿠키 이야기
## 엔딩 뒤 「언니, 그때 그 말 기억나?」에서 세 번 다 틀리면, 새 말을 정하고 편지를 남긴 다음 맨 끝에 붙는 몽(夢).
## 처음엔 밝다. 햇살 드는 아침 부엌에서 미아가 밥 안 먹는 언니에게 잔소리한다.
## 마지막에 "언니도. 밥은 먹었어?" — 무엇을 쳐도 같은 대답으로 적히고, 그때부터 무서워진다.
## 뒤늦은 경고문 → 동의서(선택지 둘 다 동의) → 막이 내린다 → 메인 메뉴.
## 嘉夢(아름다운 꿈)과 소리가 같은 家夢(집의 꿈). 번호는 ??? — 열세 번째 자리는 이미 예약되어 있으니까.

default persistent.mia_bap_seen = 0
default mia_bap_due = False

screen mia_bap_card():
    zorder 120
    add Solid("#000000")
    vbox:
        xalign 0.5
        yalign 0.46
        spacing 16
        text "제???몽" size 26 color "#7a7a7a" xalign 0.5 at mia_fade_in(1.0)
        text "家夢" size 64 color "#f3e6cf" xalign 0.5 at mia_fade_in(1.8)
        text "가몽" size 26 color "#c9b89a" xalign 0.5 at mia_fade_in(2.4)

label mia_bap_scold:
    $ persistent.mia_bap_seen = (persistent.mia_bap_seen or 0) + 1
    $ renpy.save_persistent()
    $ config.window_title = "MeeA"
    window hide
    scene black with Dissolve(1.0)
    pause 1.0
    show screen mia_bap_card
    with Dissolve(0.6)
    $ renpy.pause(2.6, hard=True)
    hide screen mia_bap_card
    with Dissolve(0.8)

    $ cue.scene("memory", seconds=1.5)
    $ screen_director.scene("memory")
    $ mia_tint("#5a4527")
    ## 지문 대신 소리: 창밖 아침, 프라이팬, 냉장고(memory 장면) + 휴대전화 두드리는 소리
    window hide
    pause 2.5
    $ cue.sequence([dict(at=i * 0.35, cue="perception.tick", gain=0.22) for i in range(5)], group="__bap__")
    pause 2.0
    meea "언니."
    haruka "응."
    meea "언니 왜 밥 안 먹어?"
    haruka "먹을 거야."
    meea "언제?"
    haruka "……이따."
    meea "내가 먹으라고 했지?"
    meea "냉장고에도 써 놨잖아. 언니, 밥 먹어. 그거 냉장고한테 쓴 거 아니다?"
    haruka "알아, 알아."
    meea "알면 먹어야지."
    $ cue.place("space.step", distance=0.6, pan=0.15, gain=0.35)
    meea "이거 압수."
    haruka "야."
    meea "밥 다 먹으면 돌려줄게."
    haruka "너 진짜 엄마 같아."
    meea "엄마는 이렇게 착하지 않거든."
    meea "그리고 언니, 그 말 까먹었지."
    haruka "……티 났어?"
    meea "세 번이나 틀렸잖아."
    meea "괜찮아. 새로 정했잖아. 이번엔 잊지 마."
    meea "근데 밥은 오늘 거 오늘 먹어야 돼. 내일로 못 미뤄."

    $ choice_start()
    call screen mia_choice(["먹는다", "안 먹는다"])
    if _return == 1:
        meea "언니?"
        sy "미아가 보고 있습니다."
        call screen mia_choice(["먹는다"])
    $ choice_end()

    $ cue.play("space.glass", gain=0.22)
    meea "꼭꼭 씹어. 열 번."
    haruka "애야? 열 번 세게."
    meea "응. 하나, 둘, 셋……"
    $ cue.sequence([dict(at=i * 0.55, cue="detail.tick", gain=0.3) for i in range(7)], group="__bap__")
    window hide
    pause 4.0
    meea "……열. 잘했어."
    meea "계란말이도."
    haruka "……맛있어."
    meea "아직 다 안 먹었잖아."
    haruka "맛있을 것 같다고."
    meea "그 말 언니가 맨날 하는 거야. 알아?"
    haruka "알아."
    meea "귤은 다 먹고 나서. 밥에서 귤 냄새 나니까."
    pause 1.0
    $ cue.place("space.step", distance=0.6, pan=0.15, gain=0.35)
    meea "자, 돌려줄게."
    sy "참 잘했어요."
    haruka "……포스트잇은 또 언제 붙였어."
    meea "아까. 언니 씹는 동안."
    pause 0.8
    meea "언니도."
    meea "밥은 먹었어?"

    ## ---------- 대답: 무엇을 쳐도 같은 말로 적힌다 ----------
    window hide
    call screen mia_bap_reply(MIA_BAP_REPLY)
    $ cue.stop_all(fadeout=0.3)
    pause 1.2
    meea "응."
    meea "알아."
    ## 햇살이 꺼진다 = 부엌 소리(창밖·프라이팬·냉장고·음악)가 한꺼번에 끊기고 막힌 공기만 남는다
    $ mia_tint("#1a0d10")
    $ cue.scene("tail", seconds=0.2)
    $ cue.play("space.afterimage", gain=0.5)
    meea "언니가 뭐라고 칠지도 알아."
    meea "여기엔 내가 듣고 싶은 말만 적혀."
    ## 맞은편 의자가 비었다 = 미아의 목소리가 이제 바로 뒤에서 들린다
    $ cue.place("suspense.other_close_0", distance=0.3, pan=-0.05, gain=0.45)
    window hide
    pause 1.6
    meea "언니가 뭐 먹는지, 몇 시에 자는지, 몇 번 틀렸는지. 다 적어 뒀어."
    meea "세 번 틀렸지."
    meea "그러니까 이제 아무 데도 가지 마."
    $ bell(12, "normal", spacing=0.5)
    window hide
    pause 6.4
    $ mia_shake("v")
    $ sfx("vibrate")
    meea "언니."
    meea "하교는, 허가되지 않았어."
    $ cue.silence(seconds=1.0, include_bell=True)
    $ mia_tint(None)
    scene black
    window hide
    pause 1.6

    ## ---------- 뒤늦은 경고문 ----------
    show screen mia_bap_warning
    with Dissolve(0.8)
    $ renpy.pause(6.0, hard=True)
    hide screen mia_bap_warning
    with Dissolve(0.8)
    pause 1.0

    ## ---------- 동의서: 어느 쪽을 골라도 동의 ----------
    show screen mia_bap_terms
    with Dissolve(0.8)
    $ renpy.pause(1.5, hard=True)
    $ choice_start()
    call screen mia_choice(["동의 합니다", "동의합니다"])
    $ choice_end()
    hide screen mia_bap_terms
    sy "동의가 기록되었습니다."
    sy "입학을 환영합니다, 언니."

    ## ---------- 막 ----------
    window hide
    $ cue.play("detail.lock", gain=0.4)
    show screen mia_bap_curtain
    $ renpy.pause(4.5, hard=True)
    hide screen mia_bap_curtain
    scene black
    pause 1.0
    $ config.window_title = "MIA"
    return


## 언니의 대답 — 무엇을 쳐도 이 말로 적힌다
define MIA_BAP_REPLY = "응. 나 오늘 밥 먹었어. 이제 아무 데도 안 갈게."

screen mia_bap_reply(fixed):
    modal True
    zorder 230
    default typed = ""
    $ n = min(len(mia_word_now(typed)), len(fixed))
    add Solid("#030208f2")
    vbox:
        xalign 0.5
        yalign 0.46
        spacing 26
        xsize 900
        text "언니, 대답해 줘." font "mia" size 28 color "#ece8f2" xalign 0.5 substitute False
        frame:
            xalign 0.5
            xsize 760
            ysize 74
            padding (24, 16)
            background Frame("gui/ui/panel_dark.png", 16, 16)
            fixed:
                ## 진짜 입력 칸은 같은 자리에 투명하게 있다. 친 글자 수만큼 정해진 말이 나타난다.
                input value ScreenVariableInputValue("typed") length 200 font "mia" size 26 color "#00000000" caret Null() xalign 0.5 yalign 0.5
                hbox:
                    xalign 0.5
                    yalign 0.5
                    text fixed[:n] font "mia" size 26 color "#ff7fbd" substitute False
                    text "|" font "mia" size 26 color "#ff7fbd" at mia_bap_blink
        textbutton "보내기" action Return(fixed) style "mui_pill_button" text_style "mui_pill_button_text" xalign 0.5
    key "K_RETURN" action Return(fixed)
    key "K_KP_ENTER" action Return(fixed)
    ## 입력이 어떤 이유로 안 들어와도 멈추지 않게: 25초 뒤에는 말이 다 적힌 채로 넘어간다
    timer 25.0 action Return(fixed)
    ## 한글을 조합하는 동안에도 글자가 늘어나 보이게
    timer 0.15 repeat True action Function(renpy.restart_interaction)

transform mia_bap_blink:
    alpha 1.0
    linear 0.45 alpha 0.0
    linear 0.45 alpha 1.0
    repeat

## 뒤늦은 경고문
screen mia_bap_warning():
    zorder 220
    add Solid("#000000")
    vbox:
        xalign 0.5
        yalign 0.46
        spacing 18
        text "주의" font "mia" size 30 color "#ff3b4f" xalign 0.5
        null height 6
        text "이 몽(夢)에는 불안, 공포, 강박, 상실의 기억 등" font "mia" size 22 color "#ece8e1" xalign 0.5
        text "트라우마를 자극할 수 있는 장면이 포함되어 있습니다." font "mia" size 22 color "#ece8e1" xalign 0.5
        text "관람에 유의하시기 바랍니다." font "mia" size 22 color "#ece8e1" xalign 0.5

## 동의서
screen mia_bap_terms():
    zorder 80
    add Solid("#05040a")
    frame:
        xalign 0.5
        yalign 0.3
        xsize 980
        padding (44, 36)
        background Frame("gui/ui/panel_dark.png", 16, 16)
        vbox:
            spacing 18
            text "S-07 사립 미아 학교 · 입학 동의서" font "mia" size 18 color "#9a96b8"
            text "당신의 모든 개인정보는 Mia에 귀속되어 있으며" font "mia" size 26 color "#ece8e1"
            text "재학 기간은 영원하며" font "mia" size 26 color "#ece8e1"
            text "복학 · 휴학 · 자퇴는 전면 거절합니다." font "mia" size 26 color "#ff3b4f"
            null height 8
            text "동의하시겠습니까?" font "mia" size 26 color "#ece8e1"

## 막이 내린다
screen mia_bap_curtain():
    zorder 300
    add Solid("#000000")
    add Solid("#4a0a14") ysize 720 at mia_bap_drop
    add Solid("#00000066") ysize 720 at mia_bap_drop
    text "막" font "mia" size 34 color "#e9dccb" xalign 0.5 yalign 0.5 at mia_fade_in(3.2)

transform mia_bap_drop:
    xpos 0 ypos -1.0
    easein 2.8 ypos 0.0
