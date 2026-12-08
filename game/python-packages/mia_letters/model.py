"""편지 본문·답장 모델과 저장 위치 탐색."""

import os
from .constants import MARK, NAME, NOT_FOUND_TEXT
from .sealed import is_word_locked
from .storage import read_sealed, read_text, write_text


# ---------- 편지 ----------
class Letter:
    """body: 답장 표시 줄까지(고치지 않는 부분), reply: 그 아래 답장."""

    def __init__(self, path, text="", word=None, sealed=None):
        self.path = path
        self.word = word
        self.sealed = sealed
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        if MARK in text:
            head, tail = text.split(MARK, 1)
            self.body, self.reply = head + MARK, tail.strip("\n")
        else:
            self.body, self.reply = (
                text.rstrip("\n") + "\n\n" + "─" * 24 + "\n" + MARK,
                "",
            )

    @property
    def text(self):
        return self.body + "\n" + (self.reply + "\n" if self.reply else "\n")

    def save(self, path=None):
        write_text(path or self.path, self.text.replace("\n", "\r\n"), word=self.word)


def find():
    home = os.path.expanduser("~")
    places = [
        os.path.join(os.environ.get("APPDATA", home), "RenPy", "MIA-gamong"),
        os.path.join(home, ".renpy", "MIA-gamong"),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "saves"),
    ]
    for p in places:
        f = os.path.join(p, NAME)
        if os.path.exists(f):
            return os.path.normpath(f)
    raise FileNotFoundError(NAME + NOT_FOUND_TEXT)


def load(path=None, word=None):
    path = path or find()
    if is_word_locked(path):
        text, info = read_sealed(path, word)
        return Letter(path, text, word=info["word"], sealed=info["sealed"])
    return Letter(path, read_text(path))
