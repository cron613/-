testcase acceptance:
    click "입학"
    advance until screen "mia_choice" timeout 120
    $ acceptance_failed_save = mia_leave_letter(open_it=False, word="계란말이")
    assert eval (acceptance_failed_save is None)
    click "가만히 있는다"
    advance until screen "mia_choice" timeout 120
    assert eval (mia_mong_no == 3)
    $ acceptance_result(continued=True)
