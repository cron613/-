init 100 python:
    config.needs_redraw_callbacks.append(lambda: True)
    config.default_text_cps = 0

testcase ai_integration:
    pause .2
    run Start()
    pause .2
    $ _ai_old = screen_director.ai.inspect()
    $ _ai_req = {"schema":"mia.screen-actions", "version":1, "base_revision":_ai_old["revision"], "commands":[{"op":"set", "scene":"lab", "values":{"text_size":32}}]}
    $ _ai_reply = mia_screen_ai_apply(_ai_req)
    assert eval (_ai_reply["ok"] and _ai_reply["applied"])
    assert eval (screen_director.model.document["scenes"]["lab"]["text_size"] == 32)
    run Function(screen_director.model.undo)
    assert eval (screen_director.ai.inspect()["revision"] == _ai_old["revision"])
    keysym "K_F10"
    pause .2
    run SetField(screen_director, "tab", "ai")
    pause .1
    $ _ai_before_file = screen_director.ai.inspect()["revision"]
    click "명령 파일 검증"
    pause .1
    assert eval (screen_director.ai_result["ok"] and screen_director.ai_result["dry_run"])
    assert eval (screen_director.ai.inspect()["revision"] == _ai_before_file)
    click "명령 파일 적용"
    pause .1
    assert eval (screen_director.ai_result["ok"] and not screen_director.ai_result["dry_run"])
    assert eval (screen_director.model.document["scenes"]["lab"]["text_size"] == 30)
    assert eval (screen_director.model.document["scenes"]["corridor"]["text_size"] == 30)
    run Function(screen_director.model.undo)
    assert eval (screen_director.ai.inspect()["revision"] == _ai_before_file)
    run Function(screen_director.close)
    assert eval (not screen_director.editor_open)
    $ open(config.basedir + "/ai_native_passed.txt", "w").write("10 AI native assertions passed")
    $ renpy.quit()
