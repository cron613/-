"""test_native_faults.py 가 장애 주입 라이브러리(LD_PRELOAD)를 건 채로 띄우는 대상.

    python fault_target.py letter <경로> <글> <말>     편지 쓰기(mia_letter.write_text)
    python fault_target.py leave  <저장 폴더> <말>     엔딩에서 편지 남기기(진짜 mia_meta.rpy 의 mia_leave_letter)
    python fault_target.py log    <저장 폴더>          관찰 오류.txt 에 기록(진짜 mia_log.rpy 의 mia_log)

끝까지 가면 마지막 줄에 RESULT <값> 을 찍는다. 예외가 밖으로 나가면 파이썬이 1 로 끝난다.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / 'game' / 'python-packages'))
sys.path.insert(0, str(ROOT / 'tests'))


def main(argv):
    cmd = argv[1]
    if cmd == 'letter':
        import mia_letter
        path, text, word = argv[2], argv[3], argv[4]
        mia_letter.write_text(path, text, word=word or None)
        print('RESULT written')
        return 0
    from chaos_harness import Stage
    stage = Stage()
    stage.ns['config'].savedir = argv[2]
    stage.start()
    if cmd == 'leave':
        result = stage.run('mia_closing.rpy', stage.ns['mia_leave_letter'], open_it=False, word=argv[3])
        print('ESCAPED %d' % len(stage.escaped))
        print('RESULT %r' % (result,))
        return 0
    if cmd == 'log':
        for i in range(50):
            stage.run('mia_log.rpy', stage.ns['mia_log'], '알림', '시험 기록 %d' % i)
        print('ESCAPED %d' % len(stage.escaped))
        print('RESULT logged')
        return 0
    raise SystemExit('모르는 명령: ' + cmd)


if __name__ == '__main__':
    sys.exit(main(sys.argv))
