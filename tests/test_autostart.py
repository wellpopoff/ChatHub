"""Тесты модуля автозагрузки (без запуска Qt)."""

from __future__ import annotations

import os
import plistlib
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import autostart  # noqa: E402


class AutostartTests(unittest.TestCase):
    @unittest.skipIf(
        sys.platform == "win32",
        "Linux-пути автозагрузки проверяются на POSIX-хосте",
    )
    def test_linux_enable_disable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            app_dir = root / "app"
            app_dir.mkdir()
            (app_dir / "run_linux.sh").write_text("#!/bin/sh\n", encoding="utf-8")
            xdg = root / "xdg"
            with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": str(xdg)}):
                self.assertFalse(autostart.is_enabled(app_dir, "linux"))
                autostart.set_enabled(True, app_dir, "linux")
                desktop = xdg / "autostart" / "chathub.desktop"
                self.assertTrue(desktop.exists())
                text = desktop.read_text(encoding="utf-8")
                self.assertIn(f'Exec="{app_dir}/run_linux.sh"', text)
                self.assertIn(f"Path={app_dir}", text)
                self.assertTrue(autostart.is_enabled(app_dir, "linux"))
                # Повторное включение идемпотентно.
                autostart.set_enabled(True, app_dir, "linux")
                self.assertTrue(autostart.is_enabled(app_dir, "linux"))
                autostart.set_enabled(False, app_dir, "linux")
                self.assertFalse(desktop.exists())
                self.assertFalse(autostart.is_enabled(app_dir, "linux"))
                # Повторное выключение не ошибка.
                autostart.set_enabled(False, app_dir, "linux")

    @unittest.skipIf(
        sys.platform == "win32",
        "Linux-пути автозагрузки проверяются на POSIX-хосте",
    )
    def test_linux_quotes_spaces_and_percent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            app_dir = root / "Chat Hub 100%"
            app_dir.mkdir()
            script = app_dir / "run_linux.sh"
            script.write_text("#!/bin/sh\n", encoding="utf-8")
            xdg = root / "xdg"
            with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": str(xdg)}):
                autostart.set_enabled(True, app_dir, "linux")
                text = (xdg / "autostart" / "chathub.desktop").read_text(
                    encoding="utf-8"
                )
                self.assertIn(
                    'Exec="' + str(app_dir).replace("%", "%%")
                    + '/run_linux.sh"',
                    text,
                )
                self.assertTrue(autostart.is_enabled(app_dir, "linux"))
                # Другой каталог не считается включённым.
                other = root / "other"
                other.mkdir()
                (other / "run_linux.sh").write_text("", encoding="utf-8")
                self.assertFalse(autostart.is_enabled(other, "linux"))

    def test_windows_command_fallbacks(self):
        with tempfile.TemporaryDirectory() as tmp:
            app_dir = Path(tmp).resolve()
            with self.assertRaises(autostart.AutostartError):
                autostart.autostart_command(app_dir, "windows")
            bat = app_dir / "start_windows.bat"
            bat.write_text("@echo off\n", encoding="utf-8")
            self.assertEqual(
                autostart.autostart_command(app_dir, "windows"),
                f'cmd /c "{bat}"',
            )
            runtime = app_dir / "runtime"
            runtime.mkdir()
            pythonw = runtime / "pythonw.exe"
            pythonw.write_text("", encoding="utf-8")
            (app_dir / "app.py").write_text("", encoding="utf-8")
            self.assertEqual(
                autostart.autostart_command(app_dir, "windows"),
                f'"{pythonw}" "{app_dir / "app.py"}"',
            )
            exe = app_dir / "ChatHub.exe"
            exe.write_text("", encoding="utf-8")
            self.assertEqual(
                autostart.autostart_command(app_dir, "windows"),
                f'"{exe}"',
            )

    def test_macos_plist_enable_disable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            app_dir = root / "app"
            app_dir.mkdir()
            bundle = app_dir / "Chat Hub.app"
            bundle.mkdir()
            plist_path = root / "LaunchAgents" / autostart.MACOS_PLIST_NAME
            with mock.patch.object(
                autostart, "macos_plist_path", return_value=plist_path
            ), mock.patch.object(
                autostart, "_macos_bundle_path", return_value=bundle
            ):
                self.assertFalse(autostart.is_enabled(app_dir, "macos"))
                autostart.set_enabled(True, app_dir, "macos")
                self.assertTrue(plist_path.exists())
                with open(plist_path, "rb") as handle:
                    data = plistlib.load(handle)
                self.assertEqual(data["Label"], autostart.MACOS_LABEL)
                self.assertTrue(data["RunAtLoad"])
                self.assertIn(str(bundle), data["ProgramArguments"])
                self.assertTrue(autostart.is_enabled(app_dir, "macos"))
                autostart.set_enabled(False, app_dir, "macos")
                self.assertFalse(plist_path.exists())
                self.assertFalse(autostart.is_enabled(app_dir, "macos"))

    def test_macos_missing_bundle(self):
        with tempfile.TemporaryDirectory() as tmp:
            app_dir = Path(tmp)
            plist_path = app_dir / "agent.plist"
            with mock.patch.object(
                autostart, "macos_plist_path", return_value=plist_path
            ), mock.patch.object(
                autostart, "_macos_bundle_path", return_value=None
            ):
                with self.assertRaises(autostart.AutostartError):
                    autostart.set_enabled(True, app_dir, "macos")

    def test_unsupported_platform(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(autostart.AutostartError):
                autostart.set_enabled(True, tmp, "plan9")


if __name__ == "__main__":
    unittest.main()
