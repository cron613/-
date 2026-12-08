init 1001 python:
    class AcceptanceGlitchRandom:
        def __init__(self):
            self.calls = []

        def uniform(self, low, high):
            value = ("nan", "inf", "-inf")[len(self.calls) % 3]
            self.calls.append(value)
            return float(value)

        def random(self):
            return 0.9

    def acceptance_corrupt_settings():
        persistent.mia_text_scale = float("inf")
        persistent.mia_observed = -17
        persistent.mia_jolts = "not a dictionary"

    # Run before the game's real startup repair.
    config.start_callbacks.insert(0, acceptance_corrupt_settings)

testcase acceptance:
    assert eval (persistent.mia_text_scale == 1.0 and persistent.mia_observed == 0)
    $ glitch_random = AcceptanceGlitchRandom()
    $ _jolt_random = glitch_random
    run Function(acceptance_break_audio)
    click "입학"
    advance until screen "mia_choice" timeout 120
    assert eval (mia_mong_no == 1 and "nan" in glitch_random.calls)
    assert eval ("cue.play" in mia_guard.tripped())
    click "손을 뻗는다"
    keysym "K_SPACE"
    keysym "K_SPACE"
    keysym "K_SPACE"
    advance until screen "mia_choice" timeout 120
    assert eval (mia_mong_no == 3)
    # No input here: the real choice timer must resolve this menu.
    pause 3.0
    assert eval (renpy.get_screen("mia_choice") is None)
    assert eval ("mia_director_choice_timeout" not in mia_guard.tripped())
    advance until screen "mia_choice" timeout 120
    assert eval (mia_mong_no == 4)
    click "안쪽"
    advance until screen "mia_choice" timeout 120
    click "거절한다"
    advance until screen "mia_choice" timeout 120
    assert eval (mia_mong_no == 8)
    assert eval (set(glitch_random.calls) == {"nan", "inf", "-inf"})
    $ acceptance_result(mong=mia_mong_no, bad_delays=glitch_random.calls)
