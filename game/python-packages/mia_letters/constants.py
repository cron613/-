"""편지 형식의 상수와 공통 예외. Go 구현과 대조하는 기준."""

import hashlib
import struct

MAGIC = b"MIA\x1a"
VERSION = 1
NAME = "언니에게.mia"
MARK = "답장은 이 줄 아래에 쓰면 전해집니다."
# 화면에 나오는 말: 게임(mia_memo.rpy)·Go 메모장(tools/mia_memo_go)이 모두 이 값과 같아야 한다.
# Go 쪽은 시험(TestSameAsPython)이 이 파일을 읽어 자동으로 맞춰 본다 — 여기를 고치면 Go 상수도 같이 고칠 것.
BROKEN_TEXT = "파일이 손상되었습니다."
NOT_FOUND_TEXT = "를 찾을 수 없습니다."  # 앞에 NAME 이 붙는다
_HEAD = struct.Struct("<4sBBHIII")
_SEED = "S-07 / 17일 / 언니에게".encode("utf-8")


KEY_NAME = "관찰자의 열쇠.key"
_KEY_MAGIC = b"MIAK\x01"
_KEY_MASK = hashlib.sha256("S-07 / 열쇠 / 嘉夢".encode("utf-8")).digest()
_HEAD2 = struct.Struct("<4sBBHII16s16s")


class MiaFormatError(ValueError):
    pass


class MiaLockedError(MiaFormatError):
    """열쇠가 없어서 잠긴 편지를 열 수 없음."""


LOCKED_TEXT = "이 편지는 아직 잠겨 있습니다. 엔딩을 본 관찰자만 열 수 있습니다."
WORD_ITER = 200000
_HEAD3 = struct.Struct("<4sBBHII16s16sI32s")
WORD_TEXT = "이 편지는 둘만 아는 말로 잠겨 있습니다."
WRONG_WORD_TEXT = "말이 맞지 않습니다."
WRONG_WORD_RETRY = "말이 맞지 않습니다. 다시 적어 주세요."
SEAL_CTX = b"MIA S-07 letter seal"
REPLY_CTX = b"MIA S-07 reply seal"  # 언니의 서명: 답장에 메모장이 자동으로 찍는 서명


class MiaWordError(MiaFormatError):
    """말이 틀렸거나 없음."""


BACKUP_SUFFIX = ".bak"
