## Audio desk screens and styles. Logic: mia_cue_studio.rpy.
screen mia_cue_hotkey():
    if config.developer:
        key "K_F8" action Show("mia_cue_studio")

style cue_text is default:
    font "mia"
    size 20
    color "#eeeeee"
style cue_label is cue_text:
    size 17
    color "#bbbbbb"
style cue_button is button:
    background Solid("#303030")
    hover_background Solid("#555555")
    selected_background Solid("#666666")
    padding (12, 7)
style cue_button_text is cue_text:
    size 18
    hover_color "#ffffff"
    selected_color "#ffffff"
style cue_input is input:
    font "mia"
    size 19
    color "#ffffff"
style cue_frame is frame:
    background Solid("#1c1c1c")
    padding (16, 12)
style cue_vscrollbar is vscrollbar:
    base_bar Solid("#383838")
    thumb Solid("#bbbbbb")
    xsize 12

style cue_bar is bar:
    left_bar Solid("#cccccc")
    right_bar Solid("#454545")
    thumb Solid("#ffffff")
    thumb_offset 5
    ysize 18

screen cue_edit_field(label, attr):
    hbox:
        spacing 12
        text label style "cue_label" xsize 135
        $ field_value = FieldInputValue(cue_studio, attr, default=False)
        button:
            background Solid("#333333")
            hover_background Solid("#444444")
            xfill True
            padding (8, 4)
            action field_value.Toggle()
            input value field_value style "cue_input" length 500

screen mia_cue_studio():
    style_prefix "cue"
    modal True
    zorder 500
    default tab = "library"
    default search = ""
    default bus_filter = "all"
    on "show" action Function(cue_studio.opened)
    on "hide" action Function(cue_studio.closed)
    key "K_F8" action Function(cue_studio.close)
    key "K_ESCAPE" action Function(cue_studio.close)
    timer 0.2 repeat True action Function(renpy.restart_interaction)
    add Solid("#101010")
    vbox:
        xfill True
        yfill True
        spacing 10
        frame:
            style "cue_frame"
            xfill True
            hbox:
                spacing 12
                text "MIA / CUE AUDIO DESK" style "cue_text" yalign 0.5
                textbutton "라이브러리" style "cue_button" selected tab == "library" action SetScreenVariable("tab", "library")
                textbutton "믹서" style "cue_button" selected tab == "mixer" action SetScreenVariable("tab", "mixer")
                textbutton "공간" style "cue_button" selected tab == "space" action SetScreenVariable("tab", "space")
                textbutton "큐 시트" style "cue_button" selected tab == "sheet" action SetScreenVariable("tab", "sheet")
                textbutton "상태 / 로그" style "cue_button" selected tab == "log" action SetScreenVariable("tab", "log")
                textbutton "닫기 · F8" style "cue_button" action Function(cue_studio.close)
        hbox:
            spacing 8
            xalign 0.02
            textbutton "모두 정지" style "cue_button" action Function(cue.stop_all)
            textbutton ("계속 재생" if cue.transport_pause_at is not None else "모두 일시정지") style "cue_button" action Function(cue_studio.toggle_pause)
            textbutton "설정 저장" style "cue_button" action Function(cue_studio.save)
            textbutton "설정 재로드" style "cue_button" action Function(cue_studio.reload)
            textbutton "파일 검사" style "cue_button" action Function(cue_studio.check)
            textbutton "내보내기" style "cue_button" action Function(cue_studio.export)
            textbutton "이벤트 · F9" style "cue_button" action [Function(cue_studio.close), Show("mia_event_desk")]
        frame:
            style "cue_frame"
            xfill True
            ysize (config.screen_height - 230)
            if tab == "library":
                hbox:
                    spacing 20
                    vbox:
                        xsize int(config.screen_width * 0.31)
                        spacing 10
                        text "검색 · ID / 제목 / 태그" style "cue_label"
                        frame:
                            background Solid("#333333")
                            xfill True
                            padding (8, 6)
                            input value ScreenVariableInputValue("search") style "cue_input" length 100
                        for group in (("all", "music", "ambience", "foley"), ("sfx", "bell", "voice", "ui")):
                            hbox:
                                spacing 6
                                for b in group:
                                    textbutton b style "cue_button" text_size 14 selected bus_filter == b action SetScreenVariable("bus_filter", b)
                        viewport:
                            mousewheel True
                            draggable True
                            scrollbars "vertical"
                            ysize (config.screen_height - 455)
                            vbox:
                                spacing 4
                                for cid, definition in sorted(cue.cues.items()):
                                    if (bus_filter == "all" or definition["bus"] == bus_filter) and (not search or search.lower() in (cid + " " + definition["title"] + " " + " ".join(definition["tags"])).lower()):
                                        $ flag = "OK" if cue.available(cid) else "없음"
                                        textbutton ("[" + flag + "] " + cid) substitute False style "cue_button" selected cue_studio.selected == cid action Function(cue_studio.select, cid) xfill True
                        textbutton "폴더에서 음원 등록" style "cue_button" action Function(cue_studio.scan)
                    viewport:
                        mousewheel True
                        scrollbars "vertical"
                        ysize (config.screen_height - 254)
                        xfill True
                        vbox:
                            spacing 8
                            text cue_studio.selected substitute False style "cue_text"
                            hbox:
                                spacing 8
                                textbutton "적용" style "cue_button" action Function(cue_studio.apply)
                                textbutton "미리듣기" style "cue_button" action Function(cue_studio.preview)
                                textbutton "미리듣기 정지" style "cue_button" action Function(cue.stop, "preview", fadeout=0)
                                textbutton "원본 읽기" style "cue_button" action Function(cue_studio.reload, original=True)
                            use cue_edit_field("표시 이름", "title_text")
                            use cue_edit_field("경로 · 여러 개는 |", "paths_text")
                            hbox:
                                spacing 5
                                text "버스" style "cue_label" yalign 0.5
                                for b in ("music", "ambience", "foley", "sfx", "bell", "voice", "ui"):
                                    textbutton b style "cue_button" selected cue_studio.bus == b action SetField(cue_studio, "bus", b)
                            use cue_edit_field("음량 · 0~1", "gain_text")
                            use cue_edit_field("좌우 · -1~1", "pan_text")
                            use cue_edit_field("페이드인 · 초", "fadein_text")
                            use cue_edit_field("페이드아웃 · 초", "fadeout_text")
                            use cue_edit_field("시작 · 초", "start_text")
                            use cue_edit_field("끝 · 빈칸=전체", "end_text")
                            use cue_edit_field("반복 시작 · 초", "loop_start_text")
                            hbox:
                                spacing 7
                                textbutton ("반복: 켜짐" if cue_studio.loop else "반복: 꺼짐") style "cue_button" action ToggleField(cue_studio, "loop")
                            for effects in (EFFECTS[:4], EFFECTS[4:]):
                                hbox:
                                    spacing 7
                                    for effect in effects:
                                        textbutton effect style "cue_button" selected cue_studio.effect == effect action SetField(cue_studio, "effect", effect)
                            use cue_edit_field("미리듣기 위치 · 초", "seek_text")
                            textbutton "미리듣기 위치 이동" style "cue_button" action Function(cue_studio.seek)
                            text ("대본: $ cue.play(" + repr(cue_studio.selected) + ")") substitute False style "cue_label"
                            use cue_edit_field("새 CUE ID", "id_text")
                            hbox:
                                spacing 8
                                textbutton "새로 등록" style "cue_button" action Function(cue_studio.create)
                                textbutton "선택 항목 복제" style "cue_button" action Function(cue_studio.create, duplicate=True)
            elif tab == "mixer":
                viewport:
                    mousewheel True
                    scrollbars "vertical"
                    ysize (config.screen_height - 254)
                    vbox:
                        spacing 20
                        text "마스터 및 버스 · 실제 출력에는 게임 환경설정 음량도 곱해집니다." style "cue_label"
                        hbox:
                            spacing 20
                            text ("MASTER %d%%" % round(cue.master * 100)) style "cue_text" xsize 220
                            bar value FieldValue(cue, "master", range=1.0, action=Function(cue._mix, 0.05)) style "cue_bar" xsize 420
                        hbox:
                            spacing 20
                            text ("공간 / 긴장  %d%%" % round(cue.tension * 100)) style "cue_text" xsize 220
                            bar value FieldValue(cue, "tension", range=1.0, action=Function(cue.set_tension, seconds=0.15)) style "cue_bar" xsize 420
                        for bus in BUS_LAYOUT:
                            $ mix = cue.buses[bus]
                            vbox:
                                spacing 8
                                hbox:
                                    spacing 14
                                    text ("%s  %d%%" % (bus, round(mix["gain"] * 100))) style "cue_text" xsize 180
                                    bar value DictValue(mix, "gain", range=1.0, action=Function(cue._mix, 0.05)) style "cue_bar" xsize 360
                                    textbutton ("MUTE: ON" if mix["mute"] else "MUTE: OFF") style "cue_button" action Function(cue.set_bus, bus, mute=not mix["mute"])
                                    textbutton ("SOLO: ON" if mix["solo"] else "SOLO: OFF") style "cue_button" action Function(cue.set_bus, bus, solo=not mix["solo"])
                                hbox:
                                    spacing 8
                                    text "음색" style "cue_label" xsize 180
                                    for fx in EFFECTS:
                                        textbutton fx style "cue_button" text_size 15 selected mix["effect"] == fx action Function(cue.set_bus, bus, effect=fx)
                        text "장면 팔레트 · 본편 버스에 즉시 적용" style "cue_label"
                        hbox:
                            spacing 8
                            for name in cue.scenes:
                                textbutton name style "cue_button" selected cue.scene_name == name action Function(cue.scene, name)
                        hbox:
                            spacing 12
                            textbutton "진입 시 믹스로 복원" style "cue_button" action Function(cue.restore, cue_studio.return_mix)
                            textbutton "음악 줄이기 · 3초" style "cue_button" action Function(cue.duck, "studio", duration=3.0)
                            textbutton "수동 덕킹 해제" style "cue_button" action Function(cue.unduck, "studio")
                        text "preview는 SOLO에서 제외됩니다. 상태 수치는 PCM 레벨 미터가 아닌 설정 게인입니다." style "cue_label"
            elif tab == "space":
                viewport:
                    scrollbars "vertical"
                    mousewheel True
                    ysize (config.screen_height - 254)
                    vbox:
                        spacing 18
                        text "장소를 고르고, 음악을 끈 채 물체와 방의 울림을 들어보세요." style "cue_text"
                        hbox:
                            spacing 12
                            for title, name in (("부엌", "memory"), ("연구실", "lab"), ("긴 복도", "corridor"), ("에덴 지하", "eden"), ("닫힌 방화문", "tail")):
                                textbutton title style "cue_button" selected cue.scene_name == name action Function(cue.scene, name)
                            textbutton "음악 끄기" style "cue_button" action Function(mia_event_mute_music)
                        hbox:
                            spacing 18
                            text ("공간의 긴장  %d%%" % round(cue.tension * 100)) style "cue_text" xsize 220
                            bar value FieldValue(cue, "tension", range=1.0, action=Function(cue.set_tension, seconds=0.15)) style "cue_bar" xsize 420
                        text "거리 · 같은 타일 발걸음을 가까이 / 문 너머에서 비교" style "cue_label"
                        hbox:
                            spacing 12
                            textbutton "가까운 발걸음" style "cue_button" action Function(cue.place, "space.step", distance=1, pan=-0.12, gain=0.6)
                            textbutton "먼 발걸음" style "cue_button" action Function(cue.place, "space.step", distance=8, pan=0.18, gain=0.6, room="muffled")
                        text "같은 종, 다른 방 · 미리듣기 채널에서 비교" style "cue_label"
                        hbox:
                            spacing 12
                            for title, name in (("작은 방", "small_room"), ("연구실", "lab"), ("긴 복도", "corridor"), ("넓은 지하", "chamber")):
                                textbutton title style "cue_button" action Function(cue.preview, "space.bell_" + name)
                        text "현재 공간 레이어" style "cue_label"
                        for handle, row in cue.layers.items():
                            text (row["cue"] + " · " + cue.cues[row["cue"]]["title"]) substitute False style "cue_label"
                        if hasattr(store, "evt"):
                            for event_row in evt.status():
                                text ("이벤트: %s · %d voices" % (event_row["event"], event_row["voices"])) substitute False style "cue_label"
                        text "긴장은 배경의 기계 맥동과 금속음을 섞는 비율입니다. 부엌의 조리음과 냉장고는 일정하게 유지됩니다." style "cue_label"
            elif tab == "sheet":
                hbox:
                    spacing 30
                    vbox:
                        xsize int(config.screen_width * 0.38)
                        spacing 12
                        text ("현재 선택: " + cue_studio.selected) substitute False style "cue_text"
                        text "라이브러리에서 CUE를 고른 뒤 시작 기준 시각을 넣으세요." style "cue_label"
                        use cue_edit_field("시작 기준 · 초", "delay_text")
                        textbutton "큐 시트에 추가" style "cue_button" action Function(cue_studio.add_sheet)
                        textbutton "처음부터 실행" style "cue_button" action Function(cue_studio.play_sheet)
                        textbutton "예약 취소" style "cue_button" action Function(cue.cancel, "studio_sheet")
                        textbutton "시트 비우기" style "cue_button" action SetField(cue_studio, "sheet", [])
                        text "예약 취소는 이미 울리는 소리를 끊지 않습니다. 전체 중단은 ‘모두 정지’." style "cue_label"
                        if cue_studio.sheet_origin is not None:
                            text ("큐 시트 경과 %.1f초" % (cue.now() - cue_studio.sheet_origin)) style "cue_text"
                    viewport:
                        scrollbars "vertical"
                        mousewheel True
                        ysize (config.screen_height - 254)
                        vbox:
                            spacing 10
                            for i, row in enumerate(cue_studio.sheet):
                                hbox:
                                    spacing 15
                                    text ("%7.2fs  %s" % (row["at"], row["cue"])) substitute False style "cue_text" xsize 420
                                    textbutton "삭제" style "cue_button" action Function(cue_studio.sheet.pop, i)
            else:
                viewport:
                    scrollbars "vertical"
                    mousewheel True
                    ysize (config.screen_height - 254)
                    vbox:
                        spacing 10
                        text ("장면 %s · 재생 %d · 예약 %d · 오류/누락 누계 %d" % (cue.scene_name or "없음", len(cue.active), len(cue.events), cue.issue_count)) style "cue_text"
                        for row in cue.status():
                            hbox:
                                spacing 12
                                text ("#%s  %s / %s  |  %s초  |  게인 %.3f%s" % (row["handle"], row["bus"], row["id"], "?" if row["position"] is None else "%.2f" % row["position"], row["gain"], " · PAUSED" if row["paused"] else "")) substitute False style "cue_label" xsize int(config.screen_width * 0.78)
                                textbutton "정지" style "cue_button" action Function(cue.stop, row["handle"])
                        text "최근 기록 · 최대 250건" style "cue_text"
                        for row in reversed(list(cue.history)[-60:]):
                            text ("%.2f [%s] %s  %s" % (row["time"], row["kind"], row["cue"], row["message"])) substitute False style "cue_label"
        frame:
            style "cue_frame"
            xfill True
            vbox:
                spacing 3
                text cue_studio.message substitute False style "cue_label"
                text "개발실이 열려 있는 동안 본편 절단 타이머는 멈춥니다. 음향과 큐 시트는 계속 작동합니다." style "cue_label" size 15
