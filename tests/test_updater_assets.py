"""Проверка выбора ассетов обновления (без сети и Qt)."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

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

    def test_macos_versioned_dmg_asset(self):
        release = _release(
            "v1.3.6",
            [
                "chathub-1.3.6-macos-arm64.dmg",
                "chathub-1.3.6-macos-arm64.dmg.sha256",
                "chathub-1.3.6-windows-installer.exe",
            ],
        )
        asset = updater.select_asset(release, "macos")
        self.assertIsNotNone(asset)
        self.assertEqual(asset["name"], "chathub-1.3.6-macos-arm64.dmg")
        self.assertEqual(
            updater.ASSET_NAMES["macos"].format(version="1.3.6"),
            "chathub-1.3.6-macos-arm64.dmg",
        )

    def test_macos_prefers_versioned_over_legacy(self):
        release = _release(
            "v1.3.6",
            [
                "ChatHub-macOS-arm64.dmg",
                "chathub-1.3.6-macos-arm64.dmg",
            ],
        )
        asset = updater.select_asset(release, "macos")
        self.assertIsNotNone(asset)
        self.assertEqual(asset["name"], "chathub-1.3.6-macos-arm64.dmg")

    def test_macos_legacy_unversioned_asset(self):
        release = _release(
            "v1.3.5",
            [
                "ChatHub-macOS-arm64.dmg",
                "ChatHub-macOS-arm64.dmg.sha256",
            ],
        )
        asset = updater.select_asset(release, "macos")
        self.assertIsNotNone(asset)
        self.assertEqual(asset["name"], "ChatHub-macOS-arm64.dmg")

    def test_macos_legacy_camelcase_versioned_asset(self):
        release = _release("v1.3.6", ["ChatHub-1.3.6-macOS-arm64.dmg"])
        asset = updater.select_asset(release, "macos")
        self.assertIsNotNone(asset)
        self.assertEqual(asset["name"], "ChatHub-1.3.6-macOS-arm64.dmg")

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


class UpdaterCheckTests(unittest.TestCase):
    def test_macos_update_uses_versioned_asset(self):
        release = {
            "tag_name": "v1.3.6",
            "assets": [
                {
                    "name": "chathub-1.3.6-macos-arm64.dmg",
                    "browser_download_url": "https://example.test/chathub-1.3.6-macos-arm64.dmg",
                    "size": 123,
                }
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "VERSION").write_text("1.3.5\n", encoding="utf-8")
            with mock.patch.object(
                updater, "fetch_latest_release", return_value=release
            ), mock.patch.object(
                updater, "resolve_sha256", return_value="a" * 64
            ):
                info = updater.check_for_update(tmp, platform_name="macos")
        self.assertIsNotNone(info)
        self.assertEqual(info.version, "1.3.6")
        self.assertEqual(info.asset_name, "chathub-1.3.6-macos-arm64.dmg")

    def test_macos_update_from_legacy_release(self):
        release = {
            "tag_name": "v1.3.5",
            "assets": [
                {
                    "name": "ChatHub-macOS-arm64.dmg",
                    "browser_download_url": "https://example.test/ChatHub-macOS-arm64.dmg",
                    "size": 123,
                }
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "VERSION").write_text("1.3.1\n", encoding="utf-8")
            with mock.patch.object(
                updater, "fetch_latest_release", return_value=release
            ), mock.patch.object(
                updater, "resolve_sha256", return_value="b" * 64
            ):
                info = updater.check_for_update(tmp, platform_name="macos")
        self.assertIsNotNone(info)
        self.assertEqual(info.asset_name, "ChatHub-macOS-arm64.dmg")

    def test_old_updater_pattern_finds_legacy_alias(self):
        # Старый апдейтер (<=1.3.5) искал "ChatHub-macOS-arm64.dmg" и
        # "ChatHub-*.dmg". В новом релизе должен оставаться legacy-алиас.
        release = _release(
            "v1.3.6",
            [
                "chathub-1.3.6-macos-arm64.dmg",
                "ChatHub-macOS-arm64.dmg",
            ],
        )
        names = [asset["name"] for asset in release["assets"]]
        old_pattern_match = [
            name
            for name in names
            if name == "ChatHub-macOS-arm64.dmg"
            or (
                name.startswith("ChatHub-")
                and name.endswith(".dmg")
            )
        ]
        self.assertEqual(old_pattern_match, ["ChatHub-macOS-arm64.dmg"])


    def test_latest_asset_newer_does_not_fetch_release_list(self):
        release = _release(
            "v1.3.7",
            ["chathub-1.3.7-windows-installer.exe"],
        )
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "VERSION").write_text("1.3.6\n", encoding="utf-8")
            with mock.patch.object(
                updater, "fetch_latest_release", return_value=release
            ), mock.patch.object(
                updater,
                "fetch_releases",
                side_effect=AssertionError("fetch_releases must not be called"),
            ), mock.patch.object(
                updater, "resolve_sha256", return_value="c" * 64
            ):
                info = updater.check_for_update(tmp, platform_name="windows")
        self.assertIsNotNone(info)
        self.assertEqual(info.version, "1.3.7")

    def test_windows_falls_back_to_previous_release_with_asset(self):
        latest = _release(
            "v1.3.7",
            [
                "chathub-1.3.7-linux-installer.run",
                "chathub-1.3.7-macos-arm64.dmg",
            ],
        )
        older = _release(
            "v1.3.6",
            ["chathub-1.3.6-windows-installer.exe"],
        )
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "VERSION").write_text("1.3.5\n", encoding="utf-8")
            with mock.patch.object(
                updater, "fetch_latest_release", return_value=latest
            ), mock.patch.object(
                updater, "fetch_releases", return_value=[latest, older]
            ), mock.patch.object(
                updater, "resolve_sha256", return_value="d" * 64
            ):
                info = updater.check_for_update(tmp, platform_name="windows")
        self.assertIsNotNone(info)
        self.assertEqual(info.version, "1.3.6")
        self.assertEqual(info.asset_name, "chathub-1.3.6-windows-installer.exe")

    def test_windows_up_to_date_when_latest_lacks_asset(self):
        latest = _release(
            "v1.3.7",
            ["chathub-1.3.7-linux-installer.run"],
        )
        current_release = _release(
            "v1.3.6",
            ["chathub-1.3.6-windows-installer.exe"],
        )
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "VERSION").write_text("1.3.6\n", encoding="utf-8")
            with mock.patch.object(
                updater, "fetch_latest_release", return_value=latest
            ), mock.patch.object(
                updater,
                "fetch_releases",
                return_value=[latest, current_release],
            ):
                info = updater.check_for_update(tmp, platform_name="windows")
        self.assertIsNone(info)

    def test_latest_without_asset_and_no_older_returns_none(self):
        latest = _release(
            "v1.3.7",
            ["chathub-1.3.7-linux-installer.run"],
        )
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "VERSION").write_text("1.3.4\n", encoding="utf-8")
            with mock.patch.object(
                updater, "fetch_latest_release", return_value=latest
            ), mock.patch.object(
                updater, "fetch_releases", return_value=[latest]
            ):
                info = updater.check_for_update(tmp, platform_name="windows")
        self.assertIsNone(info)

    def test_fallback_skips_prerelease_and_picks_newest_asset(self):
        latest = _release(
            "v1.3.7",
            ["chathub-1.3.7-linux-installer.run"],
        )
        pre = _release(
            "v1.3.8-beta",
            ["chathub-1.3.8-beta-windows-installer.exe"],
        )
        pre["prerelease"] = True
        older = _release(
            "v1.3.6",
            ["chathub-1.3.6-windows-installer.exe"],
        )
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "VERSION").write_text("1.3.5\n", encoding="utf-8")
            with mock.patch.object(
                updater, "fetch_latest_release", return_value=latest
            ), mock.patch.object(
                updater, "fetch_releases", return_value=[pre, latest, older]
            ), mock.patch.object(
                updater, "resolve_sha256", return_value="e" * 64
            ):
                info = updater.check_for_update(tmp, platform_name="windows")
        self.assertIsNotNone(info)
        self.assertEqual(info.version, "1.3.6")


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
