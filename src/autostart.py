"""Автозагрузка Chat Hub при входе в систему (Linux, Windows, macOS).

Модуль не зависит от Qt, поэтому его можно тестировать отдельно и
использовать из приложения и установщиков.
"""

from __future__ import annotations

import os
import plistlib
import shlex
import sys
from pathlib import Path

APP_NAME = "Chat Hub"

LINUX_DESKTOP_NAME = "chathub.desktop"
WINDOWS_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
WINDOWS_VALUE_NAME = "ChatHub"
MACOS_LABEL = "ru.chathub.desktop.autostart"
MACOS_PLIST_NAME = f"{MACOS_LABEL}.plist"


class AutostartError(RuntimeError):
    """Ошибка включения/выключения автозагрузки."""


def platform_name() -> str:
    if sys.platform.startswith("linux"):
        return "linux"
    if sys.platform == "win32":
        return "windows"
    if sys.platform == "darwin":
        return "macos"
    return sys.platform


# --- Linux -----------------------------------------------------------------

def linux_autostart_path() -> Path:
    config_home = os.environ.get("XDG_CONFIG_HOME")
    base = Path(config_home) if config_home else Path.home() / ".config"
    return base / "autostart" / LINUX_DESKTOP_NAME


def _linux_command(app_dir: Path) -> list[str]:
    run_script = app_dir / "run_linux.sh"
    if run_script.exists():
        return [str(run_script)]
    app_py = app_dir / "app.py"
    if app_py.exists():
        return [sys.executable, str(app_py)]
    raise AutostartError(
        f"Не найден запускаемый файл Chat Hub в {app_dir}."
    )


def _desktop_exec_arg(value: str) -> str:
    # Правила quoting для поля Exec в .desktop: двойные кавычки,
    # экранирование \, ", $, ` и удвоение %.
    escaped = (
        value.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("`", "\\`")
        .replace("$", "\\$")
        .replace("%", "%%")
    )
    return f'"{escaped}"'


def _linux_desktop_content(app_dir: Path) -> str:
    argv = _linux_command(app_dir)
    exec_line = " ".join(_desktop_exec_arg(part) for part in argv)
    icon = "chathub"
    portable = (app_dir / ".portable").exists() or bool(
        os.environ.get("CHATHUB_PORTABLE")
    )
    if portable and (app_dir / "chathub.png").exists():
        icon = str(app_dir / "chathub.png")
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Chat Hub\n"
        "Comment=Яндекс Телемост и MAX в одном окне\n"
        f"Exec={exec_line}\n"
        f"Path={app_dir}\n"
        f"Icon={icon}\n"
        "Terminal=false\n"
        "Categories=Network;InstantMessaging;\n"
        "Hidden=false\n"
        "X-GNOME-Autostart-enabled=true\n"
        "X-KDE-autostart-after=panel\n"
        "StartupNotify=false\n"
    )


def _linux_expected_exec(app_dir: Path) -> str:
    argv = _linux_command(app_dir)
    return "Exec=" + " ".join(_desktop_exec_arg(part) for part in argv)


def _linux_is_enabled(app_dir: Path) -> bool:
    path = linux_autostart_path()
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return False
    expected = _linux_expected_exec(app_dir)
    for line in text.splitlines():
        if line.strip() == expected:
            return True
    return False


def _linux_set_enabled(enabled: bool, app_dir: Path) -> None:
    path = linux_autostart_path()
    if enabled:
        content = _linux_desktop_content(app_dir)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_name(path.name + ".tmp")
            tmp.write_text(content, encoding="utf-8")
            os.replace(tmp, path)
            try:
                os.chmod(path, 0o644)
            except OSError:
                pass
        except OSError as exc:
            raise AutostartError(
                f"Не удалось записать файл автозагрузки {path}: {exc}"
            ) from exc
    else:
        try:
            path.unlink()
        except FileNotFoundError:
            pass
        except OSError as exc:
            raise AutostartError(
                f"Не удалось удалить файл автозагрузки {path}: {exc}"
            ) from exc


# --- Windows ---------------------------------------------------------------

def _windows_command(app_dir: Path) -> str:
    exe = app_dir / "ChatHub.exe"
    if exe.exists():
        return f'"{exe}"'
    pythonw = app_dir / "runtime" / "pythonw.exe"
    app_py = app_dir / "app.py"
    if pythonw.exists() and app_py.exists():
        return f'"{pythonw}" "{app_py}"'
    bat = app_dir / "start_windows.bat"
    if bat.exists():
        return f'cmd /c "{bat}"'
    raise AutostartError(
        f"Не найден запускаемый файл Chat Hub в {app_dir}."
    )


def _windows_is_enabled(app_dir: Path) -> bool:
    try:
        import winreg
    except ImportError:
        return False
    try:
        expected = _windows_command(app_dir).strip().strip('"').lower()
    except AutostartError:
        expected = str(app_dir).lower()
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            WINDOWS_RUN_KEY,
            0,
            winreg.KEY_READ,
        ) as key:
            value, _kind = winreg.QueryValueEx(key, WINDOWS_VALUE_NAME)
    except OSError:
        return False
    if not isinstance(value, str):
        return False
    return expected in value.lower()


def _windows_set_enabled(enabled: bool, app_dir: Path) -> None:
    try:
        import winreg
    except ImportError as exc:
        raise AutostartError(
            "Автозагрузка Windows недоступна в этой среде."
        ) from exc
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            WINDOWS_RUN_KEY,
            0,
            winreg.KEY_SET_VALUE,
        ) as key:
            if enabled:
                command = _windows_command(app_dir)
                winreg.SetValueEx(
                    key, WINDOWS_VALUE_NAME, 0, winreg.REG_SZ, command
                )
            else:
                try:
                    winreg.DeleteValue(key, WINDOWS_VALUE_NAME)
                except FileNotFoundError:
                    pass
    except AutostartError:
        raise
    except OSError as exc:
        raise AutostartError(
            f"Не удалось изменить автозагрузку Windows: {exc}"
        ) from exc


# --- macOS -----------------------------------------------------------------

def macos_plist_path() -> Path:
    return Path.home() / "Library" / "LaunchAgents" / MACOS_PLIST_NAME


def _macos_bundle_path(app_dir: Path) -> Path | None:
    if getattr(sys, "frozen", False):
        exe = Path(sys.executable).resolve()
        for candidate in (exe, *exe.parents):
            if candidate.suffix == ".app":
                return candidate
    for candidate in (
        app_dir / "Chat Hub.app",
        app_dir.parent / "Chat Hub.app",
        Path("/Applications/Chat Hub.app"),
        Path.home() / "Applications" / "Chat Hub.app",
    ):
        if candidate.exists():
            return candidate
    return None


def _macos_is_enabled(app_dir: Path) -> bool:
    path = macos_plist_path()
    try:
        with open(path, "rb") as handle:
            data = plistlib.load(handle)
    except (OSError, ValueError, plistlib.InvalidFileException):
        return False
    if not isinstance(data, dict) or data.get("Label") != MACOS_LABEL:
        return False
    bundle = _macos_bundle_path(app_dir)
    args = data.get("ProgramArguments") or []
    if bundle is not None:
        target = str(bundle)
        return any(isinstance(arg, str) and arg == target for arg in args)
    return bool(args)


def _macos_set_enabled(enabled: bool, app_dir: Path) -> None:
    path = macos_plist_path()
    if enabled:
        bundle = _macos_bundle_path(app_dir)
        if bundle is None:
            raise AutostartError(
                "Не найден Chat Hub.app — автозагрузка доступна только "
                "для установленного приложения."
            )
        data = {
            "Label": MACOS_LABEL,
            "ProgramArguments": ["/usr/bin/open", str(bundle)],
            "RunAtLoad": True,
            "KeepAlive": False,
            "LimitLoadToSessionType": "Aqua",
        }
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with open(path, "wb") as handle:
                plistlib.dump(data, handle, sort_keys=False)
            try:
                os.chmod(path, 0o644)
            except OSError:
                pass
        except OSError as exc:
            raise AutostartError(
                f"Не удалось записать LaunchAgent {path}: {exc}"
            ) from exc
    else:
        try:
            path.unlink()
        except FileNotFoundError:
            pass
        except OSError as exc:
            raise AutostartError(
                f"Не удалось удалить LaunchAgent {path}: {exc}"
            ) from exc


# --- Общий API -------------------------------------------------------------

def is_enabled(app_dir, platform: str | None = None) -> bool:
    """Проверяет фактическое наличие автозагрузки для данной папки."""
    app_path = Path(app_dir).resolve()
    name = platform or platform_name()
    try:
        if name == "linux":
            return _linux_is_enabled(app_path)
        if name == "windows":
            return _windows_is_enabled(app_path)
        if name == "macos":
            return _macos_is_enabled(app_path)
    except Exception:  # noqa: BLE001
        return False
    return False


def set_enabled(
    enabled: bool, app_dir, platform: str | None = None
) -> None:
    """Включает или выключает автозагрузку. Бросает AutostartError."""
    app_path = Path(app_dir).resolve()
    name = platform or platform_name()
    if name == "linux":
        _linux_set_enabled(bool(enabled), app_path)
        return
    if name == "windows":
        _windows_set_enabled(bool(enabled), app_path)
        return
    if name == "macos":
        _macos_set_enabled(bool(enabled), app_path)
        return
    raise AutostartError(
        f"Автозагрузка не поддерживается на платформе {name}."
    )


def autostart_command(app_dir, platform: str | None = None) -> str:
    """Команда запуска, прописываемая в автозагрузку (для диагностики)."""
    app_path = Path(app_dir).resolve()
    name = platform or platform_name()
    if name == "linux":
        return " ".join(shlex.quote(part) for part in _linux_command(app_path))
    if name == "windows":
        return _windows_command(app_path)
    if name == "macos":
        bundle = _macos_bundle_path(app_path)
        return f"/usr/bin/open {shlex.quote(str(bundle))}" if bundle else ""
    return ""


if __name__ == "__main__":
    import argparse
    import sys

    parser = argparse.ArgumentParser()
    parser.add_argument("--enable", action="store_true")
    parser.add_argument("--disable", action="store_true")
    parser.add_argument("--status", action="store_true")
    parser.add_argument(
        "--app-dir", default=str(Path(__file__).resolve().parent)
    )
    args = parser.parse_args()
    try:
        if args.enable:
            set_enabled(True, args.app_dir)
        elif args.disable:
            set_enabled(False, args.app_dir)
    except AutostartError as exc:
        print(f"ОШИБКА: {exc}")
        sys.exit(1)
    print("Включено" if is_enabled(args.app_dir) else "Выключено")
