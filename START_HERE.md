# MIA — 嘉夢(가몽) 소스

처음 여는 사람을 위한 한 장. 바뀐 기록은 `CHANGELOG.md`, 유지보수 원칙은 `docs/유지보수.md`.

## 무엇이 어디에

| 하는 일 | 파일 |
|---|---|
| 본편 대본 13몽 | `game/mia_story.rpy` |
| 폐막 · 둘만 아는 말 · 마지막 목소리 | `game/mia_closing.rpy` |
| 쿠키 이야기 제???몽 | `game/mia_bap.rpy` |
| 편지 · 종료 거부 · 창 제목 · 오류 연출 | `game/mia_meta.rpy` |
| 편지 형식(잠금·인장) — **기준** | `game/python-packages/mia_letters/` (`mia_letter.py`는 호환 진입점) |
| 게임 자체 메모장 · 메모장 띄우기 | `game/mia_memo.rpy` |
| 소리 엔진 | `game/mia_cue.rpy`, `game/python-packages/mia_cue/` |
| 소리 개발실 로직·화면 | `game/mia_cue_studio.rpy`, `game/mia_cue_screens.rpy` |
| 화면 감독 도구·모듈 구조 | `screen-studio/index.html`, `docs/모듈_구조.md` |
| 기록(관찰 오류.txt) | `game/mia_log.rpy` |
| 켤 때 자체 수리 | `game/mia_repair.rpy` |
| 파일 검사(게임 안) | `game/mia_integrity.rpy` |
| MIA 메모장(Go) | `tools/mia_memo_go/` |

## 자주 쓰는 명령 (Windows)

| 할 일 | 명령 | 필요한 것 |
|---|---|---|
| 축제용 배포판 만들기 | `tools\release.bat` | Ren'Py SDK (경로: 환경 변수 `MIA_RENPY` 또는 `-RenPy`) |
| 메모장 다시 빌드 | `tools\memo_build.bat` | Go |
| 무결성 기준 만들기·검사 | `tools\integrity.bat make|check <폴더>` | 없음 |
| 처음 상태로 되돌리기 | `tools\clean.bat` | 없음 |
| 편지 검사 | `python tools/check_letter.py` | 파이썬 (+ Go 있으면 교차 검사) |
| 대사 점검·대본·통계·찾기 | `python tools/mia_dialogue.py check|script|stats|find` | 파이썬 |
| 시험 전체 | `python -m unittest discover -s tests` | 파이썬 |
| 미아 목소리 다시 뽑기 | `python tools/mia_rule_voice.py "대사" 출력.wav` | 파이썬 + numpy |

## 실행 조건 (축제 컴퓨터)

Windows 10/11 64비트 또는 64비트 Linux. 설치할 것 없음(파이썬·Go·Ren'Py 모두 필요 없음).
화면이 안 뜨면 `MIA 안전 모드 1 (DirectX).bat` → `MIA 안전 모드 2 (GLES).bat`.
무슨 일이 있었는지는 저장 폴더(`%APPDATA%\RenPy\MIA-gamong`)의 `관찰 오류.txt`.
