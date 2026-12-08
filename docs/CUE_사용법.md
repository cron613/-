# MIA CUE 사용법

게임은 외부 Python 패키지 없이 Ren’Py 8.4.1에서 실행합니다. 도구 창은 1280×720 이상을 권장합니다. 스토리에 연결한 실제 합성 음향과 음향을 편집하는 작업창을 함께 제공합니다.

## 처음 쓰기

기존 프로젝트의 `game/`에 이 배포본의 `game/`을 복사합니다. 기존 `gui.rpy`, `screens.rpy`, `options.rpy`, `gui/`는 유지하고, 시작 스크립트는 배포본의 `script.rpy`를 사용합니다. 처음 만드는 경우 Ren’Py 런처에서 한국어 빈 프로젝트를 만든 다음 복사합니다.

시작하면 1부의 장면 음향이 자동으로 실행됩니다. 개발 중 F8을 눌러 작업창을 엽니다. `test.tone`을 골라 미리듣기를 누르면 설치를 확인할 수 있습니다. 별도 진단 장면은 개발 콘솔에서 `jump cue_audio_demo`로 실행합니다.

## 작업창

| 탭 | 기능 |
|---|---|
| 라이브러리 | 검색, 버스별 필터, 음원 등록·복제, 경로와 음량/좌우/페이드 편집, 구간 반복, 미리듣기 및 위치 이동 |
| 공간 | 음악 없는 장소 비교, 가까운/먼 발걸음, 같은 종의 네 공간 비교, 긴장 레이어 조절 |
| 믹서 | 마스터 및 버스별 음량, MUTE/SOLO, 음색, 장면 팔레트 라이브 적용, 믹스 복원 |
| 큐 시트 | 시작 기준 시각에 CUE 배치, 실행, 예약 취소, 행 삭제 |
| 상태 / 로그 | 재생 중인 CUE, 파일 위치, 설정 게인, 정지, 최근 기록 |

숫자 필드와 경로 필드는 클릭하면 편집할 수 있습니다. 여러 변형 음원은 경로를 `|`로 구분합니다. `적용`은 등록표를 바꾸며 다음 재생부터 반영합니다. 미리듣기는 입력 내용을 먼저 적용합니다.

미리듣기는 preview 전용 채널을 씁니다. 본편 음악을 교체하지 않으며 음성 덕킹도 만들지 않습니다. preview는 Ren’Py의 효과음 믹서에 연결되므로 음악 버스의 실제 게임 출력과 음량이 다를 수 있습니다. 실제 장면의 믹싱은 믹서에서 확인합니다. 장면 팔레트 버튼과 큐 시트 실행은 본편 버스를 직접 제어합니다.

`설정 저장`은 현재 PC의 게임 저장 경로 아래 `mia_cue/overrides.json`에 등록표와 믹스를 저장합니다. 다음 실행에도 적용됩니다. 이 파일은 개인 설정입니다. `설정 재로드`는 원본에 개인 설정을 적용하고, `원본 읽기`는 개인 설정을 무시하여 원본 등록표를 읽습니다. 원본 읽기만으로 저장한 개인 설정 파일이 삭제되지는 않습니다.

`내보내기`는 같은 폴더에 `cues.json`, `mix.json`, `sheet.json`, `sheet.rpy.txt`, `cue_log.csv`를 만듭니다. 결과 경로는 하단 메시지에 표시됩니다. 배포할 때는 내보낸 `cues.json`을 `game/audio/cues.json`으로 복사합니다. 믹스는 별도 JSON이며 `cue.restore(...)`에 넘기거나 등록표의 개별 gain으로 옮깁니다.

## 대본 함수

아래 코드는 `.rpy` 대본의 Python 줄입니다. 반환되는 핸들은 해당 재생 한 건을 가리키는 정수이며, 누락·쿨다운·우선순위 제한으로 재생하지 못하면 `None`입니다.

```renpy
# 등록된 장면 전체: 음악과 환경음이 함께 전환되고 이전 장면의 예약이 취소됩니다.
$ cue.scene("eden", seconds=1.8)

# 단일 효과음과 반복 횟수. repeat=3은 총 세 번입니다.
$ hit = cue.play("detail.lock", gain=0.4, pan=0.0, repeat=1)
$ cue.play("bell.normal", repeat=3)

# 음악/환경음 두 채널 교차 전환. 같은 CUE가 이미 울리면 이어가기.
$ cue.crossfade("music.memory", seconds=2.0, if_changed=True)

# 한 재생 / 동일 ID 전체 / 버스 전체 / 모든 소리 정지.
$ cue.stop(hit, fadeout=0.15)
$ cue.stop("sfx.phone_ring", fadeout=0.1)
$ cue.stop("music", fadeout=1.0)
$ cue.stop_all(fadeout=0.05)

# 현재 소리를 비워 대사를 드러내기. 기본값은 종의 잔향을 보존합니다.
$ cue.silence(seconds=0.4)
$ cue.moment(seconds=3.0, amount=0.02)

# 재생 중 음량과 좌우 이동. target은 핸들, CUE ID, 버스 중 하나입니다.
$ cue.set_gain(hit, 0.3, seconds=0.5)
$ cue.set_pan("sfx", -0.2, seconds=1.0)
$ cue.set_bus("music", gain=0.7, seconds=1.2)
$ cue.set_master(0.8)

# 개별 버스 / 전체 재생과 예약 시간을 정지하고 이어가기.
$ cue.pause("ambience", True)
$ cue.pause("ambience", False)
$ cue.pause_all()
$ cue.resume_all()
```

`stop_all()`은 현재 소리뿐 아니라 페이드 중인 꼬리, 예약, 공간 소리 발생기, 공간 레이어, 재생 대기열, 수동 덕킹을 지웁니다. 기본적으로 cancel_pending=True입니다. 예약을 보존하려는 특별한 경우에만 `cancel_pending=False`를 지정합니다. 일시정지 자체는 해제하지 않습니다. 새 파트나 로드 때는 `cue.reset()`으로 정리합니다.

## 음성·덕킹·음색

```renpy
# 녹음한 음성을 등록하면 음성 재생 동안 음악/환경음이 자동으로 내려갑니다.
$ cue.register("voice.haruka.001", files=["audio/voice/haruka_001.ogg"], bus="voice", gain=0.7)
$ cue.play("voice.haruka.001")

# Ren’Py의 표준 voice 문도 감지합니다.
voice "audio/voice/haruka_001.ogg"
haruka "……다시."

# 수동 덕킹은 토큰으로 해제합니다. 동시에 걸리면 가장 낮은 값이 적용됩니다.
$ cue.duck("recording", amount=0.35, seconds=0.15)
$ cue.unduck("recording", seconds=0.5)
$ cue.duck("moment", amount=0.1, duration=2.5)

# 버스 음색은 개별 CUE 음색보다 우선하며, dry는 개별 CUE 음색으로 돌아갑니다.
$ cue.set_bus("voice", effect="telephone")
$ cue.set_bus("ambience", effect="muffled")
$ cue.set_bus("bell", effect="hall")
$ cue.set_bus("bell", effect="dry")
```

실제 음성 녹음은 포함하지 않았습니다. `test.voice`는 덕킹 확인용 합성 신호입니다. `meea_v`처럼 화면의 화자 이름만 ‘목소리’인 대사는 녹음 음성으로 판정하지 않습니다. 음성 자동 덕킹과 여러 수동 덕킹은 서로의 토큰을 지우지 않습니다.

## 큐 시트와 대기열

```renpy
# at은 이 함수를 실행한 시점부터의 초입니다. 대사를 막지 않고 예약합니다.
$ cue.sequence([
    {"at": 0.0, "cue": "detail.lock", "gain": 0.3},
    {"at": 0.6, "cue": "detail.lock", "gain": 0.3},
    {"at": 1.2, "cue": "detail.lock", "gain": 0.3},
], group="door")

# 같은 시각의 이벤트는 등록 순서를 지킵니다. 같은 그룹은 기본적으로 교체됩니다.
$ token = cue.schedule(3.0, "detail.drop", group="lab")
$ cue.cancel(token)
$ cue.cancel("door")

# 현재 버스의 모든 소리와 페이드가 끝난 뒤 순서대로 재생합니다.
$ cue.play("test.tone")
$ cue.queue("test.bell", bus="ui")
$ cue.clear_queue("ui")
```

예약 취소는 이미 울리는 소리를 멈추지 않습니다. 반복 음악이 버스를 점유하는 동안 해당 버스의 대기열은 기다립니다. 반복 곡을 명시적으로 정지한 뒤 다음 큐가 진행되게 하세요. 대기열은 엔진의 주기 갱신을 통해 넘어가므로 트랙 간 샘플 단위 무간격 연결용이 아닙니다. 끊김 없이 이어야 하는 음악은 하나의 파일에 인트로/루프 구간을 설정하세요.

예약 갱신은 약 20Hz입니다. 대본의 `pause`가 없어도 동작하지만, 운영체제 지연·디코딩·엔진 정지의 영향을 받습니다. 샘플 단위 타임코드나 DAW의 오디오 렌더러는 아닙니다. 같은 대본 프레임에 준비한 여러 소리를 맞추려면 `cue.play(..., sync=True)`를 사용할 수 있습니다.

## 등록표

`game/audio/cues.json`은 schema=1의 JSON입니다. `cues`는 ID와 정의의 사전, `scenes`는 장면별 beds/spots의 사전입니다.

```json
{
  "schema": 1,
  "cues": {
    "music.example": {
      "title": "연구실 음악",
      "files": ["audio/bgm/lab_a.ogg", "audio/bgm/lab_b.ogg"],
      "fallback": ["audio/mia_original/pressure.ogg"],
      "bus": "music",
      "gain": 0.45,
      "pan": 0.0,
      "loop": true,
      "start": 0,
      "end": 60,
      "loop_start": 8,
      "fadein": 1.5,
      "fadeout": 1.0,
      "priority": 40,
      "cooldown": 0,
      "max_instances": 1,
      "effect": "dry",
      "tags": ["lab", "tension"],
      "notes": "0~8초 인트로, 이후 8~60초 반복"
    }
  },
  "scenes": {
    "lab": {
      "beds": [{"cue": "music.example", "gain": 0.4}],
      "spots": []
    }
  }
}
```

| 항목 | 의미 |
|---|---|
| files | 사용 가능한 기본 파일 중 무작위 선택. 두 개 이상이면 직전 변형을 피함 |
| fallback | 기본 파일이 모두 없을 때 목록의 첫 번째로 존재하는 파일 사용 |
| gain / pan | 선형 음량 0~1 / 좌우 -1~1 |
| start / end | 파일 기준 시작/끝 초. end=null이면 끝까지 |
| loop_start | 인트로 이후 반복할 시작 초. loop=true일 때 start 이상 end 미만 |
| fadein / fadeout | 초 단위 진입/퇴장 길이 |
| priority | -100~100. 채널이 가득 차면 더 높은 우선순위의 소리를 보호 |
| cooldown | 같은 CUE의 재호출 최소 간격. 미리듣기는 우회 |
| max_instances | 같은 ID/버스의 동시 재생 수 제한. 초과 시 오래된 재생 교체 |
| effect | dry / telephone / muffled / hall / small_room / lab / corridor / chamber |
| tags / notes | 검색 태그 / 제작 메모 |

한 장면의 beds는 music과 ambience 버스에 각각 하나씩 넣습니다. spots는 `{at, cue, gain...}` 형태입니다. `cue.scene()`은 이전 장면의 `__scene__`, `__clock__` 예약을 취소하고 두 배경 버스의 대기열도 정리합니다. 다른 목적으로 만든 사용자 그룹은 보존합니다. 장면 전환 자체는 기존 종이나 전화 효과음을 자동으로 자르지 않으므로 명시적인 대본 정지 호출을 사용합니다.

파일명은 game/ 기준 상대 경로입니다. 절대 경로, 경로 역주행, 원시 `<from...>` 코드는 등록표에서 허용하지 않습니다. 잘못된 등록표는 현재 정상 등록표를 교체하지 않습니다. 재생 실패·누락은 로그로 남기고 게임 대사는 진행합니다.

## 채널과 믹스

| 버스 | 채널 수 | 연결된 Ren’Py 환경설정 |
|---|---:|---|
| music | 2 | 음악 |
| ambience | 2 | 효과음 |
| foley | 6 | 효과음 |
| sfx | 8 | 효과음 |
| bell | 2 | 효과음 |
| voice | 2 | 음성 |
| ui | 2 | 효과음 |
| preview | 1 | 효과음 |

음악과 환경음의 새 재생은 이전 재생을 교차 전환합니다. 아주 빠른 연속 전환에서는 두 채널 중 오래된 꼬리를 회수합니다. 서로 다른 두 곡의 박자를 맞추거나 시간 늘이기를 수행하지 않습니다.

출력에는 `원본 파일 × CUE gain × 버스 gain × 마스터 × 덕킹 × Ren’Py 환경설정 음량`이 적용됩니다. 음량은 선형 배율이며 dB가 아닙니다. 여러 파일이 합쳐질 때의 클리핑을 자동 분석하거나 막는 리미터는 없으므로 실제 장치에서 최종 믹스를 확인하세요. 상태 창은 설정 게인을 보여주며 PCM 피크/RMS 레벨 미터가 아닙니다.

## 타이머·저장·배포

개발실이 열린 동안 본편의 절단 타이머는 멈추지만 CUE 예약은 계속 진행됩니다. 모두 일시정지는 CUE 예약 시간도 정지합니다. preview는 전송 정지 중에도 확인할 수 있습니다. 개발실을 닫아도 수동으로 건 일시정지는 유지되므로 필요하면 먼저 계속 재생을 누릅니다.

CUE 핸들과 예약은 현재 실행 세션에만 유효합니다. 로드와 새 파트, 메인 메뉴 진입 시 현재 재생과 예약을 초기화합니다. 재생 위치의 저장/로드 복원은 제공하지 않습니다. 기존 본편의 실제 시각 기반 세이브 문제도 해결 대상으로 확장하지 않았습니다.

다른 게임에 엔진과 개발실을 옮길 때 필요한 것은 `mia_cue.rpy`, `mia_cue_studio.rpy`, `mia_cue_screens.rpy`, `python-packages/mia_cue/`, `audio/cues.json`, 사용 음원, `fonts/`입니다. 세 `.rpy` 파일은 런타임·개발실 로직·화면을 각각 담당합니다. 이 프로젝트의 `mia_elapsed()`와 개발실 타이머 연동 부분은 MIA 전용입니다. 다른 프로젝트는 자체 타이머와 연동하세요. 개발실은 `config.developer`가 켜진 경우에만 F8로 엽니다.

외부 패키지는 게임 실행에 필요하지 않습니다. 합성 음원 재생성 도구만 numpy와 ffmpeg를 사용합니다. `tools/generate_test_audio.py`와 `tools/check_cues.py`는 Python 표준 라이브러리만 사용합니다.

공식 API 참고: [Ren’Py Audio](https://www.renpy.org/doc/html/audio.html), [Audio Filters](https://www.renpy.org/doc/html/audio_filters.html).

공간 레이어·장소별 소리 발생기·거리·긴장 조절은 [공간음향 강화](공간음향_강화.md)를 참고하세요. 강화판에서는 음성 자동 덕킹과 moment가 foley 버스도 함께 낮춥니다.
