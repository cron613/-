MIA CUE 음원 폴더
================

이제 별도 파일을 넣지 않아도 1부의 합성 음향이 재생됩니다.
cues.json이 음원 등록표와 장면별 팔레트입니다.
mia_original/: 기존 합성 환경음/선율/종/전화/디테일 25개.
mia_spaces/: 실제 환경 녹음 6종을 바탕으로 편집한 공간음 및 합성 레이어 24개.
출처와 CC0 정보는 mia_spaces/sources.json 및 docs/환경음_출처.md.
cue_test/: 개발용 진단 소리 5개. 본편에서는 재생하지 않습니다.

기존 파일을 교체할 때 다음 경로를 사용하면 포함된 합성음보다 우선합니다:
bell.ogg                    기본 종 (구형 파일도 지원)
bell_normal.ogg             보통 종
bell_low.ogg                낮은 종
bell_cut.ogg                절단 종
bell_far.ogg                멀리서 들리는 종
bell_low1.ogg ~ bell_low5.ogg 반복 구간에서 점차 내려가는 종
phone_ring.ogg              전화벨
reject.ogg                  전화 거절음
vibrate.ogg                 휴대전화 진동

개별 원본 경로 → 기존 공통 대체 파일 → 포함된 합성 음원 순서로 대체합니다.
F8의 ‘파일 검사’는 원본 대신 대체 음원을 쓰는 경우도 구분합니다.
미등록 음원을 넣었다면 ‘폴더에서 음원 등록’을 누르고 CUE의 버스/음량을 설정하세요.

새 파일 경로 예:
 audio/bgm/main.ogg
 audio/bgm/tension.ogg
 audio/ambience/lab.ogg
 audio/voice/haruka_001.ogg

F8에서 설정 저장은 개인 PC 설정입니다. 배포하려면 ‘내보내기’의 cues.json을
이 폴더에 복사하세요. 상대 경로는 game/을 기준으로 씁니다.
