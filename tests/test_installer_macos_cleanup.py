"""Проверка удаления/замены macOS-бандла с read-only Versions."""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "installers" / "macos"))

import installer_macos as im  # noqa: E402


def _make_app(path: Path, version: str, extra: str = "") -> None:
    resources = path / "Contents" / "Resources"
    resources.mkdir(parents=True, exist_ok=True)
    (resources / "VERSION").write_text(version, encoding="utf-8")
    if extra:
        (resources / "marker.txt").write_text(extra, encoding="utf-8")
    versions = (
        path / "Contents" / "Frameworks" / "PyQt6" / "Qt6" / "lib"
        / "QtWebEngineCore.framework" / "Versions"
    )
    (versions / "A").mkdir(parents=True, exist_ok=True)
    (versions / "A" / "QtWebEngineCore").write_text("bin", encoding="utf-8")
    os.chmod(versions / "A" / "QtWebEngineCore", 0o444)
    os.chmod(versions / "A", 0o555)
    os.chmod(versions, 0o555)


class MacOSCleanupTests(unittest.TestCase):
    def test_remove_tree_clears_readonly_versions(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = Path(tmp) / "Chat Hub.app"
            _make_app(app, "1.3.5")
            self.assertTrue(im._remove_tree(app))
            self.assertFalse(app.exists())

    def test_replace_app_removes_readonly_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            payload = root / "payload" / "Chat Hub.app"
            destination = root / "dist" / "Chat Hub.app"
            backup = destination.with_name(destination.name + ".old")
            _make_app(payload, "1.3.6")
            _make_app(destination, "1.3.5", "old")
            _make_app(backup, "1.3.4", "stale-backup")
            logs: list[str] = []

            def fake_ditto(args, timeout=20.0):
                shutil.copytree(args[1], args[2], symlinks=True)
                return 0, ""

            with mock.patch.object(im, "_run", side_effect=fake_ditto):
                im._replace_app(payload, destination, logs.append)

            self.assertEqual(
                (destination / "Contents" / "Resources" / "VERSION").read_text(
                    encoding="utf-8"
                ),
                "1.3.6",
            )
            self.assertFalse(backup.exists())
            self.assertFalse((destination / "Contents" / "Resources" / "marker.txt").exists())

    def test_replace_app_restores_old_on_ditto_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            payload = root / "payload" / "Chat Hub.app"
            destination = root / "dist" / "Chat Hub.app"
            backup = destination.with_name(destination.name + ".old")
            _make_app(payload, "1.3.6")
            _make_app(destination, "1.3.5", "old")

            def failing_ditto(args, timeout=20.0):
                # Имитируем частичную копию с read-only Versions.
                _make_app(Path(args[2]), "1.3.6", "partial")
                return 1, "ditto failed"

            with mock.patch.object(im, "_run", side_effect=failing_ditto):
                with self.assertRaises(im.InstallError):
                    im._replace_app(payload, destination, lambda _line: None)

            self.assertEqual(
                (destination / "Contents" / "Resources" / "VERSION").read_text(
                    encoding="utf-8"
                ),
                "1.3.5",
            )
            self.assertEqual(
                (destination / "Contents" / "Resources" / "marker.txt").read_text(
                    encoding="utf-8"
                ),
                "old",
            )
            self.assertFalse(backup.exists())

    def test_uninstall_removes_readonly_app_and_launch_agent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "Applications"
            app = target / "Chat Hub.app"
            _make_app(app, "1.3.6")
            plist = (
                root / "Library" / "LaunchAgents"
                / "ru.chathub.desktop.autostart.plist"
            )
            plist.parent.mkdir(parents=True, exist_ok=True)
            plist.write_text("plist", encoding="utf-8")
            with mock.patch.object(im.Path, "home", return_value=root):
                im.uninstall(target)
            self.assertFalse(app.exists())
            self.assertFalse(plist.exists())


if __name__ == "__main__":
    unittest.main()
