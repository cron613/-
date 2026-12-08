init 100 python:
    config.needs_redraw_callbacks.append(lambda: True)
    config.default_text_cps = 0

default director_qa_returned = False
default director_qa_result = None
label director_qa_choice:
    call screen mia_choice(["확인", "기다린다"], timeout=.8)
    $ director_qa_result = _return
    $ director_qa_returned = True
    pause 3
    return

testcase director_integration:
    pause .2
    $ screen_director.user_path = lambda: config.basedir + "/test-output/director.json"
    run Start()
    run Function(screen_director.model.preset, "default")
    advance until screen "mia_director_backdrop" timeout 20
    assert eval (screen_director.scene_name == "prologue")
    assert eval (renpy.get_screen("mia_director_backdrop"))
    keysym "K_F10"
    pause .2
    assert eval (screen_director.editor_open)
    assert eval (renpy.get_screen("mia_screen_director"))
    $ _director_before = mia_elapsed()
    pause .4
    assert eval (abs(mia_elapsed() - _director_before) < .05)
    run Function(screen_director.adjust, "text_size", 2)
    assert eval (screen_director.settings["text_size"] == 28)
    run Function(screen_director.model.undo)
    assert eval (screen_director.settings["text_size"] == 26)
    run Function(screen_director.model.redo)
    assert eval (screen_director.settings["text_size"] == 28)
    run Function(screen_director.save)
    assert eval (not screen_director.model.dirty)
    assert eval (_cue_os.path.exists(screen_director.user_path()))
    click "문자"
    pause .1
    assert eval (screen_director.tab == "text")
    click "배치"
    pause .1
    $ renpy.screenshot(config.basedir + "/native_director.png")
    run Function(screen_director.close)
    pause .1
    assert eval (not screen_director.editor_open)
    run Jump("director_qa_choice")
    pause .1
    keysym "K_F10"
    pause .1
    assert eval (screen_director.editor_open)
    pause 1.1
    assert eval (not director_qa_returned)
    run Function(screen_director.close)
    pause 1.0
    assert eval (director_qa_returned)
    assert eval (director_qa_result == -1)
    $ open(config.basedir + "/director_native_passed.txt", "w").write("native director, undo/redo, save and timed-choice freeze verified")
    $ renpy.quit()
