## Test-only adapter. Go copies this into an isolated game, never the release.
init 1000 python:
    import json as acceptance_json
    import os as acceptance_os
    config.savedir = acceptance_os.path.join(config.basedir, "saves")
    acceptance_os.makedirs(config.savedir, exist_ok=True)
    config.default_text_cps = 0
    config.needs_redraw_callbacks.append(lambda: True)
    _preferences.text_cps = 0
    _preferences.fullscreen = False
    _test.timeout = 60.0

    def acceptance_trace(label, *args, **kwargs):
        with open(acceptance_os.path.join(config.basedir, "labels.log"), "a", encoding="utf-8") as f:
            f.write(label + "\n")
    config.label_callbacks.append(acceptance_trace)

    def acceptance_result(**values):
        with open(acceptance_os.path.join(config.basedir, "result.json"), "w", encoding="utf-8") as f:
            acceptance_json.dump(values, f)

    def acceptance_audio_failure(*args, **kwargs):
        raise OSError("private exception message PRIVATE_TEST_WORD")

    def acceptance_break_audio():
        # Fault at the real backend boundary. The actual game and fuse keep running.
        cue._target.play = acceptance_audio_failure

default acceptance_marker = "before-save"
