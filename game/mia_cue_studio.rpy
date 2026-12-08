## Developer audio desk. Runtime bridge initializes at -20; editor follows at -19.
init -19 python:
    import csv as _cue_csv
    import copy as _cue_copy
    class MiaCueStudio:
        def __init__(self):
            self.selected = ""
            self.message = "CUE를 선택하세요. 미리듣기는 별도 채널에서 재생됩니다."
            self.gain_text = "0.7"
            self.pan_text = "0"
            self.fadein_text = "0"
            self.fadeout_text = "0.2"
            self.start_text = "0"
            self.end_text = ""
            self.loop_start_text = ""
            self.paths_text = ""
            self.title_text = ""
            self.id_text = "new_cue"
            self.seek_text = "0"
            self.delay_text = "1"
            self.bus = "sfx"
            self.effect = "dry"
            self.loop = False
            self.last_preview = None
            self.sheet = []
            self.sheet_origin = None
            self.return_mix = None

        def notice(self, message):
            self.message = str(message)
            renpy.restart_interaction()

        def opened(self):
            global _mia_cue_tool_open
            if _mia_cue_tool_open is None:
                _mia_cue_tool_open = _cue_time.time()
            self.return_mix = cue.snapshot()
            if self.selected not in cue.cues and cue.cues:
                self.select(sorted(cue.cues)[0])

        def closed(self):
            global _mia_cue_tool_open
            cue.stop("preview", fadeout=0)
            if _mia_cue_tool_open is not None:
                if getattr(store, "part_start", None) is not None:
                    store.part_start += _cue_time.time() - _mia_cue_tool_open
                _mia_cue_tool_open = None

        def close(self):
            self.closed()
            renpy.hide_screen("mia_cue_studio")
            renpy.restart_interaction()

        def select(self, cue_id):
            self.selected = cue_id
            d = cue.cues[cue_id]
            for name in ("gain", "pan", "fadein", "fadeout", "start", "end", "loop_start"):
                setattr(self, name + "_text", "" if d[name] is None else str(d[name]))
            self.paths_text = " | ".join(d["files"])
            self.title_text = d["title"]
            self.bus, self.effect, self.loop = d["bus"], d["effect"], d["loop"]

        def apply(self):
            if self.selected not in cue.cues:
                return False
            try:
                d = _cue_copy.deepcopy(cue.cues[self.selected])
                for name in ("gain", "pan", "fadein", "fadeout", "start", "end", "loop_start"):
                    value = getattr(self, name + "_text").strip()
                    d[name] = None if name in ("end", "loop_start") and not value else float(value)
                if not self.loop:
                    d["loop_start"] = None
                d.update(bus=self.bus, effect=self.effect, loop=self.loop, title=self.title_text,
                         files=[p.strip() for p in self.paths_text.split("|") if p.strip()])
                cue.register(self.selected, **d)
                self.message = "적용됨: " + self.selected + " · 재생 중인 소리는 다음 재생부터 적용됩니다."
                return True
            except Exception as exc:
                self.message = "입력 오류: " + str(exc)
                return False

        def preview(self):
            if self.apply():
                self.last_preview = cue.preview(self.selected)
                self.message = "미리듣기: " + self.selected if self.last_preview else "음원이 없습니다. 경로를 확인하세요."

        def create(self, duplicate=False):
            try:
                name = self.id_text.strip()
                if name in cue.cues:
                    raise CueError("이미 존재하는 ID입니다.")
                if duplicate and self.selected in cue.cues:
                    d = _cue_copy.deepcopy(cue.cues[self.selected])
                else:
                    d = dict(files=["audio/your_sound.ogg"], title=name)
                cue.register(name, **d)
                self.select(name)
                self.notice("추가됨: " + name + " · 경로를 바꾸고 적용하세요.")
            except Exception as exc:
                self.notice(exc)

        def seek(self):
            try:
                ok = cue.seek(self.last_preview, float(self.seek_text))
                self.notice("위치 변경됨" if ok else "먼저 미리듣기를 실행하세요.")
            except Exception as exc:
                self.notice(exc)

        def save(self):
            try:
                if self.selected in cue.cues and not self.apply():
                    return
                data = cue.document()
                data["mix"] = cue.snapshot()
                path = _cue_os.path.join(cue_user_dir(), "overrides.json")
                cue_atomic_json(path, data)
                self.notice("저장됨: " + path + " · 다음 실행에도 적용됩니다.")
            except Exception as exc:
                self.notice("저장 실패: " + str(exc))

        def reload(self, original=False):
            if cue_reload(use_overrides=not original):
                if self.selected not in cue.cues:
                    self.selected = sorted(cue.cues)[0] if cue.cues else ""
                if self.selected:
                    self.select(self.selected)
                self.notice("원본 등록표를 읽었습니다." if original else "저장된 설정을 읽었습니다.")
            else:
                self.notice("읽기 실패. 로그에서 이유를 확인하세요.")

        def scan(self):
            files = sorted(p for p in renpy.list_files() if p.startswith("audio/") and p.lower().endswith((".ogg", ".opus", ".wav", ".mp3", ".flac", ".mp2")))
            known = {p for d in cue.cues.values() for p in d["files"] + d["fallback"]}
            added = 0
            for p in files:
                if p in known:
                    continue
                name = "import." + p[6:].rsplit(".", 1)[0].replace("/", ".").replace(" ", "_")
                root, i = name, 2
                while name in cue.cues:
                    name = root + "_" + str(i)
                    i += 1
                cue.register(name, files=[p], title=_cue_os.path.basename(p), tags=["import"])
                added += 1
            self.notice("미등록 음원 %d개를 CUE로 추가했습니다. 설정 저장으로 보관하세요." % added)

        def add_sheet(self):
            try:
                at = float(self.delay_text)
                if at < 0 or not __import__("math").isfinite(at):
                    raise CueError("시각은 0 이상의 숫자입니다.")
                if self.selected not in cue.cues:
                    raise CueError("CUE를 선택하세요.")
                self.sheet.append(dict(at=at, cue=self.selected))
                self.sheet.sort(key=lambda r: r["at"])
                self.notice("큐 시트에 추가됨")
            except Exception as exc:
                self.notice(exc)

        def play_sheet(self):
            try:
                if cue.transport_pause_at is not None:
                    cue.resume_all()
                cue.sequence(self.sheet, group="studio_sheet")
                self.sheet_origin = cue.now()
                self.notice("큐 시트 실행 중 · 본편 버스에서 재생합니다.")
            except Exception as exc:
                self.notice(exc)

        def export(self):
            try:
                root = cue_user_dir()
                cue_atomic_json(_cue_os.path.join(root, "cues.json"), cue.document())
                cue_atomic_json(_cue_os.path.join(root, "mix.json"), cue.snapshot())
                cue_atomic_json(_cue_os.path.join(root, "sheet.json"), dict(schema=1, steps=self.sheet))
                with open(_cue_os.path.join(root, "cue_log.csv"), "w", encoding="utf-8-sig", newline="") as f:
                    w = _cue_csv.DictWriter(f, fieldnames=["time", "kind", "cue", "handle", "message"])
                    w.writeheader()
                    w.writerows(cue.history)
                with open(_cue_os.path.join(root, "sheet.rpy.txt"), "w", encoding="utf-8") as f:
                    f.write("# 대본에 붙여 넣으세요.\n$ cue.sequence(" + repr(self.sheet) + ", group='scene')\n")
                self.notice("내보내기 완료: " + root)
            except Exception as exc:
                self.notice("내보내기 실패: " + str(exc))

        def check(self):
            report = cue.validate()
            missing = sum(r["status"] == "MISSING" for r in report)
            fallback = sum(r["status"] == "FALLBACK" for r in report)
            self.notice("검사: %d CUE · 누락 %d · 대체/부분 누락 %d" % (len(report), missing, fallback))

        def toggle_pause(self):
            if cue.transport_pause_at is None:
                cue.pause_all()
            else:
                cue.resume_all()

    cue_studio = MiaCueStudio()

