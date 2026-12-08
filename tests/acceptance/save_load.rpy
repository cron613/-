testcase acceptance:
    run Start()
    advance until screen "mia_choice" timeout 120
    assert eval (mia_mong_no == 1)
    run FileSave("acceptance", confirm=False)
    $ acceptance_marker = "changed-after-save"
    click "손을 뻗는다"
    advance
    run FileLoad("acceptance", confirm=False)
    assert screen "mia_choice"
    assert eval (acceptance_marker == "before-save")
    click "가만히 있는다"
    advance until screen "mia_choice" timeout 120
    assert eval (mia_mong_no == 3)
    $ acceptance_result(restored=True, continued=True)
