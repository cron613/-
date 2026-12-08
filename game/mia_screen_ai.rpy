## External automation: screen_director.ai.inspect() / .apply(request).
init -7 python:
    _dai = mia_import("mia_cue.director_ai")
    if _dai is not None:
        DirectorAI, mia_screen_action_schema = _dai.DirectorAI, _dai.action_schema
    else:   ## 외부 AI 조작 기능만 빠진다
        DirectorAI, mia_screen_action_schema = MiaNull, MiaNull()
    screen_director.ai = DirectorAI(screen_director.model, screen_director.scan)
    screen_director.ai_result = None

    def mia_screen_ai_file(dry_run=True):
        try:
            with renpy.file("mia_director/actions.json") as f:
                request = _cue_json.loads(f.read().decode("utf-8-sig"))
            request["dry_run"] = dry_run
            result = screen_director.ai.apply(request)
            screen_director.ai_result = result
            if result["ok"]:
                screen_director.message = ("검증 완료 · 화면 변경 없음" if dry_run else "명령 적용 완료 · PC 저장 또는 JSON 내보내기로 보관하세요.") + " · 변경 %d개" % len(result["changes"])
            else:
                screen_director.message = result["error"]["code"] + ": " + result["error"]["message"]
        except Exception as exc:
            screen_director.message = "AI 명령 읽기 실패: " + str(exc)
        renpy.restart_interaction()

    def mia_screen_ai_export_state():
        try:
            folder = _cue_os.path.join(config.savedir, "mia_screen_director", "ai")
            cue_atomic_json(_cue_os.path.join(folder, "state.json"), screen_director.ai.inspect())
            cue_atomic_json(_cue_os.path.join(folder, "actions.schema.json"), mia_screen_action_schema())
            screen_director.message = "AI 상태·명령 규격 내보냄: " + folder
        except Exception as exc:
            screen_director.message = "AI 상태 내보내기 실패: " + str(exc)

    def mia_screen_ai_apply(request):
        result = screen_director.ai.apply(request)
        renpy.restart_interaction()
        return result
