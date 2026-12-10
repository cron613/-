# MIA Triple Authorization System — 구현 계획

작성일 2026-12-10. 구현 전 소스 분석 + 단계별 계획 (스펙 원문 7번 요구사항에 따름). **아직 코드 없음.**

## Phase 0 — 소스 분석 결과

### 기존 파일 맵
| 파일 | 역할 |
|---|---|
| `game/python-packages/mia_letter.py` | 게임·도구 공유 `.mia` 라이브러리(CLI는 `tools/mia_letter_cli.py`로 이미 분리·커밋됨). `MAGIC=b"MIA\x1a"`, `_HEAD2=struct.Struct("<4sBBHII16s16s")`(v2, 48B), `_HEAD3=struct.Struct("<4sBBHII16s16sI32s")`(v3, 84B). `header()`가 길이별로 v3→v2→v1 순서로 분기, 전부 `MiaFormatError`로 귀결(이미 이번 세션 초반에 truncated-header 버그 수정함). |
| `tools/mia_memo_go/locked.go` | v2: HKDF 하위키 + HMAC-SHA256 스트림. "관찰자의 열쇠.key" 필요. |
| `tools/mia_memo_go/sealed.go` | v3: PBKDF2(20만 회)→HKDF→(HMAC 스트림 1겹 + AES-256-GCM 2겹) + SLH-DSA-SHA2-128f 서명("미아의 인장"). `codec_test.go`의 `TestSameAsPython`이 Python과 바이트 단위 교차검증. |
| `tools/mia_memo_go/letter.go` | `letterPlaces()`(알려진 저장 폴더 목록), `findLetter`/`findLetterForRepair`, `schoolLetterArgs()`(방금 커밋: 절대경로 + 알려진 저장 폴더의 정확한 기본 파일명만 허용 — "허용된 파일 위치 검증"의 기존 전례). |
| `tools/mia_memo_go/repair.go` | 손상 편지 복구. 백업 먼저 뜨고 실패하면 중단(=기존 "오류 시 원본 보존" 전례, `TestRepairAbortsIfItCannotKeepTheDamagedOriginal`로 테스트됨). |
| `tools/mia_memo_go/cli.go`(`!mia_school`) / `cli_school.go`(`mia_school`) | 시험용 decode/repair 명령. 학교판은 빈 스텁. |
| `tools/mia_integrity.ps1` + `game/mia_integrity.rpy` | **이미 존재하는 "독립적 배포 무결성 검사"** — 폴더 전체 SHA-256 매니페스트(`MIA_무결성.json`), PowerShell·Ren'Py 두 구현이 같은 포맷으로 교차 검사 중. |
| `game/python-packages/mia_guard.py` | Fuse/Guard/SafeProxy 회로차단기(오디오 틱 등 범용 안전장치). "승인 실패 시 대체 연출"에 쓸 수 있는 패턴이지만 편지 처리 승인 전용 게이트는 없음 — 신규 필요. |
| `tools/mia_release.ps1` | 방금 커밋: 학교판 메모장을 `-tags mia_school`로 빌드해 축제 배포판에 넣고 개발용 메모장/브라우저 bat 제외. |

### 암호/복호 기능이 쓰이는 곳 (전부 "건드리지 않을 대상")
`locked.go`/`sealed.go`/`mia_letter.py`의 `EncodeLocked`/`decodeLocked`/`EncodeWord`/`DecodeWord`/`read_sealed`/`write_text` 류. 스펙 5번 "기존 암호학 알고리즘을 불필요하게 재작성하지 않는다"에 따라 이번 작업은 **이 함수들을 호출하기 전 단계에서만** 게이트를 추가한다.

### 확인되지 않은 것 (중요)
**이 컴퓨터에 Zig 툴체인이 설치되어 있지 않다** (`zig version` 실행 실패). Zig stdlib API를 지금 기억으로 단정하지 않는다 — Phase 2에서 실제 설치 후 `zig std`/공식 문서로 API를 확인하고 나서 코드를 쓴다 (make-plan 원칙: "문서 존재 ≠ 사용 확인"). 이 계획에서는 Zig 모듈의 **책임과 입출력 모양**만 정하고, 구체적 함수 이름은 비워둔다.

---

## Phase 1 — 선행 조건 + 승인 프로토콜 설계 (설계만, 코드 없음)

1. **Zig 설치**: 최신 stable 버전 설치 → `zig version`으로 확정 → `tools/mia_verify_zig/.zig-version`에 기록(재현 가능한 빌드를 위해, `mia_release.ps1`이 이미 지키는 원칙과 동일).
2. **구조 정정**: 스펙은 "Python→Go→Zig 한 줄로 순서대로 승인"처럼 읽히지만, 실제 호출관계는 그렇지 않다 — 게임이 편지를 읽을 때 Python은 Go/Zig를 부르지 않고 `mia_letter.py`를 직접 쓴다. 따라서 이건 **"같은 .mia 파일을 여는 서로 다른 3개 진입점(게임=Python, 독립 메모장=Go, 메모장이 부르는 무결성 검사=Zig) 각각이 자기 몫의 승인을 통과해야 한다"** 구조다. (사용자 확인 필요 — 아래 열린 질문 참고)
3. **Go↔Zig 통신**(유일하게 실제 프로세스 간 통신이 생기는 지점):
   - 로컬 subprocess만, 네트워크 없음.
   - Go → Zig: 검사 대상 경로를 인자로 전달.
   - Zig → Go: **exit code**(0=승인, 그 외=거부 — 이게 1차 판정 기준) + stdout 한 줄 JSON(`{"ok":bool,"reason":string}`, 사람이 읽을 로그/에러 메시지용, exit code를 뒤집는 용도로 쓰지 않음).
   - 타임아웃: `exec.CommandContext`로 예: 2초. 초과 시 "검사 시간 초과"로 분류.
   - **"모듈 간 통신 오류"의 명시적 판정표**: 바이너리 없음(검증 모듈 누락) / 비정상 종료 코드 / 타임아웃 / stdout이 JSON으로 안 읽힘 / exit 0인데 JSON이 `ok:false` — 전부 "실패"로 통일(어느 것도 "통과"로 새지 않게 fail-closed. exit code와 JSON 중 하나라도 불리한 쪽이면 거부).
4. **기존 무결성 도구와의 관계**: 교체하지 않고 **병행**한다. `mia_integrity.ps1`/`mia_integrity.rpy`는 그대로 두고, Zig는 같은 `MIA_무결성.json` 포맷을 **재사용해서 읽기만** 한다 — 포맷을 또 만들지 않는다(스펙 5번 "불필요한 재작성 금지"와 같은 원칙 확장 적용). Zig의 가치는 "다른 언어로 독립 재구현"이라는 다양성 자체에 있음.

---

## Phase 2 — Zig 검증 모듈 (`tools/mia_verify_zig/`)

**책임** (스펙 3번 Zig 항목 그대로):
- (a) 배포 무결성: `MIA_무결성.json` 매니페스트를 읽어 SHA-256 재계산·비교(해시 계산 자체는 Zig std의 범용 해시 함수 사용 — "새로운 범용 암호화 기능"이 아니라 기존 해시 알고리즘의 재구현이므로 스펙 위반 아님. 단 AES/PBKDF2/SLH-DSA 등은 절대 구현하지 않음).
- (b) 필수 구성요소 확인: MIA.exe·game/·메모장 실행파일 등 존재 목록 확인.
- (c) `.mia` 형식 유효성: `MAGIC`(`"MIA\x1a"`)·버전 바이트·길이 필드가 범위 안인지만 — **복호화하지 않음, 포맷 유효성만**.
- 출력: exit code + stdout 한 줄 JSON(Phase 1에서 정한 모양).

**구현 순서**: Zig 설치 → 공식 문서/`zig std`로 파일 I/O·해시·JSON 직렬화에 쓸 실제 API 확인 → 코드 → `zig test`로 단위시험(정상 매니페스트/손상 매니페스트/파일 없음/깨진 `.mia` 헤더 각각 하나씩).

**검증 체크리스트**: 사람이 공식 문서 링크 + 실제 사용한 함수 서명을 Phase 2 완료 보고에 남긴다(추측 API 금지).

---

## Phase 3 — Go 쪽 게이트 (`tools/mia_memo_go/`)

- 기존 `schoolLetterArgs` 패턴을 일반화 — "허용된 파일 위치 검증"을 별도 함수로 빼서 재사용(학교판·일반판 적용 범위는 열린 질문 3 확정에 따름).
- Zig 바이너리를 Phase 1 프로토콜대로 호출 + 타임아웃 + 실패 분류.
- 실패 시 **기존 파일 변경·삭제 금지** — `repair.go`의 "백업 먼저, 실패하면 중단" 패턴 재사용.
- `locked.go`/`sealed.go`는 손대지 않음 — 게이트는 그 호출 앞단에만 추가.
- 테스트: Zig 바이너리를 가짜 스크립트/모의 실행파일로 대체해 각 실패 분류(exit≠0, 타임아웃, JSON 깨짐, 바이너리 없음)를 모의 시험.

---

## Phase 4 — Python 쪽 게이트 (`game/python-packages/`)

- 신규 소형 모듈(가제 `mia_authz.py`, `mia_guard.py`와는 역할이 달라 별도 파일 — guard는 "핫코드 보호", 이건 "편지 처리 승인").
- 책임: 게임 내 편지 요청이 정상 상태인지 확인(세이브 폴더 정상, persistent 손상 여부 등 — 기존 `mia_settings.rpy`/`mia_meta.rpy`의 `isinstance` 방어 패턴과 동일 철학).
- 승인 실패 시 대체 연출: 기존 "편지 없음/손상" 어휘 그대로, 에러 화면과 섞이지 않게(스펙 4번 — 이미 이 프로젝트의 "서사와 오류를 섞지 않는다" 원칙과 동일).
- 기존 편지·세이브는 읽기 실패해도 절대 쓰지 않음.
- 테스트: 임시 폴더 + 가짜 편지로 정상/누락/손상 각각.

---

## Phase 5 — 배포 파이프라인 연동 (`tools/mia_release.ps1`)

- 방금 커밋한 `-tags mia_school` 빌드 단계 뒤에 Zig 검증 바이너리 포함/제외 규칙 추가.
- 학교 배포판에서 제외: 범용 암호화 CLI(`tools/mia_letter_cli.py`의 pack/unpack 등 개발자 명령), 서명용 비밀키, 불필요한 개발 도구 — 이미 적용 중인 원칙과 동일선상.

---

## Phase 6 — 테스트 요구사항 매핑 (스펙 6번)

| 스펙 요구 | 레이어/파일 | 통과 기준 |
|---|---|---|
| 정상적인 3중 검증 | Go `main_windows_test.go`(신규) | 가짜 정상 편지+정상 Zig stub → 열림 |
| 개별 검증 모듈 실패 | Go | Zig stub exit≠0 → 거부, 원본 불변 |
| 검증 모듈 누락 | Go | Zig 바이너리 경로 없음 → 거부 |
| 무결성 기준 누락/손상 | Zig `*_test.zig` | 매니페스트 없음/변조 → `ok:false` |
| 비정상 종료 | Go | Zig 프로세스 kill 시뮬레이션 → 거부 |
| 기존 편지 호환성 | Go `codec_test.go`(기존) | `TestSameAsPython` 계속 통과 |
| 원본 데이터 보존 | Go | 거부 시 파일 바이트 불변 assert |
| 외부 파일 접근 거부 | Go `letter_test.go`(신규) | `schoolLetterArgs` 류 확장 검사 |
| 기존 회귀 테스트 | 전체 | `go test ./...`(school/non-school 둘 다), `pytest` |
| 학교판 불필요 기능 포함 여부 | `mia_release.ps1` 산출물 검사 | 제외 목록 파일이 실제로 없는지 스크립트로 확인 |

---

## Phase 7 — 최종 보고서 틀 (스펙 7번, 구현 완료 후 채움)

변경 파일 목록 / 변경 전후 의존성 그래프 / 언어별 책임·호출 관계 / 기존 편지 형식 호환성 / 테스트 결과 / 성능·실행파일 크기 변화 / 학교판에서 제외된 기능 / 남아있는 보안 한계 / 추가 개선 필요 사항. **검증하지 않은 보안 효과는 보장하지 않는다**(스펙 원문 그대로 유지).

---

## 열린 질문 — 구현 시작 전 확인 필요

1. Zig 설치를 지금 진행해도 되는지 (새 전역 툴체인 설치).
2. 이 승인 체계 적용 범위: 학교 배포판에만 vs 일반 배포판 포함 전체.
3. Go가 Zig를 **항상** 부를지, 학교 빌드에서만 부를지(일반 사용자는 프로세스 생성 지연 없이 쓰게 할지).
