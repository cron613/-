# MIA Triple Authorization System — 완료 보고 (2026-12-10)

스펙 원문 7번이 요구한 항목대로 정리. **검증하지 않은 보안 효과는 보장하지 않는다.**

## 1. 변경된 파일 목록

| 파일 | 변경 |
|---|---|
| `docs/PLAN-triple-auth-2026-12-10.md` | 신규(계획 문서) |
| `game/python-packages/mia_authz.py` | 신규 — Python 쪽 승인 게이트 |
| `game/mia_meta.rpy` | `mia_letter_load`/`mia_letter_save`에 게이트 연결 |
| `game/mia_memo.rpy` | `MiaMemoDoc.load()`(둘만 아는 말 경로)에 게이트 연결 |
| `tests/test_authz.py` | 신규 — Python 게이트 단위시험 7개 |
| `tools/mia_memo_go/authz.go` | 신규(`mia_school`) — Zig 호출·판정 로직 |
| `tools/mia_memo_go/authz_stub.go` | 신규(`!mia_school`) — 일반판은 항상 통과 |
| `tools/mia_memo_go/authz_test.go` | 신규 — 단위시험 7개(그중 3개는 실제 가짜 실행파일로) |
| `tools/mia_memo_go/main_windows.go` | 배포 검증·편지 형식 검증을 열기/수리 경로에 연결 |
| `tools/mia_verify_zig/src/main.zig` | 신규 — Zig 검증 도구 본체, 단위시험 9개 |
| `tools/mia_verify_zig/build.zig` | 신규 — 빌드 스크립트 |
| `tools/mia_release.ps1` | 학교판 메모장 뒤에 `mia_verify.exe` 빌드·포함 |

`locked.go`/`sealed.go`/`mia_letter.py`(암호화·복호화 본체)는 **한 줄도 바꾸지 않았다.**

## 2. 의존성 그래프 — 전/후

**전:**
```
게임(Python, mia_letter.py) ──직접──> .mia 파일
독립 메모장(Go, mia_memo_go) ──직접──> .mia 파일
```

**후(학교판에만 해당 — 일반판은 그대로 "전"과 같다):**
```
게임(Python)
  └─ mia_authz.check_letter_request(경로, config.savedir)  [통과해야 다음 단계]
       └─ mia_letter.py(암호화/복호화, 그대로)  ──> .mia 파일

독립 메모장(Go, mia_school 빌드)
  └─ schoolLetterArgs(허용된 파일 위치인가)                [통과해야 다음 단계]
  └─ authz.go → mia_verify.exe(Zig) subprocess             [exit code + JSON]
       ├─ deploy 모드: MIA_무결성.json 재검증(SHA-256, 기존 도구와 같은 포맷)
       └─ letter 모드: .mia 머리말 형식만(복호화 없음)
  └─ (둘 다 통과해야) locked.go/sealed.go(암호화/복호화, 그대로) ──> .mia 파일
```

## 3. 언어별 책임과 호출 관계

| 언어 | 맡은 일 | 부르는 대상 |
|---|---|---|
| Python | 게임 내 편지 요청 검증(저장 폴더 안인가), 실패 시 기존 "파일 없음"/"저장 실패" 문구로 자연스럽게 흘림 | 아무도 안 부름(독립적 재확인) |
| Go | 허용된 파일 위치 검증(`schoolLetterArgs`), Zig 호출·타임아웃·실패 분류, 안전한 파일 저장(`repair.go` 기존 패턴 재사용) | `mia_verify.exe`를 subprocess로 |
| Zig | 배포 무결성 재검증, `.mia` 형식 유효성(복호화 없음), 판정 결과 반환 | 아무도 안 부름(최종 검사자) |

스펙이 "Python→Go→Zig" 한 줄 승인처럼 읽히지만, 실제로는 **같은 파일을 여는 서로 다른 3개 진입점(게임=Python, 독립 메모장=Go, 그 메모장이 부르는 Zig)이 각자 자기 몫을 확인하는 구조**다(계획 문서 Phase 1에서 이미 정정하고 사용자에게 알린 부분).

## 4. 기존 편지 형식 호환성

- `locked.go`/`sealed.go`/`mia_letter.py` 미변경 — v1/v2/v3 포맷, 바이트 레이아웃 전부 그대로.
- `TestSameAsPython`(Go↔Python 바이트 단위 교차검증) 재실행 — 통과.
- Zig의 `letter` 검사는 포맷의 "읽기 전용 상위 필드"(MAGIC·버전·길이)만 보고 **복호화를 전혀 하지 않으므로** 포맷 해석이 둘로 갈릴 위험이 없다.

## 5. 테스트 결과

| 구분 | 결과 |
|---|---|
| `go test ./...` (일반판) | 통과 |
| `go test -tags mia_school ./...` | 통과 (authz 관련 7개 포함, 그중 3개는 실제 임시 실행파일로 승인/거부/시간초과 확인) |
| `zig test src/main.zig` | 9/9 통과 (판정 로직 5 + 배포 검증 4: 정상·변조·없음·손상) |
| `python -m unittest tests.test_letter tests.test_authz` | 21/21 통과 |
| Ren'Py lint (`renpy.exe . lint`) | 오류 없음 |
| 실제 `mia_verify.exe` 수동 종단 시험 | 승인/변조 거부/기준파일 없음 거부/실제 편지 승인/편지 없음 거부/머리말 잘림 거부 — 전부 기대대로 |

## 6. 성능·실행 파일 크기 변화

| 항목 | 전 | 후 |
|---|---|---|
| 메모장(일반판).exe | 4,302,336 바이트 | 변화 없음(스텁만 추가, 거의 0) |
| 메모장(학교판).exe | (없었음) | 4,428,288 바이트 (+약 123KB, authz 호출 코드) |
| `mia_verify.exe`(신규, 별도 파일) | — | 2,317,824 바이트 |
| 일반판 체감 속도 | — | **변화 없음** (학교판에서만 Zig subprocess 호출 — 왕복 보통 수십ms, 2초 타임아웃은 상한일 뿐) |

## 7. 학교 배포판에서 제외된 기능

(기존 커밋에서 이미 적용, 이번에 Zig 바이너리도 같은 원칙으로 합류)
- 범용 암호화 CLI(`tools/mia_letter_cli.py`의 pack/unpack 등 개발자 명령) — 학교판 메모장엔 `runCLI` 자체가 빈 스텁.
- `--web`(브라우저로 열기) 모드, `MIA 메모장 브라우저로 열기.bat`.
- 개발용 메모장 사본("MIA 메모장" 무확장자 실행파일).
- 서명용 비밀키 — 애초에 어느 배포판에도 없음(빌드한 사람 컴퓨터에만).

## 8. 남아 있는 보안 한계 (정직하게)

- **완전한 보안 경계가 아니다**(스펙 1번 그대로) — 같은 컴퓨터를 쓰는, 자기 계정에 로그인할 수 있는 사용자가 `go build`(태그 없이)로 직접 다시 빌드하거나, `mia_verify.exe`를 "항상 ok:true"를 내는 자기 프로그램으로 바꿔 끼우면 이 체계는 그걸 못 막는다. **`mia_verify.exe` 자체는 서명되어 있지 않다** — Go는 "그 경로에 있는 실행파일의 종료코드·출력"만 믿는다(런처 프로젝트의 SLH-DSA 서명 매니페스트와 달리, Go↔Zig 사이엔 암호학적 결속이 없다).
- Python 쪽 확인은 `config.savedir`가 애초에 외부 입력으로 바뀔 길이 없어서, 지금은 "이미 참인 것을 한 번 더 확인"하는 수준이다 — 당장 막아내는 실제 공격 경로가 있다기보다 세 언어가 같은 불변조건을 지킨다는 일관성에 가깝다.
- `main_windows.go`의 실제 GUI 흐름(배포 검증 실패 시 메시지 박스가 뜨고 종료되는 경로 등)은 Win32 창을 직접 띄워야 해서 자동시험으로 못 돌렸다 — 코드 리뷰와, 같은 패턴을 이미 쓰고 있는 런처 프로젝트의 선례로만 뒷받침된다.
- "학교 배포판의 불필요한 기능 포함 여부"는 `mia_release.ps1`의 명시적 제거 단계로 보장되고 있을 뿐, 빌드가 끝난 뒤 "정말 없는지" 자동으로 검증하는 스크립트는 아직 없다.

## 9. 추가 개선이 필요한 사항

- Go↔Zig 사이에도 (과하지 않게) 암호학적 결속을 둘지 — 예를 들어 `mia_verify.exe` 자체도 배포 무결성 매니페스트에 포함시키는 것(이미 `mia_release.ps1`에서 무결성 기준을 만들기 **전에** 넣도록 순서를 맞춰 뒀다 — 그 자체가 첫걸음).
- `mia_release.ps1`에 "학교판 폴더에 금지 목록(python.exe, pack 도구, 비밀키 등)이 하나도 없는지" 자동으로 재확인하는 마지막 단계를 추가하면 7번 항목이 주장이 아니라 검증으로 바뀐다.
- Zig 쪽 `Io` 기반 API는 이번에 설치한 0.17.1 한정 — 다음에 Zig 버전을 올릴 때 다시 깨질 수 있다(이번에도 기억이 아니라 설치된 stdlib 소스/실제 컴파일러 오류로 전부 다시 확인했다).
