#!/usr/bin/env python3
"""하루카 — MIA 공격 시뮬레이션 보고서.

해커 입장에서 MIA를 공격해 보고, 막혔는지(차단)·뚫렸는지(이용당함)·건너뛰었는지를 센다.
전부 임시 폴더·가짜 Ren'Py 위에서만 돈다 — 실제 플레이어의 저장 폴더(%APPDATA%\\RenPy\\MIA-gamong)는
건드리지 않는다. 공격은 전부 실제로 있었던 취약점의 회귀 시험이다(사람 보고로 하나씩 고친 것들).

    python tools/haruka.py                 # 전부
    python tools/haruka.py --list          # 공격 목록만
    python tools/haruka.py --only 편지     # 이름에 '편지'가 들어간 공격만
    python tools/haruka.py --seed 4242     # 퍼징 씨앗을 바꿔 다른 변형으로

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
SEED = 17   # 퍼징 씨앗 — --seed 로 바꾼다. 뚫리면 보고서에 찍힌 씨앗으로 그대로 다시 할 수 있다.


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
    """학교 컴퓨터의 보안 설정으로 편지 파일이 읽기 전용이 됐다.
    윈도우에서는 읽기 전용 파일 위로 바꿔치기(os.replace)가 「액세스 거부」로 막힌다. 리눅스·맥은 파일이 아니라
    폴더 권한만 보고, root 는 권한을 아예 무시한다 — 예전 판 공격은 그래서 리눅스에서 '이용당함'으로 잘못 나왔다.
    이제는 윈도우 규칙을 흉내 내 어느 OS 에서나 같은 판정을 내고, root 가 아니면 진짜 읽기 전용 폴더로도 한 번 더 친다.
    쓰기 실패가 OSError 로만 새야 하고, 원본 편지와 임시 파일(.tmp) 정리는 그대로여야 한다."""
    import mia_letter as L
    real_replace = os.replace

    def windows_replace(src, dst, *a, **k):
        if os.path.exists(dst) and not os.stat(dst).st_mode & stat.S_IWRITE:
            raise PermissionError(13, "액세스가 거부되었습니다 (하루카가 윈도우를 흉내)", dst)
        return real_replace(src, dst, *a, **k)

    def one_round(lock, unlock, mode):
        d = tempfile.mkdtemp(prefix="haruka_")
        path = os.path.join(d, L.NAME)
        original = "언니, 하루카 오기 전 편지.\n" + L.MARK + "\n"
        try:
            L.write_text(path, original)
            lock(d, path)
            weird = None
            try:
                with patch.object(os, "replace", windows_replace) if mode == "윈도우" else _nothing():
                    L.write_text(path, "하루카가 덮어쓰려는 내용\n" + L.MARK + "\n")
            except OSError:
                pass
            except Exception as e:
                weird = "%s: %s" % (type(e).__name__, e)
            finally:
                unlock(d, path)
            if weird:
                return "[%s] OSError 가 아닌 %s 로 새어나간다" % (mode, weird)
            try:
                kept = L.read_text(path)   # write_text 가 말·열쇠 없이 쓴 것은 v1(암호화) — 풀어서 봐야 한다
            except Exception as e:
                return "[%s] 원본 편지를 다시 읽을 수 없음: %s: %s" % (mode, type(e).__name__, e)
            if original != kept:
                return "[%s] 원본 편지 내용이 바뀜: %r" % (mode, kept[:80])
            if os.path.exists(path + ".tmp"):
                return "[%s] 실패한 임시 파일(.tmp)을 안 치움" % mode
            return None
        finally:
            unlock(d, path)
            shutil.rmtree(d, ignore_errors=True)

    rw = stat.S_IWRITE | stat.S_IREAD
    rounds = [("윈도우", lambda d, p: os.chmod(p, stat.S_IREAD), lambda d, p: _quiet(os.chmod, p, rw))]
    real = os.name == "posix" and os.geteuid() != 0
    if real:
        rounds.append(("진짜 읽기 전용 폴더",
                       lambda d, p: (os.chmod(p, stat.S_IREAD), os.chmod(d, stat.S_IREAD | stat.S_IEXEC)),
                       lambda d, p: (_quiet(os.chmod, d, rw | stat.S_IEXEC), _quiet(os.chmod, p, rw))))
    for mode, lock, unlock in rounds:
        bad = one_round(lock, unlock, mode)
        if bad:
            return BREACHED, bad
    extra = " + 진짜 읽기 전용 폴더" if real else " (root 라 진짜 권한 공격은 뜻이 없어 윈도우 흉내만)"
    return BLOCKED, "쓰기 실패가 OSError 로만 새고, 원본·임시 파일 정리는 그대로 — 윈도우 규칙" + extra


class _nothing:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _quiet(fn, *a):
    try:
        fn(*a)
    except OSError:
        pass


# ------------------------------------------------------------------ 편지 위조 · 압축 폭탄 · 변형 퍼징
def _zlib_bomb(raw_size, chunk=1 << 20):
    """raw_size 바이트의 0 을 압축한 zlib 흐름 — 공격자 쪽도 메모리를 쓰지 않게 조금씩 먹인다."""
    import zlib
    c = zlib.compressobj(9)
    zero = b"\0" * chunk
    out = [c.compress(zero) for _ in range(raw_size // chunk)]
    out.append(c.flush())
    return b"".join(out)


def _forge_v1(raw, declared=None, stamp=7):
    """v1 은 열쇠가 없다 — CRC 만 맞추면 누구나 '진짜' 편지를 만든다."""
    import zlib
    import mia_letter as L
    size = len(raw) if declared is None else declared
    head = L._HEAD.pack(L.MAGIC, 1, 0, 7, size, zlib.crc32(raw) & 0xFFFFFFFF, stamp)
    return head + L._xor(zlib.compress(raw, 9), stamp)


def _forge_v1_stream(stream, declared, crc=0, stamp=7):
    import mia_letter as L
    head = L._HEAD.pack(L.MAGIC, 1, 0, 7, declared, crc, stamp)
    return head + L._xor(stream, stamp)


def _forge_v2(raw, key, stamp=7):
    """열쇠 파일을 훔친(혹은 같은 컴퓨터를 쓰는) 사람이 HMAC 까지 맞춘 v2 편지."""
    import zlib
    import mia_letter as L
    salt, nonce = os.urandom(16), os.urandom(16)
    head = L._HEAD2.pack(L.MAGIC, 2, 1, 7, len(raw), stamp, salt, nonce)
    k_enc, k_mac = L._subkeys(key, salt)
    ct = L._stream(k_enc, nonce, zlib.compress(raw, 9))
    return head + ct + L._hm(k_mac, head, ct)


def _forge_v3(raw, word, iters=1000, stamp=7):
    """말을 아는 사람(편지를 받은 사람)이 GCM·HMAC 까지 맞춘 v3 편지. 서명은 엉터리 — 글을 풀기 전에는 못 알아챈다."""
    import struct
    import zlib
    import mia_letter as L
    salt, nonce = os.urandom(16), os.urandom(16)
    master = L._word_master(L.word_key(word), salt, iters)
    pk = b"\0" * 32
    head = L._HEAD3.pack(L.MAGIC, 3, 1, 7, len(raw), stamp, salt, nonce, iters, pk)
    payload = struct.pack("<I", L.SLH_SIG_BYTES) + b"\0" * L.SLH_SIG_BYTES + raw
    k_enc, k_mac = L._subkeys(master, salt)
    ct = L._stream(k_enc, nonce, zlib.compress(payload, 9))
    ct = L.aes_gcm_encrypt(L._aes_key(master, salt), nonce[:12], ct, head)
    return head + ct + L._hm(k_mac, head, ct)


BROKEN_UTF8 = "언니".encode("utf-8") + b"\xff\xfe\xc3"   # 무결성은 다 맞는데 글만 UTF-8 이 아니다


def attack_forged_letters():
    """무결성 검사(CRC·HMAC·AES-GCM)를 전부 통과하지만 글이 UTF-8 이 아닌 편지를 v1·v2·v3 으로 위조해
    저장 폴더에 심고, 게임의 진짜 mia_letter_load() 로 열게 한다. 게임은 MiaFormatError·OSError 만 잡으므로
    UnicodeDecodeError 가 새면 편지를 여는 순간 게임이 멈춘다."""
    from chaos_harness import Stage
    import mia_letter as L
    word, key = "계란말이", os.urandom(32)
    cases = [("v1", lambda d: _forge_v1(BROKEN_UTF8), None),
             ("v2", lambda d: (L.save_key(d, key), _forge_v2(BROKEN_UTF8, key))[1], None),
             ("v3", lambda d: _forge_v3(BROKEN_UTF8, word), word)]
    for ver, make, w in cases:
        s = Stage(install_guard=False)
        s.start()
        data = make(s.tmp.name)
        with open(os.path.join(s.tmp.name, L.NAME), "wb") as f:
            f.write(data)
        try:
            got = s.ns["mia_letter_load"](word=w)
        except Exception as e:
            return BREACHED, "위조한 %s 편지: %s: %s — 편지를 여는 순간 게임이 멈춘다" % (ver, type(e).__name__, e)
        if got not in ("", None, False):
            return BREACHED, "위조한 %s 편지가 '정상 편지'로 열림: %r" % (ver, got[:40])
    return BLOCKED, "v1·v2·v3 위조 편지 셋 다 '손상된 편지'로만 열림"


def attack_zip_bomb():
    """압축 폭탄: 300KB 남짓한 v1 편지가 풀리면 0 이 256MB. 머리말에는 '40바이트'라고 거짓말을 적는다.
    v2·v3 은 풀 크기에 한도를 두지만 v1 은 zlib.decompress 로 끝까지 풀었다 — 3MB 편지면 몇 GB,
    MemoryError 는 MiaFormatError 가 아니라 게임의 except 를 그대로 빠져나간다.
    머리말에 진짜 크기(256MB)를 적은 정직한 폭탄도 같이 던진다."""
    import tracemalloc
    import mia_letter as L
    raw_size = 256 << 20
    stream = _zlib_bomb(raw_size)
    limit = 32 << 20
    for label, declared in (("거짓 크기", 40), ("정직한 크기", raw_size)):
        data = _forge_v1_stream(stream, declared)
        tracemalloc.start()
        try:
            L.decode(data)
            got = "열림"
        except L.MiaFormatError:
            got = None
        except MemoryError:
            got = "MemoryError"
        except Exception as e:
            got = "%s: %s" % (type(e).__name__, e)
        finally:
            peak = tracemalloc.get_traced_memory()[1]
            tracemalloc.stop()
        if got:
            return BREACHED, "[%s] %d바이트 편지 → %s (최고 %dMB)" % (label, len(data), got, peak >> 20)
        if peak > limit:
            return BREACHED, "[%s] %d바이트 편지를 거절하긴 했지만 그 전에 메모리를 %dMB 까지 불렸다" % (
                label, len(data), peak >> 20)
    return BLOCKED, "%dKB 폭탄 둘 다 MiaFormatError, 메모리는 %dMB 아래" % (len(stream) >> 10, limit >> 20)


def attack_mutation_fuzz():
    """진짜로 만든 v1·v2·v3 편지를 하루카가 마구 뜯는다: 모든 머리말 길이로 자르기, 아무 자리 비트 뒤집기,
    여러 바이트 덮어쓰기, 꼬리 붙이기. 결과는 둘 중 하나여야 한다 — 글(str)이 나오거나 MiaFormatError.
    그 밖의 예외(struct.error·IndexError·UnicodeDecodeError·MemoryError…)는 전부 새어나간 것이다.
    --seed 로 같은 공격을 그대로 다시 할 수 있다."""
    import random
    import mia_letter as L
    rng = random.Random(SEED)
    text = "언니, 하루카가 뜯어 볼 편지.\n" + L.MARK + "\n답장"
    key, word = os.urandom(32), "계란말이"
    samples = [("v1", L.encode(text), {}),
               ("v2", L.encode_locked(text, key), {"key": key}),
               ("v3", L.encode_word(text, word, iters=1000), {"word": word})]
    tries = 0
    for ver, good, kw in samples:
        n = len(good)
        heads = sorted({L._HEAD.size, L._HEAD2.size, L._HEAD3.size})
        muts = [good[:k] for k in range(0, heads[-1] + 34)]          # 머리말 근처 모든 길이
        muts += [good[:rng.randrange(n)] for _ in range(40)]         # 아무 데서나 자르기
        for _ in range(250 if ver != "v3" else 120):
            b = bytearray(good)
            kind = rng.randrange(4)
            if kind == 0:
                i = rng.randrange(n)
                b[i] ^= 1 << rng.randrange(8)
            elif kind == 1:
                i = rng.randrange(min(n, heads[-1]))                 # 머리말 쪽을 더 노린다
                b[i] = rng.randrange(256)
            elif kind == 2:
                i = rng.randrange(n)
                b[i:i + 8] = os.urandom(8)
            else:
                b += os.urandom(rng.randrange(1, 64))
            muts.append(bytes(b))
        for m in muts:
            tries += 1
            if ver == "v3":
                L._DECODE_CACHE.clear()
            try:
                out = L.decode(m, **kw)
            except L.MiaFormatError:
                continue
            except Exception as e:
                return BREACHED, "%s 변형 %d번째(길이 %d): %s: %s — 재현: --seed %d" % (
                    ver, tries, len(m), type(e).__name__, e, SEED)
            if not isinstance(out, str):
                return BREACHED, "%s 변형이 글이 아닌 %r 를 돌려줌" % (ver, type(out))
    return BLOCKED, "변형 %d개 전부 글 또는 MiaFormatError (seed %d)" % (tries, SEED)


def attack_planted_tmp_link():
    """같은 컴퓨터를 쓰는 다른 사람(또는 악성 프로그램)이 저장 폴더의 「언니에게.mia.tmp」 자리에
    다른 파일을 가리키는 바로가기(심볼릭 링크·하드 링크)를 심어 둔다. 게임이 다음에 편지를 저장하면
    .tmp 를 열 때 링크를 따라가, 가리키던 파일을 편지 내용으로 덮어쓰게 된다(고치기 전에는 그랬다).
    가리키던 파일은 그대로, 편지 자리에는 진짜 파일이 있어야 한다. 링크를 만들 권한이 없으면(윈도우 일반 계정) 건너뛴다."""
    import mia_letter as L
    tried = []
    for kind, make in (("심볼릭 링크", os.symlink), ("하드 링크", os.link)):
        d = tempfile.mkdtemp(prefix="haruka_")
        try:
            victim = os.path.join(d, "소중한 파일.txt")
            with open(victim, "w", encoding="utf-8") as f:
                f.write("지우면 안 되는 것")
            path = os.path.join(d, L.NAME)
            try:
                make(victim, path + ".tmp")
            except (OSError, NotImplementedError, AttributeError):
                continue
            tried.append(kind)
            try:
                L.write_text(path, "하루카가 심은 바로가기\n" + L.MARK + "\n")
            except Exception as e:
                return BREACHED, "[%s] 저장이 실패함(바로가기 하나로 편지 저장을 막을 수 있다): %s: %s" % (kind, type(e).__name__, e)
            with open(victim, "rb") as f:
                got = f.read()
            if got != "지우면 안 되는 것".encode("utf-8"):
                return BREACHED, "[%s] 바로가기를 따라가 다른 파일을 덮어씀 (%d바이트)" % (kind, len(got))
            if os.path.islink(path):
                return BREACHED, "[%s] 편지 자리가 바로가기로 바뀜" % kind
            if "하루카가 심은" not in L.read_text(path):
                return BREACHED, "[%s] 편지가 제대로 저장되지 않음" % kind
        finally:
            shutil.rmtree(d, ignore_errors=True)
    if not tried:
        return SKIPPED, "이 컴퓨터에서는 링크를 만들 권한이 없어 건너뜀"
    return BLOCKED, "%s — 심어 둔 바로가기만 지우고, 가리키던 파일은 그대로" % "·".join(tried)


def attack_go_planted_tmp_link():
    """같은 공격을 MIA 메모장(Go)의 저장(atomicWrite)에."""
    return _go_test("TestAtomicWriteDoesNotFollowPlantedTmpLink")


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
    ("학교 컴퓨터: 편지 읽기 전용", "편지 파일을 읽기 전용으로 만든다(윈도우 규칙 + 가능하면 진짜 OS 권한)", attack_readonly_save_folder),
    ("위조 편지: 깨진 글", "CRC·HMAC·GCM 은 다 맞고 글만 UTF-8 이 아닌 v1·v2·v3 편지를 게임에 열게 한다", attack_forged_letters),
    ("압축 폭탄", "300KB 짜리 v1 편지가 풀리면 256MB — 메모리를 터뜨린다", attack_zip_bomb),
    ("바로가기 덮어쓰기", "「언니에게.mia.tmp」 자리에 다른 파일로 가는 링크를 심고 편지를 저장시킨다", attack_planted_tmp_link),
    ("메모장 바로가기 덮어쓰기", "같은 링크 공격을 MIA 메모장 저장에 (Go)", attack_go_planted_tmp_link),
    ("편지 변형 퍼징", "진짜 v1·v2·v3 편지를 자르고 뒤집고 덮어써 수백 번 던진다", attack_mutation_fuzz),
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


def run(attacks=None):
    attacks = ATTACKS if attacks is None else attacks
    print("=" * 44)
    print("  하루카 — MIA를 공격해 보는 중 (seed %d)" % SEED)
    print("=" * 44)
    attempted, blocked, breached, skipped = 0, 0, 0, 0
    breach_notes = []
    for i, (name, desc, fn) in enumerate(attacks, 1):
        print("\n[%d/%d] %s" % (i, len(attacks), name))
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


def main(argv):
    global SEED
    import argparse
    ap = argparse.ArgumentParser(description="하루카 — MIA 공격 시뮬레이션")
    ap.add_argument("--list", action="store_true", help="공격 목록만 보여 준다")
    ap.add_argument("--only", metavar="글자", help="이름에 이 글자가 들어간 공격만")
    ap.add_argument("--seed", type=int, default=SEED, help="퍼징 씨앗 (기본 %(default)s)")
    a = ap.parse_args(argv)
    SEED = a.seed
    picked = [t for t in ATTACKS if not a.only or a.only in t[0]]
    if a.list:
        for i, (name, desc, _) in enumerate(ATTACKS, 1):
            print("%2d. %s — %s" % (i, name, desc))
        return 0
    if not picked:
        print("'%s' 가 들어간 공격이 없다. --list 로 이름을 볼 것." % a.only)
        return 2
    return run(picked)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
