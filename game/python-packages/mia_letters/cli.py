"""편지 명령줄과 외부 편집기. 게임에서는 불러오지 않는다."""

import os
import subprocess
import sys
import tempfile
import time
from .codec import header
from .constants import MiaFormatError, MiaLockedError, MiaWordError
from .locked import load_key
from .model import find, load
from .sealed import is_word_locked
from .storage import read_sealed, read_text, write_text

HELP = 'mia_letter.py — 게임과 이 도구가 함께 쓰는 단 하나의 .mia 모듈.\n.mia 편지를 파이썬 표준 라이브러리만으로 직접 읽고 고치는 기능별 모듈로 구성된 도구.\n설치할 것 없음. 파이썬 3.8 이상. Windows / Linux.\n\n명령줄\n    python game/python-packages/mia_letter.py show   [파일]          편지 내용 보기\n    python game/python-packages/mia_letter.py info   [파일]          머리말(버전, 길이, 작성 시각) 보기\n    python game/python-packages/mia_letter.py reply  [파일] "답장"    답장 칸을 바꿔 저장 (빈 문자열이면 지움)\n    python game/python-packages/mia_letter.py edit   [파일]          텍스트 편집기로 열고, 닫으면 다시 .mia로 저장\n    python game/python-packages/mia_letter.py unpack 파일.mia 출력.txt\n    python game/python-packages/mia_letter.py pack   입력.txt 파일.mia\n  [파일]을 빼면 게임 저장 폴더의 언니에게.mia를 찾는다.\n  둘만 아는 말로 잠긴 편지는 말을 물어본다(--word "말" 로 미리 줄 수도 있다).\n\n파이썬에서\n    import mia_letter\n    l = mia_letter.load()            # 또는 load("경로/언니에게.mia")\n    print(l.body, l.reply)\n    l.reply = "곧 갈게"\n    l.save()\n\n형식\n  v3 (지금 게임이 쓰는 형식): 둘만 아는 말로 잠근 편지 — 아래 "v3" 부분 설명 참고\n      말 → PBKDF2-HMAC-SHA256 20만 번 → master(256비트). 열쇠는 어디에도 저장하지 않는다.\n      암호 두 겹: HMAC-SHA256 흐름 암호(원래 쓰던 것) + AES-256-GCM, 바깥 꼬리표 HMAC-SHA256\n      미아의 인장: 본문에 SLH-DSA-SHA2-128f(FIPS 205) 양자내성 서명\n  v1 (잠기지 않은 편지): "MIA\\x1a" | 1 | 0 | 7 | 원문 길이 | CRC32 | 작성 시각 | zlib 본문 XOR SHA-256 흐름\n  v2 (잠긴 편지, 지금 쓰는 형식):\n      "MIA\\x1a" | 2 | 1 | 7 | 원문 길이 | 작성 시각 | salt 16 | nonce 16  (머리말 48바이트)\n      | 암호문 = zlib 본문 XOR HMAC-SHA256(K_enc, nonce‖블록 번호) 흐름\n      | 인증 꼬리표 32 = HMAC-SHA256(K_mac, 머리말‖암호문)\n      K_enc, K_mac = HKDF-SHA256(열쇠 32바이트, salt)\n  256비트 대칭 암호와 SHA-256 만 쓰므로 양자 컴퓨터로도 약 128비트 보안이 남는다(Grover 알고리즘 기준).\n\n열쇠\n  편지를 여는 열쇠는 게임 안에 처음부터 들어 있지만, 봉인(암호화)된 채 한글 글자로 흩어 적혀 있어 바로 쓸 수 없다.\n  엔딩을 보면 게임이 봉인을 풀어 저장 폴더에 「관찰자의 열쇠.key」를 만든다. 그 뒤에야 편지를 읽고 쓸 수 있다.\n  관찰 기록을 초기화하면 열쇠도 사라진다.\n\n게임은 mia_letter 호환 진입점을 import 한다. MIA 메모장(Go, tools/mia_memo_go)도 같은 형식.'


# ---------- 명령줄 ----------
def _editor(path):
    if os.name == "nt":
        return ["notepad.exe", path]
    ed = os.environ.get("VISUAL") or os.environ.get("EDITOR") or "nano"
    return ed.split() + [path]


def main(argv):
    if len(argv) < 2 or argv[1] in ("-h", "--help"):
        print(HELP)
        return 0
    cmd, args = argv[1], list(argv[2:])
    word = None
    if "--word" in args:
        i = args.index("--word")
        word = args[i + 1] if i + 1 < len(args) else ""
        del args[i : i + 2]

    def ask(path):
        """v3 편지면 말을 묻는다(화면에 보이지 않게)."""
        nonlocal word
        if word is None and is_word_locked(path):
            import getpass

            word = getpass.getpass("둘만 아는 말: ")
        return word

    try:
        if cmd in ("show", "info", "edit"):
            path = args[0] if args else find()
            if cmd == "show":
                if is_word_locked(path):
                    text, info = read_sealed(path, ask(path))
                    sys.stdout.write(text)
                    print(
                        "\n[미아의 인장: %s]"
                        % (
                            "확인됨 (SLH-DSA-SHA2-128f)"
                            if info["sealed"]
                            else "맞지 않음 — 누군가 고쳤습니다"
                        ),
                        file=sys.stderr,
                    )
                    if info["reply_signed"] is not None:
                        print(
                            "[언니의 서명: %s]"
                            % (
                                "확인됨"
                                if info["reply_signed"]
                                else "없음 — 다른 프로그램으로 쓴 답장"
                            ),
                            file=sys.stderr,
                        )
                else:
                    sys.stdout.write(read_text(path))
            elif cmd == "info":
                with open(path, "rb") as f:
                    h = header(f.read())
                print(
                    "버전 %(version)d  /  S-%(subject)02d  /  %(size)d바이트" % h
                    + (
                        "  /  잠김(HMAC-SHA256 · 256비트 열쇠)"
                        if h["locked"]
                        else "  /  CRC %(crc)08x" % h
                    )
                )
                if h.get("word"):
                    print(
                        "둘만 아는 말로 잠김 (PBKDF2 %d번) · 미아의 인장 공개키 %s"
                        % (h["iters"], h["pk"].hex())
                    )
                elif h["locked"]:
                    print(
                        "열쇠",
                        (
                            "있음"
                            if load_key(os.path.dirname(os.path.abspath(path)))
                            else "없음 — 엔딩을 보면 생깁니다"
                        ),
                    )
                print(
                    "작성 시각",
                    time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(h["written"])),
                )
            else:
                text = read_text(path, word=ask(path))
                fd, tmp = tempfile.mkstemp(suffix=".txt", prefix="mia_")
                with os.fdopen(fd, "w", encoding="utf-8-sig", newline="") as f:
                    f.write(text)
                try:
                    subprocess.call(_editor(tmp))
                    with open(tmp, encoding="utf-8-sig", newline="") as f:
                        new = f.read()
                finally:
                    os.remove(tmp)
                if new != text:
                    write_text(path, new, word=word if is_word_locked(path) else None)
                    print("저장했습니다:", path)
                else:
                    print("바뀐 내용이 없습니다.")
        elif cmd == "reply":
            path, msg = (
                (args[0], args[1])
                if len(args) >= 2
                else (find(), args[0] if args else "")
            )
            l = load(path, word=ask(path))
            l.reply = msg.replace("\\n", "\n")
            l.save()
            print("저장했습니다:", path)
        elif cmd == "unpack":
            text = read_text(args[0], word=ask(args[0]))
            with open(args[1], "w", encoding="utf-8-sig", newline="") as f:
                f.write(text)
        elif cmd == "pack":
            with open(args[0], encoding="utf-8-sig", newline="") as f:
                write_text(args[1], f.read())
        else:
            print("모르는 명령:", cmd)
            return 2
    except (MiaLockedError, MiaWordError) as e:
        print(e, file=sys.stderr)
        return 3
    except (MiaFormatError, OSError, IndexError) as e:
        print("오류:", e, file=sys.stderr)
        return 1
    return 0
