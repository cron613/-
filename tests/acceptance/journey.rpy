testcase acceptance:
    assert screen "main_menu"
    click "입학"
    advance until screen "mia_choice" timeout 120
    click "손을 뻗는다"
    advance until screen "mia_choice" timeout 120
    click "먹고 간다"
    advance until screen "mia_choice" timeout 120
    click "안쪽"
    advance until screen "mia_choice" timeout 120
    click "거절한다"
    advance until screen "mia_choice" timeout 120
    click "언니를 용서한다"
    advance until screen "mia_choice" timeout 180
    click "같이 먹는다"
    advance until screen "mia_choice" timeout 120
    click "미아의 말을 끝까지 듣는다"
    advance until screen "mia_choice" timeout 120
    click "예"
    advance until screen "mia_choice" timeout 120
    click "슬펐다"
    advance until screen "mia_choice" timeout 120
    click "예"
    advance until screen "mia_report" timeout 120
    keysym "K_RETURN"
    advance until screen "mia_word_input" timeout 180
    assert eval (mia_mong_no == 13)
    type "PRIVATE_TEST_WORD"
    click "적었다"
    pause 0.1 until eval (persistent.mia_letter_written) timeout 60
    assert eval (persistent.mia_observed == 1)
    assert eval (_mia_letter_codec.is_word_locked(mia_letter_path()))
    $ acceptance_result(mong=mia_mong_no, observed=persistent.mia_observed, letter_locked=True)
