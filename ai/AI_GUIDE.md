# MIA Screen Director 1.1 — 외부 AI용 사용 설명

이 프로젝트의 화면 구성을 조작할 때 먼저 이 문서와 `ai/actions.schema.json`을 읽으세요.
화면 좌표를 추측해서 클릭하지 않고 현재 상태 조회와 구조화된 명령을 사용할 수 있습니다.

## 명령줄 도구

프로젝트 루트에서 실행합니다. Python 3.9 이상이며 추가 패키지는 필요 없습니다.

```text
python tools/screen_director_cli.py schema
python tools/screen_director_cli.py inspect --scene lab
python tools/screen_director_cli.py apply --request ai/example-actions.json
```

출력은 JSON입니다. 성공 시 종료 코드 0, 명령 실패 시 2입니다.
명령을 적용해도 `--output`을 생략하면 파일은 변경하지 않습니다.

실제 적용 파일을 만들려면 요청의 `dry_run`을 `false`로 설정하고 다음처럼 실행합니다.

```text
python tools/screen_director_cli.py apply --request ai/my-actions.json --output game/mia_director/director.json
```

`--input`으로 기존 설정 파일을 지정할 수 있습니다.
`--request -`는 표준 입력에서 JSON 요청을 읽습니다.
`--assets-root`의 기본값은 이 프로젝트의 `game`이며, 다른 프로젝트의 이미지 목록을
조회할 때만 해당 game 폴더를 지정합니다.

## 브라우저 조작

`screen-studio/index.html`을 연 뒤 **AI 명령** 버튼을 사용하세요.

1. **현재 AI 상태 · JSON**을 읽습니다.
2. **AI 명령 · JSON**에 요청을 입력합니다.
3. **명령 검증** 버튼을 누르고 **명령 결과 · JSON**을 읽습니다.
4. 요청이 의도와 맞으면 **명령 적용**을 누릅니다.
5. **게임용 JSON 내보내기**로 파일을 보관합니다.

이 필드와 버튼은 고정된 접근성 이름과 `data-mia-*` 속성을 제공합니다.
현재 상태는 `#mia-ai-state`의 JSON에도 담깁니다.
브라우저 자동화 도구의 허용 범위에 따라 위 폼을 조작하거나 다음 공개 API를 사용할 수 있습니다.

```javascript
const api = window.MIA_SCREEN_DIRECTOR;
const state = await api.inspect("lab");
const schema = api.schema();
const result = await api.apply({
  schema: "mia.screen-actions",
  version: 1,
  base_revision: state.revision,
  commands: [{op: "set", scene: "lab", values: {text_size: 30}}]
});
```

`inspect`와 `apply`는 비동기입니다. 브라우저에서의 적용은 메모리상의 편집 상태를 바꿉니다.
실제 파일 저장에는 기존 저장·내보내기 기능을 사용하세요.

## Ren'Py 실행 중 조작

게임 스크립트 또는 개발 콘솔에서 다음 객체를 사용할 수 있습니다.

```python
state = screen_director.ai.inspect("lab")
result = mia_screen_ai_apply({
    "schema": "mia.screen-actions", "version": 1,
    "base_revision": state["revision"],
    "commands": [{"op": "set", "scene": "lab", "values": {"text_size": 30}}]
})
```

또는 외부 AI가 `game/mia_director/actions.json`을 작성한 뒤,
게임의 F10 → AI 탭에서 **명령 파일 검증** 또는 **명령 파일 적용**을 선택할 수 있습니다.
**현재 상태·규격 내보내기**는 Ren'Py 저장 위치 아래 `mia_screen_director/ai/`에
`state.json`과 `actions.schema.json`을 생성합니다.

외부 프로세스에서 CLI로 저장한 뒤 실행 중인 게임에 반영하려면
F10 → 배경 → **원본 읽기**를 사용합니다. 파일 변경을 자동 감시하는 기능은 없습니다.

## 요청 형식

```json
{
  "schema": "mia.screen-actions",
  "version": 1,
  "dry_run": true,
  "commands": [
    {"op": "set", "scene": "lab", "values": {"text_size": 30, "dialogue_y": 0.7}},
    {"op": "copy", "source": "lab", "targets": ["corridor"], "preserve_images": true}
  ]
}
```

| op | 필수 인자 | 동작 |
|---|---|---|
| `set` | `scene`, `values` | 지정한 속성만 변경 |
| `preset` | `scene`, `name` | quiet/readable/system/default 적용 |
| `reset` | `scene` | 해당 장면 전체를 기본값으로 복원 |
| `copy` | `source`, `targets` | 배치 복사. 기본적으로 대상의 배경·겹침 이미지 경로 유지 |

장면 ID는 `prologue`, `lab`, `memory`, `phone`, `corridor`, `eden`, `tail`입니다.
`연구실`, `복도`, `프롤로그` 등 지정된 한국어 이름도 사용할 수 있습니다.
정확한 별칭과 화면 속성의 자료형·허용 범위는 규격 파일에서 조회하세요.

## 실행 규칙

- 한 요청에 최대 100개 명령을 넣을 수 있습니다.
- 요청 전체를 검증한 뒤 반영합니다. 중간 명령이 잘못되면 모두 반영하지 않습니다.
- 성공한 일괄 변경은 실행 취소 한 번으로 되돌릴 수 있습니다.
- `dry_run: true`는 변경 목록과 예상 결과만 반환합니다.
- `base_revision`에 inspect에서 받은 값을 넣으면 그 사이의 수동 변경을 덮어쓰지 않습니다.
- dry run 응답의 `revision`은 **예상 결과**의 값입니다. 실제 적용 시의 `base_revision`은
  검증 전에 inspect에서 받은 값을 계속 사용하거나 다시 inspect해서 받아야 합니다.
- 선택적으로 `request_id`를 지정할 수 있습니다. 동일 요청을 재시도하면 실행 중인
  브라우저/게임의 최근 64개 요청에 한해 기존 응답을 돌려줍니다. `replayed`로 구별합니다.
  같은 ID에 다른 내용이나 다른 dry_run 값을 보내면 오류입니다.
- 이 재시도 기록은 메모리에만 있습니다. 페이지·게임 재시작 또는 CLI 재실행 사이에는 유지되지 않습니다.
- 좌표는 화면 비율 0~1, 문자·여백 크기는 기준 1280×720의 픽셀 단위입니다.
- `dialogue_x + dialogue_w <= 1`, `dialogue_y + dialogue_h <= 1`이어야 합니다.
- AI 명령의 범위 초과 값과 화면 밖 대사창은 자동으로 잘라 맞추지 않고 오류를 반환합니다.
- 이미지 경로는 game 안의 PNG/JPG/WEBP 상대 경로입니다. 미연결 파일은 경고로 반환합니다.

응답의 `ok`, `applied`, `dry_run`, `changes`, `warnings`, `revision`, `persisted`를 확인하세요.
실패 응답은 `error.code`, `error.message`, `error.details`를 제공합니다.
기본 API는 메모리상 구성만 변경합니다. CLI에서 실제 파일을 썼을 때만 `persisted: true`입니다.

이 버전은 외부 AI가 사용할 로컬 인터페이스입니다. AI 모델, API 키, 네트워크 서버,
MCP 서버의 설치·연결은 포함하지 않습니다. 명령줄 또는 브라우저를 조작할 수 있는
외부 에이전트에서 이 규격을 사용하세요.
