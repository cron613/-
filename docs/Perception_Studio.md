# MIA Perception Studio

이벤트·매개변수 중심 음향 도구와 긴장 연출을 함께 추가한 버전입니다. 73 CUE와 13개 이벤트 / 106개 클립을 제공합니다. 새 대표 장면과 19개 공간 소스의 내용은 `추적_장면_강화.md`에 있습니다. FMOD SDK를 포함하거나 FMOD Studio의 전체 기능·성능과 동등한 제품은 아닙니다.

## 편집기 실행

1. 압축을 풀고 `studio/index.html`을 데스크톱 Chrome/Edge로 엽니다.
2. **game 폴더 연결**에서 같은 배포본의 `game/`을 선택합니다.
3. 이벤트를 선택해 재생합니다. **추적 장면 듣기**는 52초의 새 대표 장면을 재생합니다. 이전 60초 연출은 이벤트 목록에서 선택할 수 있습니다.
4. 타임라인의 클립을 끌어 시작 시각을 바꾸고, 오른쪽 끝을 끌어 길이를 바꿉니다. 기본 0.25초 맞춤을 끌 수 있습니다.
5. 클립을 고르면 음원·시작·길이·게인·좌우·원본 시작·진입/퇴장·확률·시각 변형을 편집할 수 있습니다.
6. 자동화 대상과 매개변수를 고릅니다. 그래프를 클릭해 점을 추가하거나 좌표를 직접 입력한 다음 **곡선 적용**을 누릅니다.
7. **뱅크 저장**의 `events.json`을 `game/audio/events.json`에 복사합니다. 게임 F9의 **원본 다시 읽기**로 반영합니다.

이벤트 편집은 최대 50단계 실행 취소/복원을 제공합니다. 브라우저에는 편집한 JSON만 보관합니다. 음원은 저장하거나 서버로 보내지 않으며, 브라우저를 다시 열면 game 폴더를 다시 연결해야 합니다. 기존 편집을 복구한 경우 폴더 연결은 복구한 이벤트를 원본으로 덮지 않습니다. 다른 이벤트 파일을 적용하려면 이벤트 불러오기를 사용하세요.

재생 중인 인스턴스는 시작할 때의 정의를 사용합니다. 클립 구조를 바꾼 뒤에는 다시 재생하세요. 매개변수와 믹서 조절은 재생 중에 적용됩니다. 재생 시간은 파형 상단을 클릭해 이동할 수 있습니다.

새 발걸음의 HRTF 처리는 미리 렌더한 스테레오 음원에 포함됩니다. 브라우저와 게임 모두 이를 재생합니다.

## 실제 구현 범위

| 기능 | 브라우저 편집기 | Ren’Py 런타임 |
|---|---|---|
| 이벤트 인스턴스 | 독립 재생, 인스턴스 제한 | 독립 재생, 제한·오래된 인스턴스 정리 |
| 클립 시간 | Web Audio 샘플 시계에 예약 | 기존 약 20Hz 갱신 |
| 매개변수 | 실시간 보간과 자동화 | 실시간 보간과 자동화 |
| 게인·좌우·대역·거리 | AudioParam/필터 노드 | 채널 음량·팬·Lowpass |
| 확률·시각 변형 | 고정 seed로 재현 | 고정 seed로 재현. 난수 알고리즘 차이로 양쪽 결과는 완전히 같지 않음 |
| 스냅샷 | 참조 소유권, 진입/퇴장 보간 | 참조 소유권, 진입/퇴장 보간 |
| 버스 | leaf → world/master, 병렬 잔향 send | Ren’Py 버스 및 곱셈형 스냅샷 게인 |
| 출력 처리 | Lowpass, 컨볼루션 잔향, 보호 압축, soft ceiling | Ren’Py 지원 필터. 브라우저의 출력 보호 체인은 포함하지 않음 |
| 미터 | 실제 PCM의 peak/RMS | 이벤트·음성 수와 설정값 |
| 렌더 | 실제 OfflineAudioContext → PCM WAV | 없음. 렌더한 WAV/변환한 OGG를 음원으로 사용 가능 |
| 게임과 편집기 연결 | JSON 내보내기 / 게임에서 다시 읽기 | 이벤트 뱅크 읽기. 네트워크 Live Update는 제공하지 않음 |
| 지원하지 않는 범위 | FMOD bank 포맷, VST, 고급 전이·템포 정렬, 실시간/개인화 HRTF, FMOD profiler | 샘플 정확 음악 전이, 가상 보이스, 자체 오디오 믹서/DSP 대체 |

브라우저는 최대 64개 실재 음성을 사용하고, Ren’Py 이벤트 레이어는 24개를 예산으로 사용합니다. Ren’Py에는 기존 버스별 물리 채널 제한도 적용됩니다. 예산 초과는 로그에 남깁니다. 디코딩한 버퍼 메모리와 PCM 미터를 표시하지만 FMOD의 실제 믹서 CPU 프로파일러와 같은 측정은 아닙니다.

버스별 MUTE/SOLO·음량은 브라우저 청취와 렌더에 적용합니다. 뱅크 저장 시 버스 음량은 mixer.bus_gains로 저장하고 Ren’Py에도 배율로 적용합니다. MUTE/SOLO는 청취 비교용이며 저장하지 않습니다. 음성 데이터는 메모리에 디코딩하므로 아주 큰 라이브러리를 스트리밍하는 도구로 설계한 것은 아닙니다. WAV는 32kHz / 16-bit / stereo이며 최대 이벤트 렌더 길이는 180초입니다. 마지막 잔향을 위해 2.5초를 추가합니다. MP3 미리듣기는 WAV를 변환한 것입니다.

## 이벤트 뱅크

`audio/events.json`은 CUE 등록표와 분리되어 있습니다. schema=1, kind=mia_event_bank입니다. parameters, events, snapshots, recipes를 포함합니다.

```renpy
# 실행 하나를 얻습니다. 같은 이벤트의 인스턴스 수 제한도 적용됩니다.
$ instance = evt.start("perception.pressure", seed=1707)

# 전역 매개변수. 값은 지정한 smooth 시간 상수로 따라갑니다.
$ evt.parameter("Tension", 0.7)
$ evt.parameter("Distance", 4.0)
$ evt.parameter("Occlusion", 0.6)
$ evt.parameter("Uncertainty", 0.8)
$ evt.parameter("Memory", 0.5)

# 소유 인스턴스의 클립 예약을 취소하고, 꼬리를 남겨 정지합니다.
$ evt.stop(instance)
$ evt.stop(instance, immediate=True)

# 전역 스냅샷. 사용자 버스 게인을 덮어쓰지 않고 배율로 적용합니다.
$ evt.snapshot("focus", 1)
$ evt.snapshot("focus", 0)

# 본편용 연출 상태. 사람의 감정 추정 결과가 아닙니다.
$ perception.state("doubt")
$ perception.state("approach")
$ perception.state("suspended")
$ perception.state("release")

# 기존 전체 정지와 침묵도 이벤트를 함께 정리합니다.
$ cue.stop_all()
$ cue.silence(seconds=0.4)
```

한 이벤트의 클립은 at, duration, cue 또는 choices, gain, pan, loop, source_start, attack, release, probability, jitter, automation, condition을 가질 수 있습니다. jitter_parameter가 있으면 해당 매개변수로 시각 변형의 크기를 조절합니다. 한 클립의 여러 choices는 균등 선택하며, Ren’Py는 같은 클립의 직전 선택을 피합니다. 브라우저는 seed를 고정한 균등 선택입니다.

```json
{
  "id": "approaching_steps",
  "cue": "space.steps_near",
  "at": 0,
  "duration": 12,
  "gain": 0.52,
  "loop": true,
  "attack": 0.03,
  "release": 0.15,
  "automation": {
    "distance": {"parameter": "Timeline", "points": [[0,18],[12,3],[24,3]]},
    "cutoff": {"parameter": "Timeline", "points": [[0,1600],[12,9000],[24,9000]]}
  }
}
```

Timeline은 인스턴스마다 다른 읽기 전용 로컬 시간입니다. 일반 매개변수는 전역 또는 로컬로 정의할 수 있습니다. 로컬 값은 `evt.parameter(name, value, instance=...)`로 지정합니다. 자동화는 음량 배율, 팬, Lowpass 주파수, 거리 감쇠를 지원합니다. 거리는 `1/(1 + 0.22×distance)`입니다. 고급 3D 공간 엔진은 아닙니다.

본편의 복도에서 52초 추적 이벤트, 에덴/여백에서 매개변수 레이어 이벤트를 시작합니다. 다음 장면, 침묵, 전체 정지, 로드 때 정리되며 이전 소리가 뒤늦게 시작하지 않게 했습니다. `cue.set_tension()`도 이벤트의 Tension에 연결합니다. 기존 배경과 이벤트가 기계 레이어를 중복 재생하지 않도록 기본 장면 정의를 수정했습니다.

## 매개변수 뜻

| 값 | 소리에서 바뀌는 것 |
|---|---|
| Tension | 기계 맥동 레이어가 드러나는 비율 |
| Distance | 일부 존재/발걸음의 거리 감쇠 |
| Occlusion | 문·벽 너머처럼 들리게 하는 대역 상한 |
| Uncertainty | 얇은 금속 레이어 및 연결한 클립의 시각 변형 |
| Memory | 익숙한 선율을 느리고 뒤집힌 잔상으로 섞는 비율 |

렌더한 60초 연출은 안정 → 의심 → 접근 → 정지 → 해소를 시간에 따라 전환합니다. 실제 청취에서 어떤 감정이 얼마나 생기는지는 검증하지 않았습니다. 인식 단서를 조합한 창작용 연출이며, 심리 상태를 진단하거나 특정 감정을 보장하는 기능은 없습니다.

## 기존 설정과 설치

등록표 revision=4입니다. 이전 revision 1/2/3의 기본값과 비교해 사용자가 수정한 필드를 이관합니다. 프로젝트에 `mia_events.rpy`, `python-packages/mia_cue/events.py`, `audio/events.json`을 포함해야 합니다. 기존 GUI 파일은 유지하며 `studio/`는 별도 로컬 편집기입니다.

공식 설계 참고: [FMOD Parameters](https://www.fmod.com/docs/2.04/studio/parameters.html), [Authoring Events](https://www.fmod.com/docs/2.04/studio/authoring-events.html). 이 도구는 FMOD 파일 형식이나 SDK를 사용하지 않습니다.
