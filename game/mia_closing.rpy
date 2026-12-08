## 폐막 — 최종 보고서 뒤에 오는 끝.
## 제작진은 여기에 넣지 않는다(메인 메뉴의 "크레딧" 창에서 본다).
## 폐막은 MIA가 마지막으로 관찰자(플레이어)를 기록하는 시간이다.
##   1. 폐막의 이름: 嘉夢 가몽 — 아름답다고 명명된 꿈
##   2. 관찰자 기록: 읽은 시간, 고른 선택지와 반영된 선택(0건), 망설인 시간, 건너뛴 대사
##   3. 몽 기록: 序夢부터 鏡夢까지 13몽의 이름과 뜻, 그리고 예약된 열세 번째 자리
##   4. 소개문의 몽(夢) 문장에 찍히는 도장
##   5. 이게 꿈이기를 바란다.
## 각 장은 시간이 지나면 넘어가고, 클릭하면 바로 넘길 수 있다.

default persistent.mia_observed = 0

transform mia_page_in(delay=0.0, t=1.4):
    alpha 0.0
    pause delay
    linear t alpha 1.0

## lines: (글, 크기, 색, 나타나기까지 걸리는 초) 목록. 빈 글은 간격.
screen mia_credit(lines, bg=None, shade=0.0):
    zorder 150
    add Solid("#000000")
    if bg:
        add bg
        if shade:
            add Solid("#0b0706") alpha shade
    vbox:
        xalign 0.5
        yalign 0.47
        spacing 14
        for line, size, color, delay in lines:
            if line:
                text line size size color color xalign 0.5 text_align 0.5 outlines [(3, "#0b0706", 0, 0)] at mia_page_in(delay)
            else:
                null height size

label mia_page(lines, seconds=4.5, bg="gui/closing_dim.png"):
    show screen mia_credit(lines, bg)
    with Dissolve(0.8)
    pause seconds
    hide screen mia_credit
    with Dissolve(0.8)
    return

init python:
    MIA_HEAD = "#8f8f8f"
    MIA_NAME = "#e4e4e4"
    MIA_SMALL = "#a9a9a9"
    MIA_RED = "#c23b3b"

    ## (한자, 읽기, 뜻) — 제13몽은 관찰자 자신
    MIA_MONGS = [
        ("序夢", "서몽", "모든 꿈의 시작"),
        ("疑夢", "의몽", "의심에서 비롯된 꿈"),
        ("回夢", "회몽", "돌아갈 수 없는 과거의 꿈"),
        ("悔夢", "회몽", "후회로 이루어진 꿈"),
        ("曝夢", "폭몽", "감추어진 진실이 드러나는 꿈"),
        ("落夢", "낙몽", "낙원에서 추락하는 꿈"),
        ("怨夢", "원몽", "원망과 증오가 쌓인 꿈"),
        ("審夢", "심몽", "심판받는 꿈"),
        ("名夢", "명몽", "이름과 존재를 되찾는 꿈"),
        ("溫夢", "온몽", "온기를 되찾은 꿈"),
        ("缺夢", "결몽", "끝내 채워지지 못한 꿈"),
        ("空夢", "공몽", "모든 것이 비어 버린 꿈"),
        ("鏡夢", "경몽", "관찰자 자신을 비추는 꿈"),
    ]

    def mia_hms(sec):
        sec = int(max(0, sec))
        return "%d:%02d:%02d" % (sec // 3600, sec % 3600 // 60, sec % 60)

    def mia_observer_lines():
        skipped = "없음" if not store.mia_skipped else "%d건" % store.mia_skipped
        return [
            ("관찰자 기록", 30, MIA_NAME, 0.0),
            ("", 14, "", 0),
            ("관찰 시간  %s" % mia_hms(mia_elapsed()), 22, MIA_SMALL, 0.6),
            ("고른 선택지  %d건" % store.mia_choices, 22, MIA_SMALL, 1.2),
            ("반영된 선택  0건", 22, MIA_RED, 1.8),
            ("망설인 시간  %d초" % int(store.mia_hes_total), 22, MIA_SMALL, 2.4),
            ("건너뛴 대사  %s" % skipped, 22, MIA_SMALL, 3.0),
            ("", 14, "", 0),
            ("모든 기록은 보존됩니다.", 20, MIA_HEAD, 4.0),
        ]

    def mia_mong_lines():
        out = [("몽 기록", 26, MIA_NAME, 0.0), ("", 6, "", 0)]
        for i, (hanja, reading, meaning) in enumerate(MIA_MONGS):
            last = i == 12
            out.append(("제%d몽  %s %s  ·  %s" % (i + 1, hanja, reading, meaning), 17,
                        MIA_NAME if last else MIA_SMALL, 0.3 + i * 0.22 + (0.6 if last else 0)))
        out.append(("", 8, "", 0))
        out.append(("열세 번째 자리는 예약되었습니다.", 20, MIA_RED, 0.3 + 12 * 0.22 + 2.2))
        return out

label mia_closing:
    window hide
    scene black
    $ renpy.hide_screen("mia_clock")
    $ renpy.hide_screen("mia_watch")
    $ cue.stop_all(fadeout=1.5)
    pause 2.5
    $ cue.play("music.memory", gain=0.16, fadein=4.0)

    ## 폐막의 이름: 가몽(嘉夢), 아름답다고 명명된 꿈 — 아침의 작은 부엌 위에
    show screen mia_closing_title
    with Dissolve(1.6)
    pause 7.0
    hide screen mia_closing_title
    with Dissolve(1.0)

    ## 관찰자 기록
    $ cue.stop("music.memory", fadeout=2.0)
    $ cue.play("detail.relay", gain=0.22)
    call mia_page(mia_observer_lines(), 8.0)

    ## 몽 기록과 열세 번째 자리
    call mia_page(mia_mong_lines(), 8.5)

    ## 첫 번째 거짓말을 다시 보여 주고, 도장을 찍는다.
    pause 1.5
    show screen mia_credit([
        ("본 작품에서 장면을 \"몽(夢)\"이라고 칭한다.", 24, MIA_NAME, 0.0),
        ("그러나 의미가 있는 것은 아니다.", 24, MIA_NAME, 0.9),
        ("장면이라는 단어를 사용하기 싫어서 선택했다.", 24, MIA_NAME, 1.8),
    ])
    with Dissolve(0.8)
    pause 5.0
    $ cue.play("detail.relay", gain=0.3)
    show screen mia_credit([
        ("본 작품에서 장면을 \"몽(夢)\"이라고 칭한다.", 24, "#6b6b6b", 0.0),
        ("그러나 의미가 있는 것은 아니다.", 24, "#6b6b6b", 0.0),
        ("장면이라는 단어를 사용하기 싫어서 선택했다.", 24, "#6b6b6b", 0.0),
        ("", 26, "", 0),
        ("기록은 보존됩니다.", 26, MIA_RED, 0.0),
        ("진실은 보증되지 않습니다.", 26, MIA_RED, 1.0),
    ])
    pause 6.0
    hide screen mia_credit
    with Dissolve(1.2)
    pause 2.0

    ## 마지막 장
    show screen mia_credit([
        ("이게 꿈이기를 바란다.", 30, MIA_NAME, 0.0),
        ("", 12, "", 0),
        ("가몽이기를, 길몽이기를, 소풍이 아니기를…….", 24, "#d8cfc2", 2.0),
    ], "gui/closing.png", 0.55)
    with Dissolve(1.5)
    pause 3.0
    ## 게임 내내 글자뿐이던 미아가, 마지막 페이지에서 한 번만 소리를 낸다.
    $ _mia_voiced = mia_last_voice()
    $ renpy.pause(6.5 if _mia_voiced else 3.5)
    hide screen mia_credit
    with Dissolve(2.5)

    ## 끝났다고 생각한 뒤, 멀리서 종이 한 번 울린다.
    pause 2.5
    $ bell(1, "far")
    pause 4.0

    $ persistent.mia_observed += 1
    $ mia_whisper_show("관찰 기록이 보존되었습니다.")
    pause 3.5
    ## 둘만 아는 말을 정하고(또는 기억해 내고), 그 말로 잠근 편지를 게임 밖에 남긴다.
    ## 저장 폴더의 언니에게.mia. 게임을 끄면 그때 열린다.
    $ mia_bap_due = False
    call mia_letter_word
    $ _mia_left = mia_leave_letter(open_it=False, word=_return)
    if _mia_left is None and not (renpy.emscripten or renpy.mobile):
        ## 저장 폴더에 쓸 수 없는 컴퓨터 — 오류 대신 미아의 말로
        $ mia_whisper_show("…편지 둘 데가 없네. 다음에 다시 쓸게.")
        pause 2.5
    $ config.window_title = "MIA"
    pause 1.0
    ## 쿠키 이야기: 말을 세 번 안에 기억해 내지 못한 관찰자에게만
    if mia_bap_due:
        call mia_bap_scold
    $ cue.stop_all(fadeout=1.0)
    return


## 크레딧 — 메인 메뉴와 게임 메뉴의 "크레딧" 버튼으로 여는 별도 창
screen mia_credits():
    tag menu
    use game_menu(_("크레딧"), scroll="viewport"):
        style_prefix "mia_credits"
        vbox:
            spacing 6

            text "MIA" size 46 color "#e4e4e4"
            hbox:
                spacing 10
                text "嘉夢" color "#d6d1c8" yalign 0.5
                add Solid("#ff50a5") xsize 2 ysize 14 yalign 0.5
                text "가몽" color "#d6d1c8" yalign 0.5
                text "  누군가들이 꿈꾸었던 아름다운 보시를 위하여" color "#a9a9a9" yalign 0.5
            null height 22

            label "기획 및 시나리오"
            text "양재원 · 박동현"
            label "게임 제작"
            text "양재원"
            label "음향 및 몽(夢) 엔진 제작"
            text "양재원"
            label "게임 엔진"
            text "Ren'Py [renpy.version_only]"
            null height 22

            label "등장"
            text "나나세 하루카"
            text "나나세 미아 (MeeA)"
            text "MIA"
            text "관리자 · 오카모토 교수 · 이브 · 문지기"
            null height 22

            label "사용 자료와 라이선스"
            text "Ren'Py — Ren'Py 라이선스 (licenses/RenPy_LICENSE.txt)"
            text "글꼴 MiaCueUI · MiaHanja — Noto Sans CJK 기반, SIL Open Font License 1.1"
            text "기호 글꼴 DejaVu Sans — Ren'Py 내장"
            text "환경 녹음 6종 — Freesound, CC0 1.0"
            text "    A.karu742 · RutgerMuller · lfyaudio · TRP · Krokulator · qubodup" size 18 color "#a9a9a9"
            text "방향 음향 필터 — MIT KEMAR HRIR, Bill Gardner & Keith Martin, MIT Media Lab"
            text "그 외 효과음 29종 — 이 작품을 위해 직접 합성"
            null height 22

            text "본 작품에 등장하는 인물, 단체, 사건은 모두 허구입니다." size 18 color "#8f8f8f"

style mia_credits_label is gui_label
style mia_credits_label_text is gui_label_text:
    size 20
    color "#8f8f8f"
style mia_credits_label:
    top_margin 12
style mia_credits_text is gui_text:
    size 22
    color "#e4e4e4"


## 폐막 표지: 아침의 작은 부엌(gui/closing.png) 위에 큰 嘉夢
transform mia_closing_logo:
    alpha 0.0
    pause 0.8
    easein 1.8 alpha 1.0
    block:
        pause 5.7
        alpha 0.75
        pause 0.05
        alpha 1.0
        repeat

screen mia_closing_title():
    zorder 150
    add "gui/closing.png"
    add Solid("#0b0706") alpha 0.42
    vbox:
        xalign 0.5
        yalign 0.44
        spacing 0
        text "폐막" font "mia" size 24 kerning 8 color "#e9dccb" outlines [(3, "#120c0a", 0, 0)] xalign 0.5 at mia_page_in(0.2)
        add "gui/gamong_logo.png" xalign 0.5 at mia_closing_logo
        hbox:
            xalign 0.5
            spacing 14
            at mia_page_in(2.2)
            text "가몽" font "mia" size 26 kerning 4 color "#ffffff" outlines [(3, "#120c0a", 0, 0)] yalign 0.5
            add Solid("#ff50a5") xsize 2 ysize 18 yalign 0.5
            text "아름답다고 명명된 꿈" font "mia" size 22 kerning 2 color "#e9dccb" outlines [(3, "#120c0a", 0, 0)] yalign 0.5


## ---------- 둘만 아는 말 ----------
## 열쇠는 어디에도 저장하지 않는다. 이 말이 곧 열쇠다(PBKDF2-HMAC-SHA256 20만 번 → 256비트).
screen mia_word_input(prompt, note=""):
    modal True
    zorder 230
    default word = ""
    add Solid("#030208f2")
    vbox:
        xalign 0.5
        yalign 0.46
        spacing 26
        xsize 820
        text prompt font "mia" size 28 color "#ece8f2" xalign 0.5 text_align 0.5 line_spacing 10 substitute False
        frame:
            xalign 0.5
            xsize 520
            padding (24, 16)
            background Frame("gui/ui/panel_dark.png", 16, 16)
            input value ScreenVariableInputValue("word", returnable=True) length 24 font "mia" size 26 color "#ff7fbd" xalign 0.5 copypaste True
        if note:
            text note font "mia" size 15 color "#8a8596" xalign 0.5 text_align 0.5 substitute False
        textbutton "적었다" action Function(mia_word_submit, word) style "mui_pill_button" text_style "mui_pill_button_text" xalign 0.5 sensitive (mia_word_now(word).strip() != "")

label mia_letter_word:
    $ _mia_w = ""
    if mia_letter_needs_word() and not persistent.mia_letter_forgot:
        $ _mia_tries = 0
        while _mia_tries < 3:
            call screen mia_word_input("언니, 그때 그 말 기억나?", "편지를 열려면 둘만 아는 말이 필요해.")
            $ _mia_w = (mia_word_finish(_return) or "").strip()
            if mia_letter_word_ok(_mia_w):
                $ mia_whisper_show("…맞아.")
                pause 1.8
                return _mia_w
            $ _mia_tries += 1
            $ mia_log("알림", "둘만 아는 말이 맞지 않았어요. (%d번째)" % _mia_tries, did="말 자체는 기록하지 않아요.")
            $ mia_whisper_show("아니야.")
            pause 1.8
        $ mia_whisper_show("괜찮아. 다시 정하자.")
        pause 1.8
        ## 세 번 다 틀렸다 → 편지를 남긴 뒤 맨 끝에 쿠키 이야기 제???몽 家夢 (mia_bap.rpy)
        $ mia_bap_due = True
        $ mia_log("알림", "말을 세 번 다 틀렸어요.", did="새 말을 정하게 하고, 편지를 남긴 뒤 쿠키 이야기(제???몽)를 보여 줘요.")
        $ persistent.mia_letter_forgot = True
    $ _mia_w = ""
    ## 정상이라면 빈 말은 낼 수 없다(「적었다」가 꺼져 있음). 그래도 입력이 고장 나 계속 빈 말만 오면
    ## 영원히 같은 질문에 갇히므로, 다섯 번까지만 묻고 잠그지 않은 편지로 넘어간다.
    $ _mia_ask = 0
    while not _mia_w and _mia_ask < 5:
        $ _mia_ask += 1
        call screen mia_word_input("언니, 나한테만 알려 줘.\n우리 둘만 아는 말.", "이 말이 있어야 편지를 열 수 있어. 어디에도 적어 두지 않을게.\n잊어버리면, 나도 못 열어.")
        $ _mia_w = (mia_word_finish(_return) or "").strip()
    if not _mia_w:
        $ mia_log("주의", "둘만 아는 말을 다섯 번 물어도 받지 못했어요.", did="잠그지 않은 편지를 남기고 이야기를 이어 갔어요.", check="입력 칸(mia_word_input)과 mia_word_finish")
        $ mia_whisper_show("…괜찮아. 그냥 둘게.")
        pause 2.2
        return ""
    $ mia_whisper_show("…기억할게.")
    pause 2.2
    return _mia_w


## ---------- 마지막 목소리 ----------
## 파일: game/audio/voice/mia_last.ogg (또는 .wav) — 예전에 만든 미아 목소리로 뽑아 넣는다.
## 파일이 없으면 조용히 넘어간다(게임은 그대로 끝난다).
define MIA_LAST_LINE = "언니, 밥 먹어. 계란말이랑."

init python:
    def mia_last_voice():
        files = [f for f in ("audio/voice/mia_last.ogg", "audio/voice/mia_last.wav") if renpy.loadable(f)]
        if not files:
            mia_log("알림", "마지막 목소리 파일이 없어요.", did="소리 없이 마지막 페이지를 보여 줬어요.",
                    check="game/audio/voice/mia_last.ogg")
            return False
        try:
            if "voice.mia_last" not in cue.cues:
                cue.register("voice.mia_last", files=files[:1], bus="voice", gain=0.9)
            cue.play("voice.mia_last")
        except Exception:
            return False
        if persistent.mia_captions:
            mia_whisper_show(MIA_LAST_LINE)
        return True
