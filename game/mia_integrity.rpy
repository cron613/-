## 파일 검사(무결성) — 설정 › 기록 › 「파일 검사」
## 게임 폴더의 MIA_무결성.json(tools\integrity.bat make 로 만든 기준)과 지금 파일을 SHA-256 으로 비교한다.
## 기준 파일이 없으면 검사하지 않는다. 파이썬이 없는 축제 컴퓨터에서도 게임이 직접 확인할 수 있게.

init python:
    import os as _mi_os, json as _mi_json
    _mi_hash = mia_import("hashlib", MiaMissingModule("hashlib"))

    MIA_INTEGRITY_NAME = "MIA_무결성.json"
    _MI_SKIP_DIRS = {"saves", "cache", "__pycache__", ".git", "tmp", "backups"}

    def _mi_sha(path):
        h = _mi_hash.sha256()
        with open(path, "rb") as f:
            for block in iter(lambda: f.read(1 << 20), b""):
                h.update(block)
        return h.hexdigest()

    def mia_integrity_check():
        """(결과 글, 문제 없음 여부). 없어진 파일·바뀐 파일만 문제로 본다."""
        root = config.basedir
        ref = _mi_os.path.join(root, MIA_INTEGRITY_NAME)
        if not _mi_os.path.exists(ref):
            return "기준 파일(%s)이 없어 검사하지 않았습니다." % MIA_INTEGRITY_NAME, None
        try:
            with open(ref, encoding="utf-8-sig") as f:
                want = _mi_json.load(f)["files"]
        except Exception:
            return "기준 파일을 읽지 못했습니다.", False
        missing, changed = [], []
        for rel, info in want.items():
            p = _mi_os.path.join(root, *rel.split("/"))
            if not _mi_os.path.exists(p):
                missing.append(rel)
            elif _mi_os.path.getsize(p) != info["size"] or _mi_sha(p) != info["sha256"]:
                changed.append(rel)
        if not missing and not changed:
            return "파일 %d개 모두 이상 없습니다." % len(want), True
        lines = []
        if missing:
            lines.append("없어진 파일 %d개: %s" % (len(missing), ", ".join(missing[:4]) + (" …" if len(missing) > 4 else "")))
        if changed:
            lines.append("바뀐 파일 %d개: %s" % (len(changed), ", ".join(changed[:4]) + (" …" if len(changed) > 4 else "")))
        return "\n".join(lines), False

    def mia_integrity_show():
        msg, ok = mia_integrity_check()
        try:   ## 의존성 관리자(mia_deps.rpy)의 점검도 함께
            deps = mia_deps_summary()
            msg += "\n\n" + deps
            if ok and any(not r["ok"] for r in MIA_DEPS_STATUS):
                ok = None
        except Exception:
            pass
        renpy.show_screen("mia_integrity_result", msg=msg, ok=ok)
        renpy.restart_interaction()

screen mia_integrity_result(msg, ok):
    modal True
    zorder 300
    add Solid("#000000aa")
    frame:
        xalign 0.5
        yalign 0.45
        xsize 760
        padding (36, 28)
        background Frame("gui/ui/panel_dark.png", 16, 16)
        vbox:
            spacing 18
            text "파일 검사" font "mia" size 24 color "#ece8e1"
            text msg font "mia" size 18 color ("#9fe0b0" if ok else ("#ff7f8f" if ok is False else "#c9c4bb")) substitute False
            textbutton "닫기" action Hide("mia_integrity_result") style "mui_pill_button" text_style "mui_pill_button_text" xalign 1.0
    key "K_ESCAPE" action Hide("mia_integrity_result")
