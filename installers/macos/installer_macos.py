#!/usr/bin/env python3
"""Ядро и CLI установщика Chat Hub для macOS.

Графический интерфейс находится в installer_gui.py и использует функции
этого модуля. CLI-режимы (--check, --auto) работают без PyQt6, поэтому
установщик можно запустить и на машине без графической сессии.

Установщик не требует Python, Homebrew или Xcode: всё необходимое уже
внутри `Chat Hub.app` (payload).
"""

from __future__ import annotations

import argparse
import atexit
import json
import os
import platform
import plistlib
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

APP_NAME = "Chat Hub"
APP_BUNDLE = "Chat Hub.app"
DEFAULT_PORTABLE_DIR = Path.home() / "ChatHub"
REQUIRED_MACOS_MAJOR = 12
MIN_FREE_BYTES = int(1.5 * 1024 ** 3)
DATA_DIR_NAME = "ChatHub"


class InstallError(RuntimeError):
    """Ошибка установки, пригодная для показа пользователю."""


@dataclass
class Dependency:
    key: str
    title: str
    required: bool
    status: str = "unknown"  # ok | missing | warn | info
    details: str = ""
    hint: str = ""


@dataclass
class InstallOptions:
    target: Path
    portable: bool = False
    create_profile: bool = False
    profile_name: str = "Main"
    profile_services: str = "both"
    launch: bool = False


@dataclass
class CodecCheckResult:
    """Результат запуска `Chat Hub --codec-check`."""

    supported: bool
    status: str  # ok | unsupported | error
    codecs: dict = field(default_factory=dict)
    details: str = ""


# ---------------------------------------------------------------------------
# Пути и сведения о программе
# ---------------------------------------------------------------------------

def payload_dir() -> Path:
    """Каталог с самим установщиком (installers/macos)."""
    return Path(__file__).resolve().parent


def frozen_bundle() -> Path | None:
    """Путь к Chat Hub Setup.app, если установщик собрана PyInstaller."""
    if not getattr(sys, "frozen", False):
        return None
    executable = Path(sys.executable).resolve()
    for parent in executable.parents:
        if parent.suffix == ".app":
            return parent
    return None


def project_root() -> Path:
    """Корень исходников (при запуске из проекта)."""
    here = payload_dir()
    for parent in (here, *here.parents):
        if (parent / "src" / "app.py").exists():
            return parent
    return here


def _resource_dirs() -> list[Path]:
    dirs: list[Path] = []
    bundle = frozen_bundle()
    if bundle is not None:
        dirs.append(bundle / "Contents" / "Resources")
        dirs.append(bundle / "Contents" / "Frameworks")
        dirs.append(bundle / "Contents" / "MacOS")
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        dirs.append(Path(meipass))
    dirs.append(payload_dir())
    return dirs


_PAYLOAD_APP_CACHE: Path | None = None
_PAYLOAD_TMP: Path | None = None


def _cleanup_payload_tmp() -> None:
    global _PAYLOAD_TMP
    if _PAYLOAD_TMP is not None:
        shutil.rmtree(_PAYLOAD_TMP, ignore_errors=True)
        _PAYLOAD_TMP = None


def payload_archive_candidates() -> list[Path]:
    return [directory / "payload.zip" for directory in _resource_dirs()]


def extract_payload_archive(archive: Path) -> Path | None:
    """Распаковывает payload.zip во временный каталог."""
    global _PAYLOAD_APP_CACHE, _PAYLOAD_TMP
    try:
        temp_dir = Path(tempfile.mkdtemp(prefix="chathub-payload-"))
    except OSError:
        return None
    rc, out = _run(["ditto", "-x", "-k", str(archive), str(temp_dir)], timeout=1800.0)
    app = temp_dir / APP_BUNDLE
    if rc != 0 or not (app / "Contents" / "MacOS" / APP_NAME).exists():
        shutil.rmtree(temp_dir, ignore_errors=True)
        return None
    _PAYLOAD_TMP = temp_dir
    _PAYLOAD_APP_CACHE = app
    atexit.register(_cleanup_payload_tmp)
    return app


def find_payload_app() -> Path | None:
    """Ищет `Chat Hub.app`, который нужно установить."""
    if _PAYLOAD_APP_CACHE is not None and _PAYLOAD_APP_CACHE.exists():
        return _PAYLOAD_APP_CACHE

    candidates: list[Path] = []
    bundle = frozen_bundle()
    if bundle is not None:
        # Запущенный Chat Hub Setup.app всегда использует собственный payload,
        # даже если лежит в dist/ проекта рядом с распакованным Chat Hub.app.
        candidates.extend(
            [
                bundle / "Contents" / "Resources" / "payload" / APP_BUNDLE,
                bundle / "Contents" / "Resources" / APP_BUNDLE,
                bundle / "Contents" / "Frameworks" / "payload" / APP_BUNDLE,
            ]
        )
    else:
        # Запуск из исходников: можно взять приложение из dist/ проекта.
        root = project_root()
        candidates.extend(
            [
                root / "dist" / APP_BUNDLE,
                payload_dir() / APP_BUNDLE,
                payload_dir() / "payload" / APP_BUNDLE,
            ]
        )
    for candidate in candidates:
        if candidate.is_dir() and (candidate / "Contents" / "MacOS" / APP_NAME).exists():
            return candidate

    for archive in payload_archive_candidates():
        if archive.is_file():
            app = extract_payload_archive(archive)
            if app is not None:
                return app
    return None


def app_executable(app: Path) -> Path:
    return Path(app) / "Contents" / "MacOS" / APP_NAME


def read_app_version(app: Path | None) -> str:
    """Версия из Info.plist указанного .app."""
    if app is None:
        return "unknown"
    info = Path(app) / "Contents" / "Info.plist"
    try:
        with info.open("rb") as handle:
            data = plistlib.load(handle)
        value = str(data.get("CFBundleShortVersionString") or "").strip()
        if value:
            return value
    except (OSError, plistlib.InvalidFileException, ValueError):
        pass
    return "unknown"


def guides_dir() -> Path:
    candidates = [project_root() / "docs" / "guides", *(_resource_dirs())]
    for directory in candidates:
        if (directory / "MACOS.md").exists() or (directory / "GUIDE.md").exists():
            return directory
    return payload_dir()


def asset_path(name: str) -> Path:
    """Иконка установщика: из ресурсов Setup.app или из assets/."""
    candidates = [project_root() / "assets" / name]
    candidates.extend(directory / name for directory in _resource_dirs())
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return payload_dir() / name


def guide_source_path() -> Path:
    directory = guides_dir()
    for name in ("GUIDE.md", "MACOS.md"):
        path = directory / name
        if path.exists():
            return path
    return payload_dir() / "GUIDE.md"


def guide_text() -> str:
    candidates = [guide_source_path()]
    for directory in _resource_dirs():
        candidates.append(directory / "GUIDE.md")
        candidates.append(directory / "MACOS.md")
    for path in candidates:
        try:
            text = path.read_text(encoding="utf-8", errors="replace").strip()
        except OSError:
            continue
        if text:
            return text
    return ""


def macos_version() -> str:
    return platform.mac_ver()[0] or "unknown"


def macos_major() -> int:
    try:
        return int(macos_version().split(".")[0])
    except (ValueError, IndexError):
        return 0


def is_apple_silicon() -> bool:
    return platform.machine() == "arm64"


def sys_platform_machine() -> str:
    return platform.machine() or "unknown"


def default_integration_dir() -> Path:
    return Path("/Applications")


def integration_fallback_dir() -> Path:
    return Path.home() / "Applications"


# ---------------------------------------------------------------------------
# Вспомогательные команды
# ---------------------------------------------------------------------------

def _run(args: list[str], timeout: float = 20.0) -> tuple[int, str]:
    try:
        result = subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=timeout,
            errors="replace",
        )
        return result.returncode, (result.stdout or "") + (result.stderr or "")
    except FileNotFoundError:
        return 127, ""
    except subprocess.TimeoutExpired:
        return 124, "превышено время ожидания"
    except OSError as exc:
        return 1, str(exc)


def disk_free_bytes(path: Path) -> int | None:
    probe = Path(path).expanduser()
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    try:
        return shutil.disk_usage(probe).free
    except OSError:
        return None


def disk_free_text(path: Path) -> str:
    free = disk_free_bytes(path)
    if free is None:
        return "не удалось определить"
    return f"свободно {free / (1024 ** 3):.1f} ГБ"


def _chathub_process_lines() -> list[str]:
    """Находит реально запущенные GUI-процессы Chat Hub.

    `pgrep -f` по подстроке пути даёт ложные срабатывания на shell-команды
    и на служебный запуск `--codec-check`, поэтому ищем по точному имени
    процесса и проверяем командную строку.
    """
    rc, out = _run(["pgrep", "-x", APP_NAME])
    if rc != 0 or not out.strip():
        return []
    marker = f"{APP_BUNDLE}/Contents/MacOS/{APP_NAME}"
    lines: list[str] = []
    for raw_pid in out.split():
        pid = raw_pid.strip()
        if not pid.isdigit():
            continue
        rc_args, args = _run(["ps", "-p", pid, "-o", "args="])
        args = args.strip()
        if rc_args != 0 or not args:
            continue
        if marker not in args or "--codec-check" in args:
            continue
        lines.append(f"{pid} {args}")
    return lines


def chathub_running() -> bool:
    """Запущен ли Chat Hub (любая копия)."""
    return bool(_chathub_process_lines())


def running_details() -> str:
    return "; ".join(_chathub_process_lines()[:4])


def _chathub_pids() -> list[int]:
    pids: list[int] = []
    for line in _chathub_process_lines():
        first = line.split(" ", 1)[0].strip()
        if first.isdigit():
            pids.append(int(first))
    return pids


def quit_chathub(timeout: float = 10.0) -> tuple[bool, str]:
    """Завершает запущенный Chat Hub перед обновлением.

    Закрытие окна на macOS лишь скрывает приложение в трее/строке меню,
    поэтому процесс может оставаться запущенным. Сначала посылаем SIGTERM
    и ждём завершения, затем (если процесс завис) — SIGKILL.
    """
    pids = _chathub_pids()
    if not pids:
        return True, "не запущен"
    for pid in pids:
        try:
            os.kill(pid, signal.SIGTERM)
        except (ProcessLookupError, PermissionError, OSError):
            pass
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not chathub_running():
            return True, "закрыт"
        time.sleep(0.2)
    for pid in _chathub_pids():
        try:
            os.kill(pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError, OSError):
            pass
    deadline = time.monotonic() + 3.0
    while time.monotonic() < deadline:
        if not chathub_running():
            return True, "закрыт принудительно"
        time.sleep(0.2)
    return False, running_details() or "процесс не завершился"


def binary_architectures(app: Path) -> str:
    rc, out = _run(["lipo", "-archs", str(app_executable(app))])
    if rc != 0:
        return ""
    return out.strip()


def verify_signature(app: Path) -> tuple[bool, str]:
    rc, out = _run(
        ["codesign", "--verify", "--deep", "--strict", str(app)], timeout=120.0
    )
    return rc == 0, out.strip()


def quarantine_info(app: Path) -> str:
    rc, out = _run(["xattr", "-p", "com.apple.quarantine", str(app)])
    if rc != 0:
        return ""
    return out.strip()


# ---------------------------------------------------------------------------
# Проверка кодеков H.264/AAC
# ---------------------------------------------------------------------------

_CODEC_CHECK_CACHE: dict[tuple[str, int, int], CodecCheckResult] = {}


def parse_codec_output(output: str) -> dict:
    """Извлекает JSON из последней строки `CODECS {...}`."""
    for line in reversed((output or "").splitlines()):
        stripped = line.strip()
        if not stripped.startswith("CODECS "):
            continue
        payload = stripped[len("CODECS "):].strip()
        try:
            data = json.loads(payload)
        except (TypeError, ValueError):
            continue
        if isinstance(data, dict):
            return data
    return {}


def run_app_codec_check(app: Path, timeout: float = 60.0) -> CodecCheckResult:
    """Запускает `Chat Hub --codec-check` у указанного .app и разбирает ответ.

    Данные/журнал проверки уводятся во временный каталог через
    CHATHUB_DATA_DIR, чтобы не трогать профили и журнал пользователя.
    """
    exe = app_executable(app)
    try:
        stat = exe.stat()
    except OSError:
        return CodecCheckResult(
            False, "error", details="нет исполняемого файла приложения"
        )
    key = (str(exe), stat.st_mtime_ns, stat.st_size)
    cached = _CODEC_CHECK_CACHE.get(key)
    if cached is not None:
        return cached

    # Payload, распакованный из payload.zip во временный каталог, может
    # унаследовать quarantine от установщика — снимаем его только у этой
    # временной копии, чтобы Gatekeeper не блокировал проверку.
    if _PAYLOAD_TMP is not None:
        try:
            if Path(app).resolve().is_relative_to(Path(_PAYLOAD_TMP).resolve()):
                _run(
                    ["xattr", "-dr", "com.apple.quarantine", str(app)],
                    timeout=120.0,
                )
        except (OSError, ValueError):
            pass

    tmp_dir = tempfile.mkdtemp(prefix="chathub-codec-check-")
    env = os.environ.copy()
    env["CHATHUB_DATA_DIR"] = tmp_dir
    try:
        proc = subprocess.run(
            [str(exe), "--codec-check"],
            capture_output=True,
            text=True,
            timeout=timeout,
            errors="replace",
            env=env,
        )
    except subprocess.TimeoutExpired:
        result = CodecCheckResult(
            False, "error", details="проверка кодеков не уложилась в таймаут"
        )
    except OSError as exc:
        result = CodecCheckResult(
            False, "error", details=f"не удалось запустить приложение: {exc}"
        )
    else:
        output = (proc.stdout or "") + "\n" + (proc.stderr or "")
        codecs = parse_codec_output(output)
        if codecs:
            supported = (
                proc.returncode == 0
                and codecs.get("h264_aac") == "probably"
            )
            if supported:
                result = CodecCheckResult(
                    True, "ok", codecs, "H.264/AAC: probably"
                )
            else:
                value = codecs.get("h264_aac") or "пусто"
                result = CodecCheckResult(
                    False,
                    "unsupported",
                    codecs,
                    f"H.264/AAC: {value} (код {proc.returncode})",
                )
        else:
            result = CodecCheckResult(
                False,
                "error",
                details=f"приложение не вернуло результат (код {proc.returncode})",
            )
    shutil.rmtree(tmp_dir, ignore_errors=True)
    _CODEC_CHECK_CACHE[key] = result
    return result


# ---------------------------------------------------------------------------
# Проверки системы
# ---------------------------------------------------------------------------

def check_macos() -> Dependency:
    version = macos_version()
    if macos_major() >= REQUIRED_MACOS_MAJOR:
        return Dependency("macos", "macOS", True, "ok", version)
    return Dependency(
        "macos",
        "macOS",
        True,
        "missing",
        f"{version} (нужен macOS {REQUIRED_MACOS_MAJOR}+)",
        f"Обновите macOS до {REQUIRED_MACOS_MAJOR} или новее.",
    )


def check_arch() -> Dependency:
    machine = platform.machine()
    if machine == "arm64":
        return Dependency("arch", "Apple Silicon", True, "ok", machine)
    return Dependency(
        "arch",
        "Apple Silicon",
        True,
        "missing",
        machine,
        "Нужен Mac на Apple Silicon (M1 и новее).",
    )


def check_payload() -> Dependency:
    app = find_payload_app()
    if app is None:
        return Dependency(
            "payload",
            f"Файлы {APP_BUNDLE}",
            True,
            "missing",
            "не найдены",
            "Установщик повреждён: пересоберите Chat Hub Setup.app.",
        )
    return Dependency(
        "payload",
        f"Файлы {APP_BUNDLE}",
        True,
        "ok",
        f"версия {read_app_version(app)}",
    )


def check_payload_arch() -> Dependency:
    app = find_payload_app()
    if app is None:
        return Dependency("payload_arch", "Архитектура приложения", True, "missing", "нет файлов")
    archs = binary_architectures(app)
    if "arm64" in archs:
        return Dependency("payload_arch", "Архитектура приложения", True, "ok", archs)
    return Dependency(
        "payload_arch",
        "Архитектура приложения",
        True,
        "missing",
        archs or "неизвестно",
        "Соберите приложение на Apple Silicon.",
    )


def check_signature() -> Dependency:
    app = find_payload_app()
    if app is None:
        return Dependency("signature", "Подпись приложения", False, "missing", "нет файлов")
    ok, output = verify_signature(app)
    if ok:
        return Dependency("signature", "Подпись приложения", False, "ok", "проверена")
    return Dependency(
        "signature",
        "Подпись приложения",
        False,
        "warn",
        "ad-hoc без Developer ID",
        "При первом запуске macOS может попросить «Открыть» вручную.",
    )


def check_quarantine() -> Dependency:
    app = find_payload_app()
    if app is None:
        return Dependency("quarantine", "Карантин Gatekeeper", False, "missing", "нет файлов")
    value = quarantine_info(app)
    if value:
        return Dependency(
            "quarantine",
            "Карантин Gatekeeper",
            False,
            "warn",
            "будет снят при установке",
        )
    return Dependency("quarantine", "Карантин Gatekeeper", False, "ok", "не требуется")


def check_running() -> Dependency:
    if chathub_running():
        return Dependency(
            "running",
            "Запущенный Chat Hub",
            False,
            "warn",
            "запущен — будет закрыт автоматически",
            "Закрытие окна на macOS скрывает Chat Hub в трее/строке меню, "
            "поэтому процесс остаётся. Установщик сам закроет его перед "
            "копированием новой версии.",
        )
    return Dependency("running", "Запущенный Chat Hub", False, "ok", "не запущен")


def check_disk(target: Path | None = None) -> Dependency:
    probe = Path(target).expanduser() if target else Path.home()
    free = disk_free_bytes(probe)
    if free is None:
        return Dependency("disk", "Свободное место", True, "warn", "не удалось определить")
    text = f"{free / (1024 ** 3):.1f} ГБ"
    if free >= MIN_FREE_BYTES:
        return Dependency("disk", "Свободное место", True, "ok", text)
    return Dependency(
        "disk",
        "Свободное место",
        True,
        "missing",
        text,
        "Нужно не меньше 1,5 ГБ.",
    )


def check_display() -> Dependency:
    if sys.platform == "darwin":
        return Dependency("display", "Графическая сессия", False, "ok", "Aqua")
    return Dependency("display", "Графическая сессия", False, "warn", "не macOS")


def check_codecs() -> Dependency:
    """Проверка H.264/AAC в payload. Не блокирует установку — только предупреждает."""
    app = find_payload_app()
    if app is None:
        return Dependency(
            "codecs",
            "Кодеки видео H.264/AAC",
            False,
            "missing",
            "нет файлов приложения",
        )
    result = run_app_codec_check(app)
    if result.status == "ok":
        return Dependency(
            "codecs",
            "Кодеки видео H.264/AAC",
            False,
            "ok",
            "H.264/AAC поддерживаются",
        )
    if result.status == "unsupported":
        return Dependency(
            "codecs",
            "Кодеки видео H.264/AAC",
            False,
            "warn",
            "H.264/AAC не поддерживаются",
            "Видео MP4 в MAX/Телемосте может не воспроизводиться. "
            "Используйте сборку Chat Hub с патчем кодеков Qt 6.7.2 (1.3.1+).",
        )
    return Dependency(
        "codecs",
        "Кодеки видео H.264/AAC",
        False,
        "warn",
        result.details or "не удалось проверить",
        "Проверьте вручную: «Chat Hub.app/Contents/MacOS/Chat Hub» --codec-check",
    )


def run_checks(
    target: Path | None = None, include_codecs: bool = True
) -> list[Dependency]:
    deps = [
        check_macos(),
        check_arch(),
        check_payload(),
        check_payload_arch(),
        check_signature(),
        check_quarantine(),
        check_running(),
        check_disk(target),
        check_display(),
    ]
    if include_codecs:
        deps.append(check_codecs())
    return deps


def missing_required(deps: list[Dependency]) -> list[Dependency]:
    return [dep for dep in deps if dep.required and dep.status != "ok"]


def summary_lines(deps: list[Dependency]) -> list[str]:
    marks = {"ok": "[+]", "missing": "[!]", "warn": "[~]", "info": "[i]", "unknown": "[ ]"}
    lines = []
    for dep in deps:
        mark = marks.get(dep.status, "[ ]")
        details = f" — {dep.details}" if dep.details else ""
        lines.append(f"{mark} {dep.title}{details}")
    return lines


# ---------------------------------------------------------------------------
# Каталоги и профили
# ---------------------------------------------------------------------------

def _sanitize_profile_name(name: str) -> str:
    cleaned = "".join(c for c in name if c.isalnum() or c in (" ", "-", "_")).strip()
    return cleaned or "Main"


def default_data_root(portable: bool, target: Path) -> Path:
    if portable:
        return Path(target).expanduser() / "data"
    return Path.home() / "Library" / "Application Support" / DATA_DIR_NAME


def user_data_root(portable: bool, target: Path) -> Path:
    return default_data_root(portable, target) / "UserData"


def existing_profiles(portable: bool, target: Path) -> list[str]:
    data_dir = user_data_root(portable, target)
    try:
        return sorted(
            entry.name
            for entry in data_dir.iterdir()
            if entry.is_dir() and not entry.name.startswith(".")
        )
    except OSError:
        return []


def create_profile(portable: bool, target: Path, name: str, services: str) -> Path:
    profile_dir = user_data_root(portable, target) / _sanitize_profile_name(name)
    profile_dir.mkdir(parents=True, exist_ok=True)
    mapping = {
        "yandex": "yandex",
        "max": "max",
        "both": "yandex,max",
        "yandex,max": "yandex,max",
    }
    value = mapping.get(services, "yandex,max")
    try:
        (profile_dir / "services.txt").write_text(value, encoding="utf-8")
    except OSError as exc:
        raise InstallError(f"Не удалось создать профиль: {exc}") from exc
    return profile_dir


def installed_app_path(target: Path) -> Path:
    return Path(target).expanduser() / APP_BUNDLE


def validate_target(target: Path, portable: bool) -> tuple[bool, str]:
    target = Path(target).expanduser()
    if not target.is_absolute():
        return False, "Укажите абсолютный путь."
    if target == Path("/"):
        return False, "Нельзя устанавливать приложение в корень файловой системы."
    if "\n" in str(target) or "\x00" in str(target):
        return False, "Недопустимые символы в пути."
    if target == Path.home():
        return False, "Выберите отдельную папку, а не домашний каталог целиком."
    try:
        if target.exists():
            if not target.is_dir():
                return False, "Этот путь занят файлом."
            probe = target / ".chathub_write_test"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink()
        else:
            parent = target.parent
            while not parent.exists() and parent != parent.parent:
                parent = parent.parent
            if not os.access(parent, os.W_OK):
                return False, f"Нет прав на запись в {parent}."
    except OSError as exc:
        return False, f"Нет прав на запись: {exc}"

    if target.exists() and portable:
        try:
            entries = [entry for entry in target.iterdir() if not entry.name.startswith(".")]
        except OSError:
            entries = []
        known = {APP_BUNDLE, "Portable.command", "data", "README.txt"}
        if entries and not any(entry.name in known for entry in entries):
            return False, (
                "Папка не пуста и не похожа на портативный Chat Hub. "
                "Выберите другую папку."
            )
    return True, ""


# ---------------------------------------------------------------------------
# Установка
# ---------------------------------------------------------------------------

def _write_portable_launcher(target: Path, log) -> Path:
    launcher = target / "Portable.command"
    launcher.write_text(
        "#!/bin/bash\n"
        "# Chat Hub — портативный запуск. Данные хранятся в data/.\n"
        'DIR="$(cd "$(dirname "$0")" && pwd)"\n'
        'export CHATHUB_DATA_DIR="$DIR/data"\n'
        'mkdir -p "$CHATHUB_DATA_DIR"\n'
        'exec "$DIR/Chat Hub.app/Contents/MacOS/Chat Hub" "$@"\n',
        encoding="utf-8",
    )
    launcher.chmod(0o755)
    log(f"Создан запуск: {launcher}")
    return launcher


def _write_portable_readme(target: Path, version: str, log) -> None:
    readme = target / "README.txt"
    readme.write_text(
        f"Chat Hub {version} — портативная версия\n"
        "\n"
        "Запуск: двойной щелчок по Portable.command.\n"
        "Данные профилей: data/UserData\n"
        "Журнал: data/chathub.log\n"
        "\n"
        "Папку можно перенести целиком на другой Mac (Apple Silicon).\n",
        encoding="utf-8",
    )
    log(f"Создан файл: {readme}")


def _remove_tree(path: Path, log=None) -> bool:
    """Удаляет дерево, даже если внутри есть read-only каталоги.

    QtWebEngineCore.framework/Versions после сборки намеренно становится
    read-only (chmod 555), чтобы Qt не ломал подпись. Обычные rmtree/rm -rf
    не могут удалить файлы внутри такого каталога, поэтому сначала снимаем
    запрет на запись у всех каталогов и файлов.
    """
    path = Path(path)
    if path.is_symlink() or path.is_file():
        try:
            path.unlink()
            return True
        except OSError as exc:
            if log:
                log(f"Не удалось удалить {path}: {exc}")
            return False
    if not path.exists():
        return True

    for root, dirs, files in os.walk(path, topdown=True, followlinks=False):
        try:
            os.chmod(root, 0o700)
        except OSError:
            pass
        for name in dirs:
            child = os.path.join(root, name)
            if os.path.islink(child):
                continue
            try:
                os.chmod(child, 0o700)
            except OSError:
                pass
        for name in files:
            child = os.path.join(root, name)
            if os.path.islink(child):
                continue
            try:
                os.chmod(child, 0o600)
            except OSError:
                pass

    try:
        shutil.rmtree(path)
    except OSError as exc:
        shutil.rmtree(path, ignore_errors=True)
        if path.exists():
            if log:
                log(f"Не удалось удалить {path}: {exc}")
            return False
    return not path.exists()


def _replace_app(payload: Path, destination: Path, log) -> None:
    backup = destination.with_name(destination.name + ".old")
    if backup.exists() and not _remove_tree(backup, log):
        raise InstallError(
            f"Не удалось удалить старую резервную копию {backup}. "
            "Удалите её вручную и повторите установку."
        )
    if destination.exists():
        log(f"Замена существующего приложения: {destination}")
        try:
            destination.rename(backup)
        except OSError as exc:
            raise InstallError(
                f"Не удалось заменить {destination}: {exc}. "
                "Закройте Chat Hub и проверьте права."
            ) from exc
    rc, out = _run(
        ["ditto", str(payload), str(destination)],
        timeout=1800.0,
    )
    if rc != 0:
        # Убираем частично скопированный бандл и возвращаем старую версию.
        if destination.exists() and not _remove_tree(destination, log):
            log(
                f"Внимание: не удалось удалить частичную копию {destination}; "
                f"старая версия сохранена в {backup}."
            )
            raise InstallError(f"ditto не смог скопировать приложение: {out.strip()}")
        if backup.exists():
            try:
                backup.rename(destination)
            except OSError as exc:
                raise InstallError(
                    f"ditto не смог скопировать приложение: {out.strip()}. "
                    f"Старая версия сохранена в {backup}: {exc}"
                ) from exc
        raise InstallError(f"ditto не смог скопировать приложение: {out.strip()}")
    if backup.exists() and not _remove_tree(backup, log):
        log(f"Предупреждение: не удалось удалить резервную копию {backup}.")


def perform_install(
    options: InstallOptions,
    log,
    progress=None,
) -> str:
    target = Path(options.target).expanduser()
    payload = find_payload_app()
    if payload is None:
        raise InstallError(
            "Не найдены файлы Chat Hub.app. Пересоберите установщик "
            "(installers/macos/build_macos.command)."
        )
    ok, message = validate_target(target, options.portable)
    if not ok:
        raise InstallError(message)
    if chathub_running():
        log("Chat Hub запущен — закрываю его перед установкой…")
        closed, quit_detail = quit_chathub()
        if not closed:
            raise InstallError(
                "Не удалось закрыть Chat Hub. Выйдите через меню "
                "Chat Hub → Выход и повторите установку."
            )
        log(f"Chat Hub закрыт ({quit_detail}).")

    new_version = read_app_version(payload)

    def report(value: int, text: str) -> None:
        if progress:
            progress(value, text)

    destination = installed_app_path(target)
    old_version = read_app_version(destination) if destination.exists() else ""

    report(5, "Проверка каталога")
    target.mkdir(parents=True, exist_ok=True)
    log(f"Режим: {'портативный' if options.portable else 'интеграция в систему'}")
    log(f"Каталог: {target}")
    if old_version and old_version != new_version:
        log(f"Обновление: {old_version} → {new_version}")
    elif old_version:
        log(f"Переустановка версии {new_version}")
    else:
        log(f"Новая установка: {new_version}")

    report(20, "Копирование приложения")
    _replace_app(payload, destination, log)
    log(f"Скопировано: {destination}")

    report(55, "Снятие карантина и проверка подписи")
    _run(["xattr", "-dr", "com.apple.quarantine", str(destination)], timeout=120.0)
    signed, sign_output = verify_signature(destination)
    if signed:
        log("Подпись приложения проверена.")
    else:
        log(
            "Предупреждение: подпись не проверена (ad-hoc). "
            "При первом запуске macOS может попросить «Открыть»."
        )
        if sign_output:
            log(sign_output)

    if options.portable:
        report(70, "Портативный режим")
        data_root = default_data_root(True, target)
        (data_root / "UserData").mkdir(parents=True, exist_ok=True)
        (data_root / "config").mkdir(parents=True, exist_ok=True)
        _write_portable_launcher(target, log)
        _write_portable_readme(target, new_version, log)
        log("Портативный режим: данные, журнал и настройки — внутри папки.")
    else:
        report(70, "Интеграция в систему")
        data_root = default_data_root(False, target)
        (data_root / "UserData").mkdir(parents=True, exist_ok=True)
        log(f"Данные профилей: {data_root / 'UserData'}")
        log("Приложение появится в Launchpad/Spotlight автоматически.")

    if options.create_profile:
        report(85, "Первый профиль")
        profile = create_profile(
            options.portable, target, options.profile_name, options.profile_services
        )
        log(f"Создан профиль: {profile.name}")

    report(92, "Проверка кодеков видео")
    codec_result = run_app_codec_check(destination)
    if codec_result.supported:
        log("Кодеки видео H.264/AAC: поддерживаются.")
    else:
        log(
            "Предупреждение: кодеки H.264/AAC не поддерживаются "
            f"({codec_result.details}). Видео MP4 в MAX/Телемосте "
            "может не воспроизводиться."
        )

    report(95, "Проверка установки")
    installed_version = read_app_version(destination)
    if installed_version != new_version:
        raise InstallError(
            f"После установки версия {installed_version}, ожидалась {new_version}."
        )
    if not os.access(app_executable(destination), os.X_OK):
        raise InstallError("В установленном .app нет исполняемого файла.")

    report(100, "Готово")
    log(f"Установлен Chat Hub {installed_version}.")
    return installed_version


def launch_app(target: Path, portable: bool) -> bool:
    target = Path(target).expanduser()
    if portable:
        launcher = target / "Portable.command"
        if not launcher.exists():
            return False
        try:
            subprocess.Popen(
                ["/bin/bash", str(launcher)],
                cwd=str(target),
                start_new_session=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return True
        except OSError:
            return False
    app = installed_app_path(target)
    if not app.exists():
        return False
    rc, _out = _run(["open", str(app)])
    return rc == 0


def open_folder(target: Path, portable: bool) -> None:
    path = Path(target).expanduser()
    if not portable:
        path = installed_app_path(target).parent
    if path.exists():
        _run(["open", str(path)])


def uninstall(app_dir: Path, remove_data: bool = False) -> None:
    app = installed_app_path(app_dir)
    if app.exists() and not _remove_tree(app):
        raise InstallError(
            f"Не удалось удалить {app}. Закройте Chat Hub и проверьте права."
        )
    launch_agent = (
        Path.home() / "Library" / "LaunchAgents"
        / "ru.chathub.desktop.autostart.plist"
    )
    try:
        launch_agent.unlink()
    except OSError:
        pass
    data_root = Path.home() / "Library" / "Application Support" / DATA_DIR_NAME
    if remove_data and data_root.exists():
        _remove_tree(data_root)
        _remove_tree(Path.home() / "Library" / "Logs" / DATA_DIR_NAME)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _print_check(deps: list[Dependency]) -> int:
    print(f"{APP_NAME} {read_app_version(find_payload_app())} — проверка системы")
    print(f"macOS: {macos_version()} ({platform.machine()})")
    print(f"Установщик: {frozen_bundle() or payload_dir()}")
    print("-" * 70)
    for line in summary_lines(deps):
        print(line)
    print("-" * 70)
    missing = missing_required(deps)
    if missing:
        for dep in missing:
            if dep.hint:
                print(f"{dep.title}: {dep.hint}")
        return 2
    print("Все обязательные проверки пройдены.")
    return 0


def _cli_log(line: str) -> None:
    print(line, flush=True)


def _default_target(portable: bool) -> Path:
    if portable:
        return DEFAULT_PORTABLE_DIR
    if os.access(default_integration_dir(), os.W_OK):
        return default_integration_dir()
    fallback = integration_fallback_dir()
    fallback.mkdir(parents=True, exist_ok=True)
    return fallback


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="installer_macos.py",
        description="Установщик Chat Hub для macOS (Apple Silicon).",
    )
    parser.add_argument("--check", action="store_true",
                        help="только проверить систему")
    parser.add_argument("--auto", action="store_true",
                        help="установить без графического интерфейса")
    parser.add_argument("--portable", action="store_true",
                        help="портативная установка: приложение и data/ в одной папке")
    parser.add_argument("--dir", default=None,
                        help="каталог установки (по умолчанию /Applications или ~/Applications)")
    parser.add_argument("--profile", default=None,
                        help="создать профиль с указанным именем")
    parser.add_argument("--services", choices=("yandex", "max", "both"),
                        default="both", help="мессенджеры для нового профиля")
    parser.add_argument("--no-run", action="store_true",
                        help="не запускать приложение после установки")
    parser.add_argument("--uninstall", action="store_true",
                        help="удалить Chat Hub.app из каталога --dir")
    parser.add_argument("--remove-data", action="store_true",
                        help="при удалении также стереть профили и журнал")
    parser.add_argument("--yes", action="store_true",
                        help="подтвердить удаление без вопроса")
    args = parser.parse_args(argv)

    target = Path(args.dir).expanduser() if args.dir else _default_target(args.portable)

    if args.uninstall:
        if not args.yes:
            print("Удаление требует --yes. Данные удаляются только с --remove-data.")
            return 1
        try:
            uninstall(target, args.remove_data)
        except InstallError as exc:
            print(f"ОШИБКА: {exc}")
            return 1
        print(f"Удалено: {installed_app_path(target)}")
        return 0

    deps = run_checks(target)
    if args.check:
        return _print_check(deps)

    if args.auto:
        missing = missing_required(deps)
        if missing:
            for dep in missing:
                print(f"ОШИБКА: {dep.title}: {dep.details}")
                if dep.hint:
                    print(f"        {dep.hint}")
            return 1
        try:
            version = perform_install(
                InstallOptions(
                    target=target,
                    portable=args.portable,
                    create_profile=bool(args.profile),
                    profile_name=args.profile or "Main",
                    profile_services=args.services,
                ),
                _cli_log,
                lambda value, text: _cli_log(f"[{value:3d}%] {text}"),
            )
        except InstallError as exc:
            print(f"ОШИБКА: {exc}")
            return 1
        print(f"Chat Hub {version} установлен в {target}")
        if not args.no_run:
            launch_app(target, args.portable)
        return 0

    try:
        from installer_gui import run_wizard
    except Exception as exc:  # noqa: BLE001
        print("Не удалось запустить графический установщик.")
        print(f"Причина: {exc}")
        print("Запустите с --check или --auto.")
        return 1

    return run_wizard(
        version=read_app_version(find_payload_app()),
        portable_default=args.portable,
    )


if __name__ == "__main__":
    sys.exit(main())
