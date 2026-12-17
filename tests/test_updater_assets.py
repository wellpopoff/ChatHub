"""Проверка выбора ассетов обновления (без сети и Qt)."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import updater  # noqa: E402


def _release(tag: str, names: list[str]) -> dict:
    return {
        "tag_name": tag,
        "assets": [
            {
                "name": name,
                "browser_download_url": f"https://example.test/{name}",
                "size": 1,
            }
            for name in names
        ],
    }


class UpdaterAssetTests(unittest.TestCase):
    def test_windows_prefers_versioned_installer(self):
        version = updater._normalize_version("v1.3.6")
        release = _release(
            "v1.3.6",
            [
                "chathub-1.3.6-windows.zip",
                "chathub-1.3.6-windows-installer.exe",
                "ChatHubSetup.exe",
            ],
        )
        asset = updater.select_asset(release, "windows")
        self.assertIsNotNone(asset)
        self.assertEqual(asset["name"], "chathub-1.3.6-windows-installer.exe")
        self.assertEqual(
            updater.ASSET_NAMES["windows"].format(version=version),
            "chathub-1.3.6-windows-installer.exe",
        )

    def test_windows_fallback_old_name(self):
        release = _release("v1.3.5", ["ChatHubSetup.exe"])
        asset = updater.select_asset(release, "windows")
        self.assertIsNotNone(asset)
        self.assertEqual(asset["name"], "ChatHubSetup.exe")

    def test_windows_fallback_other_version_name(self):
        release = _release("v1.3.6", ["chathub-1.3.6-windows-installer.exe"])
        asset = updater.select_asset(release, "windows")
        self.assertIsNotNone(asset)
        self.assertEqual(asset["name"], "chathub-1.3.6-windows-installer.exe")

    def test_linux_versioned_installer(self):
        release = _release(
            "v1.3.6",
            [
                "chathub-1.3.6-linux-installer.run",
                "chathub-1.3.6-linux-installer.run.sha256",
            ],
        )
        asset = updater.select_asset(release, "linux")
        self.assertIsNotNone(asset)
        self.assertEqual(asset["name"], "chathub-1.3.6-linux-installer.run")

    def test_macos_dmg_asset(self):
        release = _release(
            "v1.3.5",
            [
                "ChatHub-macOS-arm64.dmg",
                "ChatHub-macOS-arm64.dmg.sha256",
                "chathub-1.3.5-windows-installer.exe",
            ],
        )
        asset = updater.select_asset(release, "macos")
        self.assertIsNotNone(asset)
        self.assertEqual(asset["name"], "ChatHub-macOS-arm64.dmg")

    def test_resolve_sha_from_matching_sidecar(self):
        release = _release(
            "v1.3.6",
            [
                "chathub-1.3.6-windows-installer.exe",
                "chathub-1.3.6-windows-installer.exe.sha256",
            ],
        )
        asset = updater.select_asset(release, "windows")
        self.assertEqual(asset["name"], "chathub-1.3.6-windows-installer.exe")


class UpdaterVersionTests(unittest.TestCase):
    def test_read_version_macos_bundle(self):
        with tempfile.TemporaryDirectory() as tmp:
            contents = Path(tmp) / "Chat Hub.app" / "Contents"
            macos = contents / "MacOS"
            resources = contents / "Resources"
            macos.mkdir(parents=True)
            resources.mkdir(parents=True)
            (resources / "VERSION").write_text("1.3.5\n", encoding="utf-8")
            self.assertEqual(updater.read_version(macos), "1.3.5")
            self.assertEqual(updater.read_version(contents), "1.3.5")

    def test_read_version_source_layout(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "src"
            src.mkdir()
            (root / "VERSION").write_text("1.3.5\n", encoding="utf-8")
            self.assertEqual(updater.read_version(src), "1.3.5")
            self.assertEqual(updater.read_version(root), "1.3.5")

    def test_read_version_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(updater.read_version(Path(tmp)), "unknown")


if __name__ == "__main__":
    unittest.main()
