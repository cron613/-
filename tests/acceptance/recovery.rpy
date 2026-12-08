testcase acceptance:
    run Start()
    advance until screen "mia_choice" timeout 120
    run Function(acceptance_break_audio)
    run Function(cue.play, "bell.normal")
    run Function(cue.play, "bell.normal")
    run Function(cue.play, "bell.normal")
    click "가만히 있는다"
    advance until screen "mia_choice" timeout 120
    assert eval (mia_mong_no == 3)
    $ acceptance_result(continued=True)
