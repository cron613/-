## 글꼴 묶음: 본문은 MiaCueUI(Noto Sans CJK 기반). 한자(嘉夢 등)는 MiaHanja(Noto Sans CJK KR 일부, OFL),
## 이 글꼴들에 없는 기호(— ≈ █ ▸ ─ ‖ ›)는
## Ren'Py에 들어 있는 DejaVuSans에서 빌려 온다. 화면 어디서든 font "mia"로 쓴다.
init -100 python:
    config.font_name_map["mia"] = (FontGroup()
        .add("DejaVuSans.ttf", 0x2014, 0x2014)
        .add("DejaVuSans.ttf", 0x2248, 0x2248)
        .add("DejaVuSans.ttf", 0x2588, 0x2588)
        .add("DejaVuSans.ttf", 0x25B8, 0x25B8)
        .add("DejaVuSans.ttf", 0x2500, 0x2500)   # ─ 편지 구분선 (메모장 모드에서 네모로 보이던 것)
        .add("DejaVuSans.ttf", 0x2016, 0x2016)
        .add("DejaVuSans.ttf", 0x203A, 0x203A)
        .add("fonts/MiaHanja.otf", 0x3400, 0x9FFF)
        .add("fonts/MiaCueUI.otf", None, None))
