"""편지 승인 게이트(mia_authz.py) 시험. Ren'Py 없이 돈다 — 삼중 승인 체계의
파이썬 쪽. 실패해도 파일을 하나도 건드리지 않는다는 것만큼은 항상 확인한다.

    python -m unittest tests.test_authz -v
"""
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "game", "python-packages"))
import mia_authz as A  # noqa: E402


class CheckLetterRequest(unittest.TestCase):
    def test_accepts_the_normal_letter_path(self):
        with tempfile.TemporaryDirectory() as save_dir:
            path = os.path.join(save_dir, "언니에게.mia")
            ok, reason = A.check_letter_request(path, save_dir)
            self.assertTrue(ok)
            self.assertEqual(reason, "")

    def test_rejects_when_save_dir_itself_is_missing(self):
        ok, reason = A.check_letter_request("whatever", os.path.join(tempfile.gettempdir(), "존재하지-않음-mia-authz"))
        self.assertFalse(ok)
        self.assertEqual(reason, "save_dir_missing")

    def test_rejects_when_save_dir_is_empty_or_none(self):
        for bad in ("", None):
            ok, reason = A.check_letter_request("whatever", bad)
            self.assertFalse(ok)
            self.assertEqual(reason, "save_dir_missing")

    def test_rejects_a_path_outside_the_save_dir(self):
        with tempfile.TemporaryDirectory() as save_dir, tempfile.TemporaryDirectory() as elsewhere:
            path = os.path.join(elsewhere, "언니에게.mia")
            ok, reason = A.check_letter_request(path, save_dir)
            self.assertFalse(ok)
            self.assertEqual(reason, "path_escape")

    def test_rejects_a_subdirectory_of_the_save_dir(self):
        # save_dir 바로 밑만 허용한다 — save_dir/하위폴더/편지.mia 는 막는다.
        with tempfile.TemporaryDirectory() as save_dir:
            sub = os.path.join(save_dir, "하위폴더")
            os.makedirs(sub)
            path = os.path.join(sub, "언니에게.mia")
            ok, reason = A.check_letter_request(path, save_dir)
            self.assertFalse(ok)
            self.assertEqual(reason, "path_escape")

    def test_rejects_a_traversal_attempt(self):
        with tempfile.TemporaryDirectory() as save_dir:
            path = os.path.join(save_dir, "..", "다른편지.mia")
            ok, reason = A.check_letter_request(path, save_dir)
            self.assertFalse(ok)
            self.assertEqual(reason, "path_escape")

    def test_never_touches_the_filesystem(self):
        # 승인/거부 둘 다 — 이 함수가 파일을 만들거나 지우지 않는다.
        with tempfile.TemporaryDirectory() as save_dir:
            before = set(os.listdir(save_dir))
            A.check_letter_request(os.path.join(save_dir, "언니에게.mia"), save_dir)
            A.check_letter_request(os.path.join(save_dir, "..", "x.mia"), save_dir)
            after = set(os.listdir(save_dir))
            self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()
