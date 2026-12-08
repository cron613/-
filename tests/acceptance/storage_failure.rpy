testcase acceptance:
    click "입학"
    advance until screen "mia_choice" timeout 120
    $ acceptance_os.mkdir(acceptance_os.path.join(config.savedir, "mia_errors.jsonl"))
    $ acceptance_os.mkdir(acceptance_os.path.join(config.savedir, "mia_errors.sqlite3"))
    $ acceptance_os.replace(mia_log_path(), mia_log_path() + ".before-test")
    $ acceptance_os.mkdir(mia_log_path())
    run Function(acceptance_break_audio)
    $ [cue.play("bell.normal") for _ in range(50)]
    click "가만히 있는다"
    advance until screen "mia_choice" timeout 120
    assert eval (mia_mong_no == 3)
    $ acceptance_result(continued=True)
