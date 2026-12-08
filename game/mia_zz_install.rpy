## init 맨 끝 — 모든 init 블록이 끝난 뒤에 한 번.
## 같은 우선순위(999)의 init 블록은 파일 이름 순서로 돈다. 이 파일 이름이 가장 뒤에 오도록 「mia_zz_」로 시작한다.
##
## 왜 init 에서? 게임이 시작된 뒤(start_callbacks)에 store 이름(bell·cue·clock_fn …)을 퓨즈로 바꿔 끼우면
## Ren'Py 는 그 이름들을 「켠 뒤에 바뀐 변수」로 보고 세이브에 넣으려 한다. 퓨즈·함수·람다는 저장할 수 없어서 세이브가 실패한다.
## init 안에서 바꾸면 처음부터 그 값인 것으로 보고 세이브하지 않는다.
## 시험: tests/test_chaos.py SaveSafetyTests

init 999 python:
    mia_guard_install()        # 퓨즈 (game/mia_guard.rpy)
    mia_deps_check_and_log()   # 의존성 점검 (game/mia_deps.rpy)
