## In the developer console (Shift+O): jump cue_audio_demo
## Uses only bundled original diagnostic audio.
label cue_audio_demo:
    scene black
    $ cue.reset()
    "CUE 동작 확인을 시작합니다. 테스트 톤, 음악 교차 전환, 음성 덕킹 순서입니다."
    $ cue.play("test.tone")
    pause 1.0
    $ cue.play("test.bed_a")
    pause 1.2
    $ cue.crossfade("test.bed_b", seconds=1.0)
    pause 1.5
    $ cue.play("test.voice")
    pause 2.8
    $ cue.stop_all(fadeout=0.5)
    "테스트가 끝났습니다. F8로 음향 작업창을 열 수 있습니다."
    return
