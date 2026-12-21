"""Проверка правил выбора каталога установки Windows-установщика."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "installers" / "windows"))

import installer_windows as core  # noqa: E402


class InstallerWindowsValidationTests(unittest.TestCase):
    def test_relative_and_empty_paths_rejected(self):
        for value in ("", ".", "relative_dir"):
            with self.subTest(value=value):
                ok, message = core.validate_target(Path(value))
                self.assertFalse(ok)
                self.assertIn("абсолютный", message)

    def test_drive_root_rejected(self):
        root = Path(Path.cwd().anchor)
        ok, _message = core.validate_target(root)
        self.assertFalse(ok)

    def test_home_directory_rejected(self):
        ok, message = core.validate_target(Path.home())
        self.assertFalse(ok)
        self.assertIn("домашний", message)

    def test_non_empty_foreign_folder_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "foreign"
            target.mkdir()
            (target / "personal.txt").write_text("data", encoding="utf-8")
            ok, message = core.validate_target(target)
            self.assertFalse(ok)
            self.assertIn("не пуст", message)

    def test_folder_with_only_chathub_data_allowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "ChatHub"
            (target / "UserData").mkdir(parents=True)
            (target / "config").mkdir()
            (target / "runtime").mkdir()
            (target / "chathub.log").write_text("log", encoding="utf-8")
            ok, message = core.validate_target(target)
            self.assertTrue(ok, message)

    def test_folder_with_only_prepared_runtime_allowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "ChatHub"
            (target / "runtime").mkdir(parents=True)
            ok, message = core.validate_target(target)
            self.assertTrue(ok, message)

    def test_existing_installation_and_empty_folder_allowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            existing = Path(tmp) / "existing"
            existing.mkdir()
            (existing / "VERSION").write_text("1.3.6\n", encoding="utf-8")
            ok, message = core.validate_target(existing)
            self.assertTrue(ok, message)

            empty = Path(tmp) / "empty"
            empty.mkdir()
            ok, message = core.validate_target(empty)
            self.assertTrue(ok, message)


if __name__ == "__main__":
    unittest.main()
