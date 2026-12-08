## 글꼴 묶음: 본문은 MiaCueUI(Noto Sans CJK 기반). 한자(嘉夢 등)는 MiaHanja(Noto Sans CJK KR 일부, OFL),
## 이 글꼴들에 없는 기호(— ≈ █ ▸ ─ ‖ ›)는
## Ren'Py에 들어 있는 DejaVuSans에서 빌려 온다. 화면 어디서든 font "mia"로 쓴다.
## 조각 목록(MIA_FONT_PARTS)을 따로 들고 있다 — 글꼴 파일이 빠지면 의존성 관리자(mia_deps.rpy)가
## 그 조각만 Ren'Py 기본 글꼴로 바꿔 묶음을 다시 만든다.
init -100 python:
    MIA_FONT_PARTS = [
        ("DejaVuSans.ttf", 0x2014, 0x2014),
        ("DejaVuSans.ttf", 0x2248, 0x2248),
        ("DejaVuSans.ttf", 0x2588, 0x2588),
        ("DejaVuSans.ttf", 0x25B8, 0x25B8),
        ("DejaVuSans.ttf", 0x2500, 0x2500),   # ─ 편지 구분선 (메모장 모드에서 네모로 보이던 것)
        ("DejaVuSans.ttf", 0x2016, 0x2016),
        ("DejaVuSans.ttf", 0x203A, 0x203A),
        ("fonts/MiaHanja.otf", 0x3400, 0x9FFF),
        ("fonts/MiaCueUI.otf", None, None),
    ]

    def mia_font_group(parts):
        group = FontGroup()
        for path, start, end in parts:
            group.add(path, start, end)
        return group

    config.font_name_map["mia"] = mia_font_group(MIA_FONT_PARTS)
