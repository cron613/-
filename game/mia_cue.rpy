## MIA CUE — Ren'Py runtime bridge.
## Put game/python-packages/mia_cue next to this file. No external pip packages.
init -20 python:
    import os as _cue_os
    import json as _cue_json
    import time as _cue_time
    from mia_cue import CueEngine, CueError, BUS_LAYOUT, EFFECTS
    from mia_cue.engine import normalize as _cue_normalize
    from mia_cue.spaces import merge_overrides as _cue_merge

    class MiaRenpyAudio:
        def __init__(self):
            self._effect_names = {}
        def register(self, channel, mixer):
            renpy.music.register_channel(channel, mixer, loop=False, stop_on_mute=False, tight=True)
        def exists(self, path):
            return renpy.loadable(path)
        def play(self, channel, files, loop=False, fadein=0, gain=1, sync=False):
            renpy.music.play(files, channel=channel, loop=loop, fadeout=0,
                             fadein=fadein, relative_volume=gain, synchro_start=sync, tight=True)
        def stop(self, channel, fadeout):
            renpy.music.stop(channel=channel, fadeout=fadeout)
        def volume(self, channel, value, seconds):
            renpy.music.set_volume(value, delay=seconds, channel=channel)
        def pan(self, channel, value, seconds):
            renpy.music.set_pan(value, seconds, channel=channel)
        def pause(self, channel, value):
            renpy.music.set_pause(value, channel=channel)
        def playing(self, channel):
            return renpy.music.get_playing(channel=channel) is not None
        def position(self, channel):
            return renpy.music.get_pos(channel=channel)
        def effect(self, channel, name, cutoff=None):
            self._effect_names[channel] = name
            if not hasattr(renpy.music, "set_audio_filter"):
                return name == "dry"
            af = renpy.audio.filter
            if persistent.mia_lite and name not in ("dry", "telephone", "muffled"):
                name = "dry"   # 가벼운 모드: 계산이 많은 울림(리버브)은 끈다
            if name == "dry":
                value = None
            elif name == "telephone":
                value = [af.Highpass(350), af.Lowpass(3200)]
            elif name == "muffled":
                value = af.Lowpass(850)
            elif name == "small_room":
                value = af.Reverb(resonance=0.24, wet=0.13, dry=0.9, delay_multiplier=0.45)
            elif name == "lab":
                value = af.Reverb(resonance=0.34, dampening=5200, wet=0.20, dry=0.87, delay_multiplier=0.85)
            elif name == "corridor":
                value = af.Reverb(resonance=0.62, dampening=2600, wet=0.30, dry=0.83, delay_multiplier=1.6)
            elif name == "chamber":
                value = af.Reverb(resonance=0.68, dampening=1600, wet=0.32, dry=0.8, delay_multiplier=2.0)
            else:
                value = af.Reverb(resonance=0.45, wet=0.25, dry=0.8)
            if cutoff is not None and cutoff < 19500:
                values = [] if value is None else (list(value) if isinstance(value, list) else [value])
                values.append(af.Lowpass(cutoff))
                value = values
            renpy.music.set_audio_filter(channel, value, replace=True)
            return True
        def lowpass(self, channel, frequency):
            return self.effect(channel, self._effect_names.get(channel, "dry"), cutoff=frequency)

    cue = CueEngine(MiaRenpyAudio())
    _mia_cue_tool_open = None
    _mia_cue_was_menu = False

    def cue_user_dir():
        return _cue_os.path.join(config.savedir, "mia_cue")

    def cue_atomic_json(path, data):
        _cue_os.makedirs(_cue_os.path.dirname(path), exist_ok=True)
        temporary = path + ".tmp"
        with open(temporary, "w", encoding="utf-8") as f:
            _cue_json.dump(data, f, ensure_ascii=False, indent=2, allow_nan=False)
            f.write("\n")
        _cue_os.replace(temporary, path)

    def cue_reload(use_overrides=True):
        try:
            with renpy.file("audio/cues.json") as f:
                doc = _cue_json.loads(f.read().decode("utf-8-sig"))
            path = _cue_os.path.join(cue_user_dir(), "overrides.json")
            mix = None
            if use_overrides and _cue_os.path.exists(path):
                with open(path, encoding="utf-8") as f:
                    saved = _cue_json.load(f)
                previous = None
                if saved.get("revision", 1) < doc.get("revision", 1):
                    old_revision = int(saved.get("revision", 1))
                    baseline = "audio/cues_v%d_defaults.json" % old_revision
                    if not renpy.loadable(baseline):
                        baseline = "audio/cues_v1_defaults.json"
                    with renpy.file(baseline) as f:
                        previous = _cue_json.loads(f.read().decode("utf-8-sig"))
                doc = _cue_merge(doc, saved, previous=previous, normalize=_cue_normalize)
                mix = saved.get("mix")
            cue.load(doc)
            if mix is not None:
                cue.restore(mix, seconds=0)
            return True
        except Exception as exc:
            cue.log("error", "등록표를 읽지 못했습니다: %s" % exc)
            mia_log("주의", "소리 설정을 읽지 못했어요.", ["%s: %s" % (type(exc).__name__, exc)],
                    did=("사용자 조정 파일을 치우고 기본 소리로 다시 읽어요." if use_overrides else "소리 없이 진행될 수 있어요."),
                    check="game/audio/cues.json 이 온전한지 (설정 › 기록 › 「파일 검사」)")
            # 자체 수리: 사용자 조정 파일이 깨져서 실패했으면 옆으로 치우고 기본값으로 다시 읽는다
            path = _cue_os.path.join(cue_user_dir(), "overrides.json")
            if use_overrides and _cue_os.path.exists(path):
                try:
                    _cue_os.replace(path, path + ".broken")
                    mia_repair_note("소리 조정 파일이 깨져 기본값으로 되돌림 (overrides.json.broken)")
                except Exception:
                    pass
                return cue_reload(use_overrides=False)
            return False

    def cue_tick():
        global _mia_cue_was_menu
        try:
            # New main menu context owns no previous scene's sounds or timers.
            is_menu = bool(getattr(store, "main_menu", False))
            if is_menu and not _mia_cue_was_menu:
                cue.reset()
                cue_studio.closed()
            _mia_cue_was_menu = is_menu
            # Standard Ren'Py voice statements also duck the CUE music buses.
            speaking = renpy.music.get_playing(channel="voice") is not None
            if speaking and "__renpy_voice__" not in cue.ducks:
                cue.duck("__renpy_voice__")
            elif not speaking and "__renpy_voice__" in cue.ducks:
                cue.unduck("__renpy_voice__")
            cue.tick()
        except Exception as exc:
            # Keep the game playable; prevent flooding a log on every frame.
            key = str(exc)
            if not cue.history or cue.history[-1]["message"] != key:
                cue.log("error", key)

    def cue_after_load():
        cue.reset()
        cue_studio.closed()
        renpy.hide_screen("mia_cue_studio")

## The editor object is created at -19 before callbacks can use it.
init -18 python:
    cue_reload()
    config.periodic_callbacks.append(cue_tick)
    config.after_load_callbacks.append(cue_after_load)
    config.overlay_screens.append("mia_cue_hotkey")
