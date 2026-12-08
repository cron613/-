"""Regression checks for the public import, CLI and relocated save lookup."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
PACKAGES = ROOT / "game" / "python-packages"
sys.path.insert(0, str(PACKAGES))
import mia_letter as legacy
import mia_letters
from mia_letters import model


class Entrypoints(unittest.TestCase):
    def test_exception_and_model_identity(self):
        # Catching the old exception name must still catch failures from modules.
        self.assertIs(legacy.MiaFormatError, mia_letters.MiaFormatError)
        self.assertIs(legacy.Letter, model.Letter)
        with self.assertRaises(legacy.MiaFormatError):
            mia_letters.decode(b"invalid")

    def test_game_import_does_not_load_cli(self):
        subprocess.run(
            [
                sys.executable,
                "-c",
                "import sys, mia_letter; assert 'mia_letters.cli' not in sys.modules",
            ],
            cwd=PACKAGES,
            check=True,
        )

    def test_existing_cli_and_package_cli(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "input.txt"
            letter = Path(folder) / "letter.mia"
            source.write_text("본문\n" + legacy.MARK + "\n", encoding="utf-8")
            subprocess.run(
                [
                    sys.executable,
                    str(PACKAGES / "mia_letter.py"),
                    "pack",
                    str(source),
                    str(letter),
                ],
                check=True,
            )
            reply = subprocess.run(
                [sys.executable, "-m", "mia_letters", "reply", str(letter), "곧 갈게"],
                cwd=PACKAGES,
                check=True,
                capture_output=True,
            )
            shown = subprocess.run(
                [sys.executable, str(PACKAGES / "mia_letter.py"), "show", str(letter)],
                check=True,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertIn("곧 갈게", shown.stdout)
            self.assertEqual(reply.returncode, 0)

    def test_project_save_fallback_stays_in_game_saves(self):
        expected = os.path.normpath(str(ROOT / "game" / "saves" / legacy.NAME))
        checked = []

        def exists(path):
            checked.append(os.path.normpath(path))
            return os.path.normpath(path) == expected

        with patch.object(model.os.path, "exists", side_effect=exists):
            self.assertEqual(model.find(), expected)
        self.assertEqual(checked[-1], expected)


if __name__ == "__main__":
    unittest.main()
