"""MIA 편지 개발 도구.

    python tools/mia_letter_cli.py show   [파일]          편지 내용 보기
    python tools/mia_letter_cli.py info   [파일]          머리말(버전, 길이, 작성 시각) 보기
    python tools/mia_letter_cli.py reply  [파일] "답장"    답장 칸을 바꿔 저장 (빈 문자열이면 지움)
    python tools/mia_letter_cli.py edit   [파일]          텍스트 편집기로 열고, 닫으면 다시 .mia로 저장
    python tools/mia_letter_cli.py unpack 파일.mia 출력.txt
    python tools/mia_letter_cli.py pack   입력.txt 파일.mia
"""

import os
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game" / "python-packages"))
from mia_letter import (
    MiaFormatError, MiaLockedError, MiaWordError, find, header, is_word_locked,
    load, load_key, read_sealed, read_text, write_text,
)


def _editor(path):
    if os.name == "nt":
        return ["notepad.exe", path]
    ed = os.environ.get("VISUAL") or os.environ.get("EDITOR") or "nano"
    return ed.split() + [path]


def main(argv):
    if len(argv) < 2 or argv[1] in ("-h", "--help"):
        print(__doc__)
        return 0
    cmd, args = argv[1], list(argv[2:])
    word = None
    if "--word" in args:
        i = args.index("--word")
        word = args[i + 1] if i + 1 < len(args) else ""
        del args[i:i + 2]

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
                    print("\n[미아의 인장: %s]" % ("확인됨 (SLH-DSA-SHA2-128f)" if info["sealed"] else "맞지 않음 — 누군가 고쳤습니다"),
                          file=sys.stderr)
                    if info["reply_signed"] is not None:
                        print("[언니의 서명: %s]" % ("확인됨" if info["reply_signed"] else "없음 — 다른 프로그램으로 쓴 답장"),
                              file=sys.stderr)
                else:
                    sys.stdout.write(read_text(path))
            elif cmd == "info":
                with open(path, "rb") as f:
                    h = header(f.read())
                print("버전 %(version)d  /  S-%(subject)02d  /  %(size)d바이트" % h
                      + ("  /  잠김(HMAC-SHA256 · 256비트 열쇠)" if h["locked"] else "  /  CRC %(crc)08x" % h))
                if h.get("word"):
                    print("둘만 아는 말로 잠김 (PBKDF2 %d번) · 미아의 인장 공개키 %s" % (h["iters"], h["pk"].hex()))
                elif h["locked"]:
                    print("열쇠", "있음" if load_key(os.path.dirname(os.path.abspath(path))) else "없음 — 엔딩을 보면 생깁니다")
                print("작성 시각", time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(h["written"])))
            else:
                text = read_text(path, word=ask(path))
                import subprocess
                import tempfile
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
            path, msg = (args[0], args[1]) if len(args) >= 2 else (find(), args[0] if args else "")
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


if __name__ == "__main__":
    if os.name == "nt":
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    sys.exit(main(sys.argv))
