# 다른 사람이 만든 구성 요소

MIA 자체는 모든 권리 보유(LICENSE)이지만, 아래 구성 요소는 각자의 라이선스를 따릅니다.
배포판을 나눌 때 이 파일과 아래에 적힌 라이선스 파일을 함께 넣어 주세요.

| 구성 요소 | 어디에 | 라이선스 | 원문 |
|---|---|---|---|
| Ren'Py 8.5 엔진 (배포판에 함께 들어감) | 배포판의 `renpy/`, `lib/` | MIT 및 여러 오픈 소스 라이선스 | `licenses/RenPy_LICENSE.txt` |
| 본문 글꼴 MiaCueUI · 한자 글꼴 MiaHanja (Noto Sans CJK 의 일부) | `game/fonts/` | SIL Open Font License 1.1 | `game/fonts/LICENSE.txt` |
| DejaVu Sans (기호 몇 개를 그릴 때, Ren'Py 에 포함) | Ren'Py 안 | Bitstream Vera / DejaVu 라이선스 | Ren'Py 배포판 |
| 환경 녹음 6개 (Freesound) | `game/audio/mia_spaces/` 등 | CC0 1.0 | `docs/환경음_출처.md`, `game/audio/mia_spaces/sources.json` |
| MIT KEMAR 머리 전달 함수 측정 자료 (Bill Gardner, Keith Martin, MIT Media Lab) | `game/audio/hrir/`, 입체 음향 렌더 | 저자 표기 조건으로 자유 사용 | `game/audio/hrir/LICENSE.txt` |
| Go 표준 라이브러리 (MIA 메모장 실행 파일 안에 들어감) | `MIA 메모장*`, `tools/memo_builds/` | BSD 3-Clause (Copyright 2009 The Go Authors) | https://go.dev/LICENSE |

## 직접 만든 것 (LICENSE 를 따름)

- 합성 소리 팔레트 `game/audio/mia_original/` — 프로젝트 도구로 직접 합성 (`game/audio/mia_original/LICENSE.txt` 참고)
- 공간음·추적 장면·놀람 소리 — 위 CC0 녹음과 KEMAR 필터를 재료로 직접 처리·합성
- 미아의 마지막 목소리 `game/audio/voice/` — `tools/mia_rule_voice.py` 규칙 합성 (사람 목소리 녹음 없음)
- 그림 `game/gui/` — 코드로 그린 픽셀 아트와 화면 부품
