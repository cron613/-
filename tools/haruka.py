#!/usr/bin/env python3
"""하루카 — MIA 공격 시뮬레이션 보고서.

해커 입장에서 MIA를 공격해 보고, 막혔는지(차단)·뚫렸는지(이용당함)·건너뛰었는지를 센다.
전부 임시 폴더·가짜 Ren'Py 위에서만 돈다 — 실제 플레이어의 저장 폴더(%APPDATA%\\RenPy\\MIA-gamong)는
건드리지 않는다. 공격은 전부 실제로 있었던 취약점의 회귀 시험이다(사람 보고로 하나씩 고친 것들).

    python tools/haruka.py

끝나면 「하루카의 쿠키」— 시도·차단·이용당한 횟수를 센 보고서를 찍는다.
공격을 더 추가하려면 ATTACKS 목록에 (이름, 설명, 함수) 를 하나 더 적으면 된다.
"""
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, os.path.join(ROOT, "game", "python-packages"))

BLOCKED, BREACHED, SKIPPED = "차단", "이용당함", "건너뜀"


# ------------------------------------------------------------------ 파이썬 쪽 공격
def attack_truncated_header(version):
    """둘만 아는 말 편지 머리말(v2·v3)을 20바이트는 넘지만 진짜 길이에는 못 미치게 짤라 던진다.
    고치기 전에는 mia_letter.header() 가 struct.error 를 그대로 던져, 게임의 어떤 except 로도 안 잡혔다."""
    import mia_letter as L
    data = L.MAGIC + bytes([version]) + b"\x00" * 30
    try:
        L.decode(data, key=b"\x00" * 32, word="하루카")
    except L.MiaFormatError:
        return BLOCKED, "짤린 머리말을 MiaFormatError 로 돌려보냄"
    except Exception as e:
        return BREACHED, "%s: %s — 게임의 어떤 except 로도 안 잡히고 새어나간다" % (type(e).__name__, e)
    return BREACHED, "짤린 편지가 검증 없이 그냥 열렸다"


def attack_bus_corrupt():
    """타이틀 화면의 「설정」(ShowMenu("preferences"))은 세션이 시작되기 전,
    즉 mia_self_repair(start_callback)가 깨진 persistent 값을 고치기도 전에 열 수 있다."""
    from chaos_harness import Stage
    s = Stage()   # .start() 를 부르지 않음 — 자체 수리가 아직 안 돈 상태
    s.ns["persistent"].mia_bus = "하루카가 심어 둔 쓰레기"
    s.ns["persistent"].mia_bus_mute = 123
    try:
        vals = s.ns["mia_bus_values"]()
        muted = s.ns["mia_bus_muted"]()
    except Exception as e:
        return BREACHED, "%s: %s — 타이틀 화면에서 설정만 눌러도 즉시 터진다" % (type(e).__name__, e)
    if not isinstance(vals, dict) or not isinstance(muted, dict):
        return BREACHED, "타입이 고쳐지지 않음: %r / %r" % (vals, muted)
    return BLOCKED, "자체 수리 전에도 기본값으로 안전하게 되돌림"


def attack_letter_extra_corrupt():
    """persistent.mia_letter_extra 가 리스트가 아니면 .append() 가 바로 터진다(엔딩 중)."""
    from chaos_harness import Stage
    s = Stage()
    s.ns["persistent"].mia_letter_extra = "하루카가 심어 둔 쓰레기"
    try:
        store = s.ns["_mia_letter_store"]()
    except Exception as e:
        return BREACHED, "%s: %s — 엔딩에서 편지를 쓰다가 그대로 터진다" % (type(e).__name__, e)
    if not isinstance(store, list):
        return BREACHED, "타입이 고쳐지지 않음: %r" % (store,)
    return BLOCKED, "편지 기록 목록을 안전하게 되돌림"


def attack_ending_with_damaged_letter():
    """저장 폴더에 짤린 편지를 몰래 두고, 다음 엔딩에서 또 그 편지를 건드리게 한다.
    install_guard=False — 퓨즈가 가리지 않게, 맨 함수 자체가 버티는지 본다."""
    from chaos_harness import Stage
    from pathlib import Path
    s = Stage(install_guard=False)
    s.start()
    letter = Path(s.tmp.name) / "언니에게.mia"
    letter.write_bytes(b"MIA\x1a" + bytes([3]) + b"\x00" * 30)
    s.ns["persistent"].mia_letter_written = True
    s.ns["persistent"].mia_letter_digest = None   # 예전 판 저장(digest 필드가 생기기 전)을 흉내
    try:
        path = s.ns["mia_leave_letter"](open_it=False, word="계란말이")
    except Exception as e:
        return BREACHED, "%s: %s — 다음 엔딩에서 그대로 터진다" % (type(e).__name__, e)
    if not path:
        return BREACHED, "손상된 편지 때문에 새 엔딩의 편지를 아예 남기지 못함"
    return BLOCKED, "손상된 편지가 있어도 엔딩이 끝까지 가고 새 편지를 남김"


# ------------------------------------------------------------------ 랜섬웨어 · 보안 프로그램 시나리오
def attack_ransomware_full_letter():
    """랜섬웨어처럼 편지 파일 전체가 알아볼 수 없는 내용(머리말도 없고 UTF-8 도 아님)으로 바뀐다.
    짤린 머리말 공격과 다르게 길이는 충분하다 — '복구할 거리'가 아예 없는 완전한 손상."""
    from chaos_harness import Stage
    s = Stage(install_guard=False)
    s.start()
    letter = os.path.join(s.tmp.name, "언니에게.mia")
    with open(letter, "wb") as f:
        f.write(os.urandom(4096))
    s.ns["persistent"].mia_letter_written = True
    s.ns["persistent"].mia_letter_digest = None
    try:
        path = s.ns["mia_leave_letter"](open_it=False, word="계란말이")
    except Exception as e:
        return BREACHED, "%s: %s — 랜섬웨어에 걸린 옛 편지 때문에 다음 엔딩에서 터진다" % (type(e).__name__, e)
    if not path:
        return BREACHED, "랜섬웨어에 걸린 편지 때문에 새 엔딩의 편지를 아예 못 남김"
    return BLOCKED, "랜섬웨어로 망가진 옛 편지가 있어도 엔딩이 끝까지 가고 새 편지를 남김"


def attack_ransomware_everything():
    """진짜 랜섬웨어라면 게임 폴더의 데이터 파일과 저장 폴더의 편지를 가리지 않고 전부 암호화한다.
    사운드 데이터 5개 + 저장 폴더의 편지를 한꺼번에 깨뜨리고 처음부터 끝까지 걸어 본다(가벼운 보기가 아니라
    실제로 13몽 전체를 걷는다)."""
    from chaos_harness import Stage
    corrupt = {p: os.urandom(600) for p in (
        "audio/cues.json", "audio/events.json", "audio/cues_v1_defaults.json",
        "mia_director/director.json", "mia_director/actions.json")}
    s = Stage(corrupt=corrupt)
    s.start()
    with open(os.path.join(s.tmp.name, "언니에게.mia"), "wb") as f:
        f.write(os.urandom(4096))
    try:
        done = s.walk(read_seconds=0.05)
    except Exception as e:
        return BREACHED, "%s: %s" % (type(e).__name__, e)
    if not s.alive:
        return BREACHED, s.verdict()
    if done < 150:
        return BREACHED, "대본을 %d줄밖에 못 걸음 — 사실상 멈춘 것과 같다" % done
    return BLOCKED, "데이터 5개 + 편지가 전부 깨져도 대본 %d줄을 끝까지 걸음" % done


def attack_av_blocks_memo_exe():
    """학교 컴퓨터 보안 프로그램이 「MIA 메모장.exe」도, 게임을 메모장 모드로 다시 띄우는 것도 전부 막는다
    (Popen 자체가 거부됨). 그래도 mia_open_memo() 는 예외 없이 False 로 물러나,
    부르는 쪽이 게임 화면 메모장(mia_memo_inline)으로 넘어갈 수 있어야 한다.
    가짜 Ren'Py 는 항상 renpy.linux=True 로 두므로, 여기서는 리눅스판 실행 + 자체 재실행 그 자체는
    쓰지 않는 쪽(둘 다 없음으로) + Popen 전면 차단으로 두 갈래 fallback 을 같이 공격한다."""
    from chaos_harness import Stage
    s = Stage()
    s.start()

    def blocked_popen(*a, **k):
        raise PermissionError("보안 프로그램이 실행을 막았습니다 (하루카가 흉내)")

    try:
        with patch.object(s.ns["_memo_sp"], "Popen", side_effect=blocked_popen), \
             patch.object(s.ns["_memo_os"].path, "exists", return_value=False):
            opened = s.ns["mia_open_memo"]("가짜경로/언니에게.mia")
    except Exception as e:
        return BREACHED, "%s: %s — mia_open_memo 가 예외를 밖으로 내보낸다" % (type(e).__name__, e)
    if opened:
        return BREACHED, "실제로는 못 열었는데 열렸다고 함 — 게임 화면 메모장으로 못 넘어감"
    return BLOCKED, "실행이 전부 막혀도 False 로 조용히 물러나 게임 화면 메모장으로 넘어감"


def attack_font_quarantined():
    """보안 프로그램이 글꼴 파일(fonts/MiaCueUI.otf) 하나를 통째로 격리·삭제했다.
    의존성 관리자(mia_deps.rpy)가 그 조각만 Ren'Py 기본 글꼴로 바꿔야 한다."""
    from chaos_harness import Stage
    s = Stage(missing={"fonts/MiaCueUI.otf"})
    if s.load_errors:
        return BREACHED, "켤 때 오류: %s" % s.load_errors
    s.start()
    try:
        done = s.walk(read_seconds=0.05)
    except Exception as e:
        return BREACHED, "%s: %s" % (type(e).__name__, e)
    if not s.alive or done < 150:
        return BREACHED, "글꼴 하나가 없다고 %s" % s.verdict()
    return BLOCKED, "글꼴 파일이 격리돼도 기본 글꼴로 대체되어 끝까지 감"


def attack_readonly_save_folder():
    """학교 컴퓨터의 보안 설정으로 편지 파일이 읽기 전용이 됐다(진짜 OS 권한 — 흉내가 아니다).
    쓰기 실패가 OSError 로만 새야 하고, 원본 편지와 임시 파일(.tmp) 정리는 그대로여야 한다."""
    import mia_letter as L
    d = tempfile.mkdtemp(prefix="haruka_")
    path = os.path.join(d, L.NAME)
    original = "언니, 하루카 오기 전 편지.\n" + L.MARK + "\n"
    try:
        L.write_text(path, original)
        os.chmod(path, stat.S_IREAD)
        weird = None
        try:
            L.write_text(path, "하루카가 덮어쓰려는 내용\n" + L.MARK + "\n")
        except OSError:
            pass
        except Exception as e:
            weird = "%s: %s" % (type(e).__name__, e)
        finally:
            os.chmod(path, stat.S_IWRITE | stat.S_IREAD)
        if weird:
            return BREACHED, "OSError 가 아닌 %s 로 새어나간다" % weird
        try:
            kept = L.read_text(path)   # write_text 가 말·열쇠 없이 쓴 것은 v1(암호화) — 원문 그대로가 아니라 풀어서 봐야 한다
        except Exception as e:
            return BREACHED, "원본 편지를 다시 읽을 수 없음: %s: %s" % (type(e).__name__, e)
        if original != kept:
            return BREACHED, "원본 편지 내용이 바뀜: %r" % kept[:80]
        if os.path.exists(path + ".tmp"):
            return BREACHED, "실패한 임시 파일(.tmp)을 안 치움"
        return BLOCKED, "쓰기 실패가 OSError 로만 새고, 원본·임시 파일 정리는 그대로"
    finally:
        try:
            os.chmod(path, stat.S_IWRITE | stat.S_IREAD)
        except OSError:
            pass
        shutil.rmtree(d, ignore_errors=True)


# ------------------------------------------------------------------ Go 쪽 공격 (MIA 메모장 · 수리기사)
def _go_test(name):
    go = shutil.which("go")
    if not go:
        return SKIPPED, "Go 가 없어 건너뜀"
    try:
        r = subprocess.run([go, "test", "-run", "^%s$" % name, "./..."],
                            cwd=os.path.join(ROOT, "tools", "mia_memo_go"),
                            capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired:
        return BREACHED, "%s 가 60초 안에 안 끝남(멈춰 버린 것과 같다)" % name
    if r.returncode == 0:
        return BLOCKED, "%s 통과" % name
    tail = (r.stdout + r.stderr).strip().splitlines()[-12:]
    return BREACHED, "%s 실패:\n    " % name + "\n    ".join(tail)


def attack_repair_backup_failure():
    """수리기사가 「상한 원본은 버리지 않는다」며 옆에 두는 자리(.고장-날짜)를 디렉터리로 미리 막아,
    백업 자체를 실패시킨다. 고치기 전에는 백업이 안 됐는데도 제자리를 그냥 덮어 유일한 사본을 지웠다."""
    return _go_test("TestRepairAbortsIfItCannotKeepTheDamagedOriginal")


def attack_web_server_goroutine_crash():
    """컴퓨터에서 직접 돌아가는 프로그램 공격: 브라우저 메모장의 연결 처리 고루틴은
    main() 의 panic 복구(defer guard())가 미치지 않는 범위였다. 그 안에서 뭔가 하나만 패닉해도
    Go 런타임이 프로그램 전체를 끝내 버려, 답장을 쓰던 세션 전체가 날아갈 수 있었다."""
    return _go_test("TestSafeHandleRecoversPanicWithoutKillingGoroutine")


def attack_web_server_unbounded_line():
    """진짜 네트워크 공격: 브라우저 메모장의 HTTP 서버(127.0.0.1)에 토큰도 모른 채 접속해서,
    줄바꿈 없는 데이터를 한없이 흘려보낸다. 몸통(Content-Length)은 1MB 로 막혀 있지만
    그 전 단계(요청 줄·머리글)는 토큰 확인보다도 먼저 읽혀서, 고치기 전에는 한도가 없었다 —
    즉 토큰을 몰라도, 핸들러가 인증을 확인하기도 전에 메모리를 불릴 수 있었다(사전 인증 DoS)."""
    return _go_test("TestHandleRejectsOverlongLineBeforeAuth")


def attack_cli_index_panic():
    """Go CLI: `repair --dry-run`(경로 없음) — --dry-run 을 떼고 나면 인자가 모자라
    rest[2] 가 범위를 벗어나 패닉했다."""
    return _go_test("TestRunCLIRepairWithoutPathDoesNotPanic")


ATTACKS = [
    ("짤린 v2 편지", "옛 형식(v2) 머리말을 20~47바이트로 짤라 던진다", lambda: attack_truncated_header(2)),
    ("짤린 v3 편지", "지금 형식(v3) 머리말을 20~83바이트로 짤라 던진다", lambda: attack_truncated_header(3)),
    ("타이틀 화면 선제공격", "세션이 시작되기 전(자체 수리 전) persistent.mia_bus·mia_bus_mute 를 깨뜨린다", attack_bus_corrupt),
    ("편지 기록 목록 오염", "persistent.mia_letter_extra 를 리스트가 아닌 값으로 바꾼다", attack_letter_extra_corrupt),
    ("손상된 편지로 또 엔딩", "저장 폴더에 짤린 편지를 두고 새 엔딩을 쓰게 한다", attack_ending_with_damaged_letter),
    ("랜섬웨어: 편지 전체 암호화", "편지 파일 전체를 알아볼 수 없는 쓰레기로 바꾼다(머리말도 없음)", attack_ransomware_full_letter),
    ("랜섬웨어: 전부 다", "사운드 데이터 5개 + 편지를 한꺼번에 암호화하고 13몽 전체를 걷는다", attack_ransomware_everything),
    ("보안 프로그램이 메모장 차단", "MIA 메모장.exe 실행과 자체 재실행을 둘 다 막는다(Popen 거부)", attack_av_blocks_memo_exe),
    ("보안 프로그램이 글꼴 격리", "글꼴 파일(fonts/MiaCueUI.otf)을 통째로 없앤다", attack_font_quarantined),
    ("학교 컴퓨터: 편지 읽기 전용", "실제 OS 권한으로 편지 파일을 읽기 전용으로 만든다", attack_readonly_save_folder),
    ("수리기사 백업 실패", "상한 원본을 옆에 두는 자리를 막아 백업 자체를 실패시킨다 (Go)", attack_repair_backup_failure),
    ("수리기사 인자 공격", "'repair --dry-run'(경로 없음)으로 Go CLI 인자 파싱을 공격한다 (Go)", attack_cli_index_panic),
    ("브라우저 메모장 사전 인증 DoS", "토큰 없이 접속해 줄바꿈 없는 데이터를 한없이 흘려보낸다 (Go, 네트워크)", attack_web_server_unbounded_line),
    ("연결 고루틴 패닉으로 전체 종료", "연결 처리 고루틴 안에서 패닉을 내 세션 전체가 죽는지 본다 (Go)", attack_web_server_goroutine_crash),
]


# ------------------------------------------------------------------ 하루카
HARUKA_LINES = {
    BLOCKED: ["...안 열리네.", "이쪽도 막혔어.", "흠, 틈이 없나."],
    BREACHED: ["들어왔다.", "어, 열렸는데?", "여기 하나 찾았어."],
}


def run():
    print("=" * 44)
    print("  하루카 — MIA를 공격해 보는 중")
    print("=" * 44)
    attempted, blocked, breached, skipped = 0, 0, 0, 0
    breach_notes = []
    for i, (name, desc, fn) in enumerate(ATTACKS, 1):
        print("\n[%d/%d] %s" % (i, len(ATTACKS), name))
        print("      %s" % desc)
        t0 = time.monotonic()
        try:
            status, note = fn()
        except Exception as e:   # 공격 스크립트 자체가 고장 — 판정 불가로만 남긴다
            status, note = BREACHED, "하루카의 공격 코드 자체가 깨짐: %s: %s" % (type(e).__name__, e)
        dt = time.monotonic() - t0
        attempted += 1
        if status == BLOCKED:
            blocked += 1
        elif status == BREACHED:
            breached += 1
            breach_notes.append("%s: %s" % (name, note))
        else:
            skipped += 1
        print("      -> %s (%.2fs) — %s" % (status, dt, note))

    print("\n" + "=" * 44)
    print("  하루카의 쿠키")
    print("=" * 44)
    print("  시도한 공격         %d" % attempted)
    print("  막은 공격 (%s)     %d" % (BLOCKED, blocked))
    print("  하루카가 이용당한 횟수 (%s)  %d" % (BREACHED, breached))
    if skipped:
        print("  건너뜀             %d" % skipped)
    print("-" * 44)
    if breached:
        print('  "%s"' % HARUKA_LINES[BREACHED][breached % len(HARUKA_LINES[BREACHED])])
        for note in breach_notes:
            print("    ! " + note)
    else:
        print('  "%s"' % HARUKA_LINES[BLOCKED][attempted % len(HARUKA_LINES[BLOCKED])])
    print("=" * 44)
    return 1 if breached else 0


if __name__ == "__main__":
    sys.exit(run())
