#!/usr/bin/env python3
"""Ядро и CLI установщика Chat Hub для Windows.

Графический мастер находится в installer_gui.py. CLI-режимы (--check,
--auto) работают без PyQt6, чтобы установщик можно было запустить и на
минимальной системе.

Установщик не требует системного Python: он скачивает Python embeddable
3.12 и PyQt6/QtWebEngine в <каталог установки>\\runtime, затем применяет
патч кодеков H.264/AAC (Qt 6.7.2 с проприетарными кодеками).
"""

from __future__ import annotations

import argparse
import ctypes
import hashlib
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path

APP_NAME = "Chat Hub"
APP_ID = "ChatHub.Unified.Desktop.1.0"
PUBLISHER = "Chat Hub"
DEFAULT_TARGET = Path(
    os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local")
) / "ChatHub"

PY_VERSION = "3.12.10"
PY_TAG = "312"
PY_URL = (
    f"https://www.python.org/ftp/python/{PY_VERSION}/"
    f"python-{PY_VERSION}-embed-amd64.zip"
)
# Официальный MD5 с python.org (страница релиза 3.12.10) и SHA-256,
# посчитанный по этому же файлу. Проверяем оба.
PY_MD5 = "fe8ef205f2e9c3ba44d0cf9954e1abd3"
PY_SHA256 = "4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3"
GET_PIP_URL = "https://bootstrap.pypa.io/get-pip.py"

# Версии PyQt6/Qt зафиксированы под патч кодеков H.264/AAC
# (см. installers/windows/codecs/README.md).
PYQT_PIP_PACKAGES = [
    "PyQt6==6.7.1",
    "PyQt6-Qt6==6.7.2",
    "PyQt6-WebEngine==6.7.0",
    "PyQt6-WebEngine-Qt6==6.7.2",
]
CODEC_ARCHIVE_NAME = "qt672-codecs.zip"
CODEC_ARCHIVE_SHA256 = (
    "0e10aa4710145a138f2c1dc48baad874843a47a1eb6909519d32f277cc00bd12"
)
CODEC_PATCH_ID = "qt672-proprietary-1"
CODEC_MARKER_NAME = ".chathub-codecs"
# Офлайн-архив готового runtime (Python + PyQt6 + кодек-патч) внутри
# установщика (payload/runtime/runtime.zip) или рядом с portable ZIP.
RUNTIME_BUNDLE_NAME = "runtime.zip"

USER_AGENT = f"ChatHub-Setup/{PY_VERSION}"

APP_FILES = [
    "app.py",
    "ui_kde.py",
    "ui_desktop.py",
    "updater.py",
    "autostart.py",
    "chathub.png",
    "chathub.ico",
    "VERSION",
    "setup_windows.bat",
    "start_windows.bat",
    "uninstall_windows.bat",
    "uninstall_windows.ps1",
    "README_WINDOWS.md",
    "FUNCTIONALITY.md",
    "USER_GUIDE.md",
    "GUIDE.md",
]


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
    desktop_shortcut: bool = True
    start_menu_shortcut: bool = True
    create_profile: bool = False
    profile_name: str = "Main"
    profile_services: str = "both"


# ---------------------------------------------------------------------------
# Пути payload: рядом с исходниками или внутри PyInstaller onefile
# ---------------------------------------------------------------------------

def payload_dir() -> Path:
    """Каталог с ресурсами: sys._MEIPASS у собранного установщика."""
    bundle = getattr(sys, "_MEIPASS", None)
    if bundle:
        return Path(bundle)
    return Path(__file__).resolve().parent


def project_root() -> Path:
    base = payload_dir()
    if (base / "src" / "app.py").exists():
        return base
    # Из installers/windows в корень проекта.
    candidate = Path(__file__).resolve().parent.parent.parent
    if (candidate / "src" / "app.py").exists():
        return candidate
    return base


def app_source_dir() -> Path:
    root = project_root()
    if (root / "src" / "app.py").exists():
        return root / "src"
    return payload_dir()


def assets_dir() -> Path:
    root = project_root()
    if (root / "assets" / "chathub.png").exists():
        return root / "assets"
    return payload_dir()


def docs_dir() -> Path:
    root = project_root()
    if (root / "docs" / "README_WINDOWS.md").exists():
        return root / "docs"
    return payload_dir() / "docs"


def scripts_dir() -> Path:
    root = project_root()
    candidate = root / "installers" / "windows"
    if (candidate / "setup_windows.bat").exists():
        return candidate
    return payload_dir() / "installers" / "windows"


def guide_source_path() -> Path:
    for candidate in (
        docs_dir() / "guides" / "WINDOWS.md",
        payload_dir() / "GUIDE.md",
        payload_dir() / "docs" / "guides" / "WINDOWS.md",
    ):
        if candidate.exists():
            return candidate
    return payload_dir() / "GUIDE.md"


def guide_text() -> str:
    path = guide_source_path()
    try:
        return path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return ""


def version_file() -> Path:
    root = project_root()
    candidate = root / "VERSION"
    if candidate.exists():
        return candidate
    return payload_dir() / "VERSION"


def read_version(base: Path | None = None) -> str:
    candidates = []
    if base is not None:
        candidates.append(Path(base) / "VERSION")
    candidates.extend([version_file(), payload_dir() / "VERSION"])
    for candidate in candidates:
        try:
            value = candidate.read_text(encoding="utf-8").strip()
        except OSError:
            continue
        if value:
            return value
    return "unknown"


# ---------------------------------------------------------------------------
# Системные проверки
# ---------------------------------------------------------------------------

def _run(args, timeout: float = 20.0, cwd: str | Path | None = None,
         env: dict | None = None) -> tuple[int, str]:
    try:
        result = subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=timeout,
            errors="replace",
            cwd=str(cwd) if cwd else None,
            env=env,
        )
        return result.returncode, (result.stdout or "") + (result.stderr or "")
    except FileNotFoundError:
        return 127, ""
    except subprocess.TimeoutExpired:
        return 124, "превышено время ожидания"
    except Exception as exc:  # noqa: BLE001
        return 1, str(exc)


def _http_ok(url: str, timeout: float = 8.0) -> bool:
    headers = {"User-Agent": USER_AGENT}
    for method in ("HEAD", "GET"):
        try:
            request = urllib.request.Request(
                url, method=method, headers=dict(headers)
            )
            with urllib.request.urlopen(request, timeout=timeout) as response:
                if 200 <= getattr(response, "status", 200) < 400:
                    return True
        except Exception:  # noqa: BLE001
            continue
    return False


def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:  # noqa: BLE001
        return False


def windows_title() -> str:
    try:
        return platform.platform(terse=True)
    except Exception:  # noqa: BLE001
        return platform.platform()


def windows_is_64() -> bool:
    return sys.maxsize > 2 ** 32 and platform.machine().lower() in (
        "amd64", "x86_64", "arm64",
    )


def _free_anchor(target: Path) -> Path:
    current = target
    while not current.exists() and current.parent != current:
        current = current.parent
    return current


def disk_free_bytes(target: Path) -> int:
    try:
        return shutil.disk_usage(_free_anchor(Path(target))).free
    except OSError:
        return 0


def find_csc() -> Path | None:
    windir = Path(os.environ.get("WINDIR", r"C:\Windows"))
    candidates = [
        windir / "Microsoft.NET" / "Framework64" / "v4.0.30319" / "csc.exe",
        windir / "Microsoft.NET" / "Framework" / "v4.0.30319" / "csc.exe",
    ]
    return next((path for path in candidates if path.exists()), None)


def check_windows() -> Dependency:
    if sys.platform != "win32":
        return Dependency("windows", "Windows 10/11 x64", True, "missing",
                          "установщик предназначен для Windows")
    version = platform.version()
    try:
        major = int(version.split(".")[0])
    except ValueError:
        major = 0
    ok_version = major >= 10
    ok_arch = windows_is_64()
    ok = ok_version and ok_arch
    details = f"Windows {version}, {platform.machine()}"
    if not ok_version:
        details += " — нужна Windows 10/11"
    if not ok_arch:
        details += " — нужна 64-битная система"
    return Dependency("windows", "Windows 10/11 x64", True,
                      "ok" if ok else "missing", details)


def check_powershell() -> Dependency:
    rc, out = _run(
        ["powershell", "-NoProfile", "-Command",
         "$PSVersionTable.PSVersion.Major"],
        timeout=15,
    )
    value = out.strip().splitlines()[-1] if out.strip() else ""
    if rc == 0 and value.isdigit() and int(value) >= 5:
        return Dependency("powershell", "PowerShell 5.1+", True, "ok",
                          f"PowerShell {value}")
    return Dependency("powershell", "PowerShell 5.1+", True, "missing",
                      value or "не найден",
                      hint="PowerShell входит в Windows 10/11.")


def runtime_bundle_path() -> Path | None:
    """Ищет встроенный офлайн-архив runtime (в установщике или проекте)."""
    candidates = []
    try:
        candidates.extend([
            payload_dir() / "runtime" / RUNTIME_BUNDLE_NAME,
            payload_dir() / RUNTIME_BUNDLE_NAME,
            scripts_dir() / RUNTIME_BUNDLE_NAME,
            project_root() / "build" / "windows-runtime" / RUNTIME_BUNDLE_NAME,
        ])
    except Exception:  # noqa: BLE001
        pass
    for candidate in candidates:
        try:
            if candidate.is_file():
                return candidate
        except OSError:
            continue
    return None


def check_internet() -> Dependency:
    bundle = runtime_bundle_path()
    if bundle is not None:
        return Dependency(
            "internet", "Интернет (не требуется)", False, "ok",
            "Python/PyQt6/кодеки встроены в установщик",
            hint="Зависимости и кодеки уже в установщике; сеть не нужна.",
        )
    python_ok = _http_ok(PY_URL)
    pypi_ok = _http_ok("https://pypi.org/simple/")
    ok = python_ok and pypi_ok
    details = []
    details.append("python.org — OK" if python_ok else "python.org — нет")
    details.append("pypi.org — OK" if pypi_ok else "pypi.org — нет")
    return Dependency(
        "internet", "Интернет (python.org, pypi.org)", True,
        "ok" if ok else "missing", ", ".join(details),
        hint="Интернет нужен для установки Python и PyQt6 из исходников. "
             "В собранном установщике зависимости уже встроены.",
    )


def check_csc() -> Dependency:
    path = find_csc()
    if path:
        return Dependency("csc", "Компилятор C# (csc.exe)", False, "ok",
                          str(path))
    return Dependency(
        "csc", "Компилятор C# (csc.exe)", False, "warn",
        "не найден; будет использован start_windows.bat",
        hint="csc.exe входит в .NET Framework 4.x в Windows 10/11.",
    )


def check_msvc() -> Dependency:
    system32 = Path(os.environ.get("WINDIR", r"C:\Windows")) / "System32"
    missing = [
        name for name in ("vcruntime140.dll", "msvcp140.dll")
        if not (system32 / name).exists()
    ]
    if not missing:
        return Dependency("msvc", "MSVC Runtime", False, "ok",
                          "vcruntime140.dll, msvcp140.dll")
    return Dependency(
        "msvc", "MSVC Runtime", False, "warn",
        "не найдены: " + ", ".join(missing),
        hint="При проблемах с запуском установите Microsoft Visual C++ "
             "Redistributable 2015-2022 x64.",
    )


def check_free_space(target: Path) -> Dependency:
    free = disk_free_bytes(Path(target))
    required = 1536 * 1024 * 1024
    if free <= 0:
        return Dependency("space", "Свободное место >= 1,5 ГБ", True,
                          "unknown", "не удалось определить")
    human = f"{free / (1024 ** 3):.1f} ГБ свободно"
    return Dependency("space", "Свободное место >= 1,5 ГБ", True,
                      "ok" if free >= required else "missing", human,
                      hint="Освободите место или выберите другой диск.")


def check_admin(target: Path) -> Dependency:
    program_files = os.environ.get("ProgramFiles", r"C:\Program Files")
    in_program_files = str(target).lower().startswith(
        str(program_files).lower()
    )
    if in_program_files and not is_admin():
        return Dependency(
            "admin", "Права администратора", False, "warn",
            "каталог в Program Files — потребуется UAC",
            hint="Запустите установщик от имени администратора или "
                 "выберите каталог в %LOCALAPPDATA%.",
        )
    return Dependency("admin", "Права администратора", False, "info",
                      "не требуются" if not is_admin() else "есть")


def _check_target_path(target: Path) -> tuple[bool, str]:
    target = Path(target).expanduser()
    if not target.is_absolute():
        return False, "Укажите абсолютный путь."
    if target.parent == target:
        return False, "Нельзя устанавливать приложение в корень диска."

    def _norm(path: Path) -> str:
        return os.path.normcase(os.path.normpath(os.path.abspath(str(path))))

    if _norm(target) == _norm(Path.home()):
        return False, "Выберите отдельную папку, а не домашний каталог целиком."
    system_root = Path(os.environ.get("SystemRoot", r"C:\Windows"))
    if _norm(target) == _norm(system_root):
        return False, "Нельзя устанавливать приложение в системный каталог Windows."

    if target.exists() and not target.is_dir():
        return False, f"{target} существует и не является каталогом."
    if target.exists():
        if not (target / "VERSION").exists() and not (target / "app.py").exists():
            try:
                entries = {entry.name for entry in target.iterdir()}
            except OSError as exc:
                return False, f"Нет доступа к {target}: {exc}"
            allowed_data = {
                "UserData", "config", "chathub.log", "chathub.log.1", ".portable",
                "runtime", "__pycache__",
            }
            if entries and not entries.issubset(allowed_data):
                return False, (
                    "Каталог не пуст и не похож на установленный Chat Hub. "
                    "Выберите другой каталог."
                )
    return True, ""


def check_target(target: Path) -> Dependency:
    target = Path(target).expanduser()
    ok, message = _check_target_path(target)
    if not ok:
        return Dependency("target", "Запись в каталог установки", True,
                          "missing", message,
                          hint="Выберите другой каталог.")
    try:
        target.mkdir(parents=True, exist_ok=True)
        probe = target / ".chathub-write-test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
    except OSError as exc:
        return Dependency("target", "Запись в каталог установки", True,
                          "missing", str(exc),
                          hint="Выберите другой каталог.")
    installed = read_version(target)
    if (target / "VERSION").exists():
        return Dependency("target", "Каталог установки", True, "ok",
                          f"найдена версия {installed} — режим обновления")
    return Dependency("target", "Каталог установки", True, "ok",
                      "новая установка")


RUNTIME_PROBE = (
    "import PyQt6.QtWebEngineWidgets; "
    "from PyQt6.QtCore import qVersion, PYQT_VERSION_STR; "
    "raise SystemExit(0 if qVersion() == '6.7.2' and "
    "PYQT_VERSION_STR == '6.7.1' else 3)"
)


def runtime_ready(target: Path) -> bool:
    """Проверяет импорт QtWebEngine и совместимые версии Qt/PyQt6."""
    python = Path(target) / "runtime" / "python.exe"
    if not python.exists():
        return False
    rc, _ = _run([str(python), "-c", RUNTIME_PROBE], timeout=60)
    return rc == 0


def check_runtime(target: Path) -> Dependency:
    bundle = runtime_bundle_path()
    if runtime_ready(target):
        if codec_patch_applied(target):
            return Dependency("runtime", "Python 3.12 + PyQt6/QtWebEngine",
                              True, "ok", "портативное окружение готово")
        if bundle is not None:
            return Dependency(
                "runtime", "Python 3.12 + PyQt6/QtWebEngine + кодеки", True,
                "missing",
                "runtime без патча кодеков — будет переустановлен из установщика (офлайн)",
                hint="Зависимости и кодеки распакуются из установщика, "
                     "интернет не нужен.",
            )
        return Dependency(
            "runtime", "Python 3.12 + PyQt6/QtWebEngine + кодеки", True,
            "missing", "runtime без патча кодеков H.264/AAC",
            hint="Патч кодеков будет применён из архива кодеков.",
        )
    if bundle is not None:
        return Dependency(
            "runtime", "Python 3.12 + PyQt6/QtWebEngine + кодеки", True,
            "missing", "будет установлено из установщика (офлайн)",
            hint="Зависимости и кодеки распакуются из установщика, "
                 "интернет не нужен.",
        )
    return Dependency(
        "runtime", "Python 3.12 + PyQt6/QtWebEngine", True, "missing",
        "будет скачано при установке",
        hint="Нужен интернет; около 250 МБ загрузки.",
    )


def chathub_running(target: Path) -> bool:
    """Проверяет запущенный Chat Hub именно из целевого каталога."""
    env = os.environ.copy()
    env["CHATHUB_TARGET"] = str(target)
    script = (
        "$t = ([IO.Path]::GetFullPath($env:CHATHUB_TARGET)).TrimEnd('\\') + '\\'; "
        "$p = Get-CimInstance Win32_Process "
        "-Filter \"Name='ChatHub.exe' or Name='pythonw.exe'\" "
        "-ErrorAction SilentlyContinue; "
        "foreach ($x in $p) { "
        "  $path = $x.ExecutablePath; $cmd = $x.CommandLine; "
        "  if ($path -and $path.StartsWith($t, "
        "[StringComparison]::OrdinalIgnoreCase)) { Write-Output 1; exit } "
        "  if ($cmd -and $cmd.IndexOf($t, "
        "[StringComparison]::OrdinalIgnoreCase) -ge 0) "
        "{ Write-Output 1; exit } "
        "} "
        "Write-Output 0"
    )
    rc, out = _run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
         "-Command", script],
        timeout=20,
        env=env,
    )
    return rc == 0 and "1" in out


def check_running(target: Path) -> Dependency:
    if chathub_running(target):
        return Dependency(
            "running", "Chat Hub не запущен", True, "missing",
            "приложение запущено из этого каталога",
            hint="Закройте Chat Hub через меню трея → «Выход».",
        )
    return Dependency("running", "Chat Hub не запущен", True, "ok",
                      "запущенных копий нет")


def run_checks(target: Path | None = None) -> list[Dependency]:
    if target is None:
        target = DEFAULT_TARGET
    return [
        check_windows(),
        check_powershell(),
        check_internet(),
        check_free_space(target),
        check_target(target),
        check_running(target),
        check_runtime(target),
        check_msvc(),
        check_csc(),
        check_admin(target),
    ]


def missing_required(deps: list[Dependency]) -> list[Dependency]:
    return [
        dep for dep in deps
        if dep.required and dep.status in ("missing", "unknown")
    ]


def summary_lines(deps: list[Dependency]) -> list[str]:
    marks = {
        "ok": "[OK]",
        "missing": "[!!]",
        "warn": "[??]",
        "info": "[--]",
        "unknown": "[..]",
    }
    return [
        f"{marks.get(dep.status, '[..]')} {dep.title}: {dep.details}"
        for dep in deps
    ]


# ---------------------------------------------------------------------------
# Загрузка и установка зависимостей
# ---------------------------------------------------------------------------

def _download(url: str, destination: Path, log, progress=None,
              start: int = 0, end: int = 40) -> None:
    request = urllib.request.Request(
        url, headers={"User-Agent": USER_AGENT}
    )
    destination.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(request, timeout=60) as response, \
            open(destination, "wb") as handle:
        total = int(response.headers.get("Content-Length") or 0)
        done = 0
        while True:
            chunk = response.read(1024 * 256)
            if not chunk:
                break
            handle.write(chunk)
            done += len(chunk)
            if progress and total:
                value = start + int((end - start) * done / total)
                progress(value, f"Загрузка {destination.name}…")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _md5(path: Path) -> str:
    digest = hashlib.md5()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def codecs_archive_path() -> Path:
    for candidate in (
        scripts_dir() / "codecs" / CODEC_ARCHIVE_NAME,
        payload_dir() / "installers" / "windows" / "codecs" / CODEC_ARCHIVE_NAME,
    ):
        if candidate.exists():
            return candidate
    return scripts_dir() / "codecs" / CODEC_ARCHIVE_NAME


def codecs_marker_path(target: Path) -> Path:
    return Path(target) / "runtime" / CODEC_MARKER_NAME


def codec_patch_applied(target: Path) -> bool:
    marker = codecs_marker_path(target)
    try:
        return marker.read_text(encoding="ascii").strip() == CODEC_PATCH_ID
    except OSError:
        return False


def apply_codec_patch(target: Path, log) -> None:
    """Распаковывает патч QtWebEngine с H.264/AAC в PyQt6\\Qt6."""
    target = Path(target)
    if codec_patch_applied(target):
        log("Патч кодеков H.264/AAC уже применён.")
        return
    archive = codecs_archive_path()
    if not archive.exists():
        raise InstallError(
            f"Не найден архив кодеков {CODEC_ARCHIVE_NAME}. "
            "Пересоберите установщик или распакуйте пакет заново."
        )
    actual = _sha256(archive)
    if actual != CODEC_ARCHIVE_SHA256:
        raise InstallError(
            "Контрольная сумма архива кодеков не совпала; файл повреждён."
        )
    qt6 = (
        target / "runtime" / "Lib" / "site-packages" / "PyQt6" / "Qt6"
    )
    if not (qt6 / "bin").is_dir():
        raise InstallError(
            "Не найдена папка runtime\\Lib\\site-packages\\PyQt6\\Qt6."
        )
    log("Применение патча кодеков H.264/AAC (Qt 6.7.2)…")
    with zipfile.ZipFile(archive) as zf:
        for info in zf.infolist():
            name = info.filename
            if not name or name.endswith("/"):
                continue
            parts = Path(name).parts
            if Path(name).is_absolute() or ".." in parts:
                raise InstallError(f"Недопустимый путь в архиве кодеков: {name}")
            destination = qt6.joinpath(*parts)
            destination.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as source, open(destination, "wb") as handle:
                shutil.copyfileobj(source, handle, 1024 * 1024)
    if not runtime_ready(target):
        raise InstallError(
            "После применения патча кодеков QtWebEngine не импортируется. "
            "Удалите папку runtime и повторите установку."
        )
    codecs_marker_path(target).write_text(
        CODEC_PATCH_ID + "\n", encoding="ascii"
    )
    log("Кодеки H.264/AAC применены.")


def _extract_bundled_runtime(target: Path, runtime: Path, bundle: Path,
                             log, progress=None) -> None:
    log("Установка встроенного окружения Python/PyQt6/кодеков (офлайн)…")
    if runtime.exists():
        log("Удаление старого runtime…")
        shutil.rmtree(runtime, ignore_errors=True)
    runtime.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(bundle) as zf:
        entries = [i for i in zf.infolist() if not i.filename.endswith("/")]
        total = max(1, len(entries))
        for index, info in enumerate(entries, 1):
            name = info.filename
            parts = Path(name).parts
            if not name or Path(name).is_absolute() or ".." in parts:
                raise InstallError(
                    f"Недопустимый путь в архиве окружения: {name}"
                )
            destination = runtime.joinpath(*parts)
            destination.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as source, open(destination, "wb") as handle:
                shutil.copyfileobj(source, handle, 1024 * 1024)
            if progress and (index == total or index % 100 == 0):
                value = 20 + int(50 * index / total)
                progress(value, "Распаковка встроенного окружения…")
    if not runtime_ready(target):
        raise InstallError(
            "Встроенное окружение не прошло проверку импорта PyQt6. "
            "Установщик повреждён; скачайте его заново."
        )
    if not codec_patch_applied(target):
        raise InstallError(
            "Во встроенном окружении отсутствует патч кодеков H.264/AAC."
        )
    log("Встроенное окружение установлено (интернет не использовался).")


def install_dependencies(target: Path, log, progress=None) -> None:
    """Ставит готовый runtime из установщика или скачивает его (fallback)."""
    target = Path(target)
    runtime = target / "runtime"
    bundle = runtime_bundle_path()
    if runtime_ready(target):
        if codec_patch_applied(target):
            log("Портативное окружение уже установлено.")
            return
        if bundle is not None:
            log("Runtime без патча кодеков — переустановка из встроенного архива…")
            _extract_bundled_runtime(target, runtime, bundle, log, progress)
            return
        apply_codec_patch(target, log)
        return

    if bundle is not None:
        _extract_bundled_runtime(target, runtime, bundle, log, progress)
        return

    if not _http_ok(PY_URL) or not _http_ok("https://pypi.org/simple/"):
        raise InstallError(
            "Нет доступа к python.org/pypi.org. Проверьте интернет или "
            "используйте заранее подготовленный portable-пакет."
        )

    if runtime.exists():
        log("Удаление старого runtime…")
        shutil.rmtree(runtime, ignore_errors=True)
    runtime.mkdir(parents=True, exist_ok=True)

    tmp = Path(tempfile.mkdtemp(prefix="chathub-setup-"))
    python_zip = tmp / f"python-{PY_VERSION}-embed-amd64.zip"
    get_pip = tmp / "get-pip.py"
    try:
        log(f"Скачивание Python {PY_VERSION} embeddable…")
        _download(PY_URL, python_zip, log, progress, 5, 20)

        md5 = _md5(python_zip)
        sha = _sha256(python_zip)
        if md5 != PY_MD5 or sha != PY_SHA256:
            raise InstallError(
                "Контрольная сумма Python не совпала. Загрузка повреждена "
                "или подменена; повторите установку."
            )
        log("Контрольные суммы Python совпадают.")

        log("Распаковка Python в runtime…")
        with zipfile.ZipFile(python_zip) as archive:
            archive.extractall(runtime)

        pth = runtime / f"python{PY_TAG}._pth"
        if not pth.exists():
            raise InstallError(f"Не найден {pth.name} после распаковки.")
        lines = pth.read_text(encoding="utf-8", errors="replace").splitlines()
        lines = [
            re.sub(r"^#\s*import site\s*$", "import site", line)
            for line in lines
        ]
        if "import site" not in lines:
            lines.append("import site")
        pth.write_text("\n".join(lines) + "\n", encoding="ascii")

        log("Подготовка pip…")
        _download(GET_PIP_URL, get_pip, log, progress, 20, 25)
        rc, out = _run([str(runtime / "python.exe"), str(get_pip)],
                       timeout=180)
        if rc != 0:
            raise InstallError("get-pip.py завершился с ошибкой:\n" + out)

        log("Обновление pip…")
        rc, out = _run(
            [str(runtime / "python.exe"), "-m", "pip", "install",
             "--upgrade", "pip", "--disable-pip-version-check"],
            timeout=300,
        )
        if rc != 0:
            raise InstallError("Не удалось обновить pip:\n" + out)

        log("Установка PyQt6 и PyQt6-WebEngine (большая загрузка)…")
        rc, out = _run(
            [str(runtime / "python.exe"), "-m", "pip", "install"]
            + PYQT_PIP_PACKAGES
            + ["--disable-pip-version-check"],
            timeout=900,
        )
        if rc != 0:
            raise InstallError("Не удалось установить PyQt6:\n" + out)

        if not runtime_ready(target):
            raise InstallError(
                "PyQt6 установлен, но не импортируется. Проверьте "
                "python312._pth и повторите установку."
            )
        apply_codec_patch(target, log)
        if not (runtime / "pythonw.exe").exists():
            raise InstallError("runtime\\pythonw.exe не создан.")
        log("Портативное окружение готово.")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ---------------------------------------------------------------------------
# Launcher, ярлыки, реестр
# ---------------------------------------------------------------------------

LAUNCHER_CS = r"""using System;
using System.IO;
using System.Diagnostics;
using System.Runtime.InteropServices;

class Program {
    [DllImport("shell32.dll", SetLastError=true)]
    static extern int SetCurrentProcessExplicitAppUserModelID(
        [MarshalAs(UnmanagedType.LPWStr)] string AppID);

    [DllImport("user32.dll", CharSet = CharSet.Unicode)]
    static extern int MessageBox(
        IntPtr hWnd, string text, string caption, uint type);

    [STAThread]
    static void Main() {
        try {
            SetCurrentProcessExplicitAppUserModelID(
                "ChatHub.Unified.Desktop.1.0");
        } catch {}
        string dir = AppDomain.CurrentDomain.BaseDirectory;
        string runtime = Path.Combine(dir, "runtime");
        string pyw = Path.Combine(runtime, "pythonw.exe");
        string app = Path.Combine(dir, "app.py");

        if (!File.Exists(app)) {
            MessageBox(IntPtr.Zero,
                "Не найден файл app.py.\n\nПапка Chat Hub скопирована не полностью.\nРаспакуйте архив chathub-<версия>-windows.zip заново.",
                "Chat Hub", 0x10);
            return;
        }
        if (!File.Exists(pyw)) {
            MessageBox(IntPtr.Zero,
                "Не найдено портативное окружение runtime\\pythonw.exe.\n\nЗапустите setup_windows.bat или установщик Chat Hub.",
                "Chat Hub", 0x10);
            return;
        }

        ProcessStartInfo psi = new ProcessStartInfo();
        psi.FileName = pyw;
        psi.Arguments = "\"" + app + "\"";
        psi.WorkingDirectory = dir;
        psi.UseShellExecute = false;
        psi.CreateNoWindow = true;
        try {
            Process.Start(psi);
        } catch (Exception ex) {
            MessageBox(IntPtr.Zero,
                "Не удалось запустить Chat Hub:\n" + ex.Message,
                "Chat Hub", 0x10);
        }
    }
}
"""


def _debug(message: str) -> None:
    """Диагностика установщика: включается переменной CHATHUB_SETUP_DEBUG."""
    path = os.environ.get("CHATHUB_SETUP_DEBUG")
    if not path:
        return
    if path == "1":
        path = str(Path(tempfile.gettempdir()) / "ChatHubSetup-debug.log")
    try:
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(message.rstrip() + "\n")
    except OSError:
        pass


def build_launcher(target: Path, log) -> bool:
    """Собирает ChatHub.exe (winexe) через csc.exe. Возвращает успех."""
    target = Path(target)
    csc = find_csc()
    _debug(f"build_launcher target={target} csc={csc}")
    if csc is None:
        log("[WARN] csc.exe не найден — используйте start_windows.bat.")
        return False
    source = target / "launcher.cs"
    source.write_text(LAUNCHER_CS, encoding="utf-8-sig")
    try:
        command = [str(csc), "/target:winexe", "/out:ChatHub.exe", "/nologo"]
        if (target / "chathub.ico").exists():
            command.append("/win32icon:chathub.ico")
        command.append("launcher.cs")
        rc, out = _run(command, timeout=120, cwd=target)
        _debug(f"csc rc={rc} out={out.strip()[:1000]}")
        if rc != 0:
            log("[ERROR] csc.exe: " + out.strip())
            return False
        if not (target / "ChatHub.exe").exists():
            log("[ERROR] csc.exe не создал ChatHub.exe.")
            return False
        log("Создан ChatHub.exe.")
        return True
    finally:
        try:
            source.unlink()
        except OSError:
            pass


def _powershell(script: str, env: dict | None = None,
                timeout: float = 120) -> tuple[int, str]:
    return _run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
         "-Command", script],
        timeout=timeout,
        env=env,
    )


SHORTCUT_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
$target = $env:CHATHUB_TARGET
$exe = Join-Path $target 'ChatHub.exe'
$pyw = Join-Path $target 'runtime\pythonw.exe'
$app = Join-Path $target 'app.py'
$icon = Join-Path $target 'chathub.ico'
if (-not (Test-Path $exe) -and -not (Test-Path $pyw)) {
    throw 'Neither ChatHub.exe nor runtime\pythonw.exe exists.'
}
$shell = New-Object -ComObject WScript.Shell
$dirs = @()
if ($env:CHATHUB_DESKTOP -eq '1') {
    $dirs += [Environment]::GetFolderPath('Desktop')
}
if ($env:CHATHUB_STARTMENU -eq '1') {
    $dirs += [Environment]::GetFolderPath('Programs')
}
$created = 0
foreach ($dir in $dirs) {
    if ([string]::IsNullOrWhiteSpace($dir)) { continue }
    $lnkPath = Join-Path $dir 'Chat Hub.lnk'
    $lnk = $shell.CreateShortcut($lnkPath)
    if (Test-Path $exe) {
        $lnk.TargetPath = $exe
        $lnk.Arguments = ''
    } else {
        $lnk.TargetPath = $pyw
        $lnk.Arguments = '"' + $app + '"'
    }
    $lnk.WorkingDirectory = $target
    $lnk.IconLocation = $icon
    $lnk.Description = 'Chat Hub Messenger'
    $lnk.Save()
    if (Test-Path $lnkPath) { $created++ }
}
Write-Output $created
"""


def create_shortcuts(target: Path, log, desktop: bool = True,
                     start_menu: bool = True) -> int:
    env = os.environ.copy()
    env["CHATHUB_TARGET"] = str(target)
    # Каталоги Рабочего стола и меню Пуск резолвит сам PowerShell:
    # передавать их через stdout нельзя — кодировка консоли портит
    # кириллические пути (например, F:\Рабочий стол).
    env["CHATHUB_DESKTOP"] = "1" if desktop else "0"
    env["CHATHUB_STARTMENU"] = "1" if start_menu else "0"
    rc, out = _powershell(SHORTCUT_SCRIPT, env=env)
    if rc != 0:
        log("[ERROR] не удалось создать ярлыки: " + out.strip())
        return 0
    try:
        count = int(out.strip().splitlines()[-1])
    except (ValueError, IndexError):
        count = 0
    if count:
        log(f"Создано ярлыков: {count}.")
    return count


REMOVE_SHORTCUTS_SCRIPT = r"""
$ErrorActionPreference = 'SilentlyContinue'
$target = $env:CHATHUB_TARGET
$shell = New-Object -ComObject WScript.Shell
foreach ($dir in @(
    [Environment]::GetFolderPath('Desktop'),
    [Environment]::GetFolderPath('Programs'),
    $target
)) {
    if ([string]::IsNullOrWhiteSpace($dir)) { continue }
    $path = Join-Path $dir 'Chat Hub.lnk'
    if (-not (Test-Path $path)) { continue }
    $lnk = $shell.CreateShortcut($path)
    $targetRoot = $target.TrimEnd('\')
    $prefix = $targetRoot + '\'
    $workingDir = ([string]$lnk.WorkingDirectory).TrimEnd('\')
    $shortcutTarget = [string]$lnk.TargetPath
    if ($workingDir -ieq $targetRoot -or
        $shortcutTarget.StartsWith($prefix,
            [StringComparison]::OrdinalIgnoreCase)) {
        Remove-Item -LiteralPath $path -Force
    }
}
"""


def remove_shortcuts(target: Path, log) -> None:
    env = os.environ.copy()
    env["CHATHUB_TARGET"] = str(target)
    _powershell(REMOVE_SHORTCUTS_SCRIPT, env=env, timeout=60)
    log("Ярлыки Chat Hub для этого каталога удалены (если были).")


UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\ChatHub"


def write_uninstall_registry(target: Path, version: str, log) -> None:
    import winreg

    target = Path(target)
    icon = target / "chathub.ico"
    uninstall = target / "uninstall_windows.ps1"
    powershell = (
        Path(os.environ.get("WINDIR", r"C:\Windows"))
        / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    )
    command = (
        f'"{powershell}" -NoProfile -ExecutionPolicy Bypass '
        f'-File "{uninstall}" -Target "{target}"'
    )
    size = 0
    for root, _dirs, files in os.walk(target):
        for name in files:
            try:
                size += (Path(root) / name).stat().st_size
            except OSError:
                pass
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as key:
        winreg.SetValueEx(key, "DisplayName", 0, winreg.REG_SZ, APP_NAME)
        winreg.SetValueEx(key, "DisplayVersion", 0, winreg.REG_SZ, version)
        winreg.SetValueEx(key, "Publisher", 0, winreg.REG_SZ, PUBLISHER)
        winreg.SetValueEx(key, "InstallLocation", 0, winreg.REG_SZ,
                          str(target))
        winreg.SetValueEx(key, "DisplayIcon", 0, winreg.REG_SZ, str(icon))
        winreg.SetValueEx(key, "UninstallString", 0, winreg.REG_SZ, command)
        winreg.SetValueEx(key, "QuietUninstallString", 0, winreg.REG_SZ,
                          command + " -Quiet")
        winreg.SetValueEx(key, "NoModify", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(key, "NoRepair", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(key, "EstimatedSize", 0, winreg.REG_DWORD,
                          max(1, size // 1024))
    log("Запись добавлена в «Программы и компоненты».")


def remove_uninstall_registry(target: Path, log) -> None:
    import winreg

    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, UNINSTALL_KEY, 0,
            winreg.KEY_READ | winreg.KEY_WRITE,
        ) as key:
            try:
                value, _ = winreg.QueryValueEx(key, "InstallLocation")
            except OSError:
                value = ""
            if str(value).lower() == str(target).lower():
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY)
                log("Запись удаления удалена из реестра.")
    except FileNotFoundError:
        pass
    except OSError as exc:
        log(f"[WARN] не удалось удалить запись реестра: {exc}")


# ---------------------------------------------------------------------------
# Установка
# ---------------------------------------------------------------------------

def _sanitize_profile_name(name: str) -> str:
    return re.sub(r"[^\w .@-]", "_", (name or "").strip())[:64].strip(" .")


def validate_target(target: Path) -> tuple[bool, str]:
    target = Path(target).expanduser()
    ok, message = _check_target_path(target)
    if not ok:
        return False, message
    try:
        target.mkdir(parents=True, exist_ok=True)
        probe = target / ".chathub-write-test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
    except OSError as exc:
        return False, f"Нет записи в {target}: {exc}"
    return True, ""


def create_profile(target: Path, name: str, services: str) -> Path:
    safe = _sanitize_profile_name(name)
    if not safe:
        raise InstallError("Недопустимое имя профиля.")
    profile = Path(target) / "UserData" / safe
    if profile.exists():
        raise InstallError(f"Профиль «{safe}» уже существует.")
    profile.mkdir(parents=True)
    content = "yandex,max" if services == "both" else services
    if content not in ("yandex", "max", "yandex,max"):
        content = "yandex,max"
    (profile / "services.txt").write_text(content, encoding="utf-8")
    return profile


def _copy_file(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)


def perform_install(source: Path, options: InstallOptions, log,
                    progress=None) -> str:
    source = Path(source)
    target = Path(options.target).expanduser()
    ok, message = validate_target(target)
    if not ok:
        raise InstallError(message)
    if chathub_running(target):
        raise InstallError(
            "Chat Hub запущен из этого каталога. Закройте его через меню "
            "трея → «Выход» и повторите установку."
        )

    def report(value: int, text: str) -> None:
        if progress:
            progress(value, text)

    old_version = ""
    try:
        old_version = (target / "VERSION").read_text(encoding="utf-8").strip()
    except OSError:
        pass
    new_version = read_version(source)

    report(3, "Проверка каталога")
    log(f"Каталог установки: {target}")
    if old_version and old_version != new_version:
        log(f"Обновление: {old_version} → {new_version}")
    elif old_version:
        log(f"Переустановка версии {new_version}")
    else:
        log(f"Новая установка: {new_version}")

    report(8, "Копирование файлов")
    copy_sources: dict[str, Path] = {
        "app.py": app_source_dir() / "app.py",
        "ui_kde.py": app_source_dir() / "ui_kde.py",
        "ui_desktop.py": app_source_dir() / "ui_desktop.py",
        "updater.py": app_source_dir() / "updater.py",
        "autostart.py": app_source_dir() / "autostart.py",
        "chathub.png": assets_dir() / "chathub.png",
        "chathub.ico": assets_dir() / "chathub.ico",
        "VERSION": version_file(),
    }
    for name in (
        "setup_windows.bat",
        "start_windows.bat",
        "uninstall_windows.bat",
        "uninstall_windows.ps1",
    ):
        copy_sources[name] = scripts_dir() / name
    for name in ("README_WINDOWS.md", "FUNCTIONALITY.md", "USER_GUIDE.md"):
        copy_sources[name] = docs_dir() / name
    copy_sources["GUIDE.md"] = guide_source_path()

    copied = 0
    for name in APP_FILES:
        src = copy_sources.get(name)
        if src is None or not src.exists():
            log(f"[WARN] пропущен {name}: файл не найден.")
            continue
        _copy_file(src, target / name)
        copied += 1
    log(f"Скопировано файлов: {copied}.")
    cache = target / "__pycache__"
    if cache.is_dir():
        shutil.rmtree(cache, ignore_errors=True)

    report(20, "Портативное окружение Python")
    install_dependencies(target, log, progress)

    report(75, "Создание ChatHub.exe")
    build_launcher(target, log)

    marker = target / ".portable"
    if options.portable:
        try:
            marker.write_text("portable", encoding="utf-8")
        except OSError:
            pass
        remove_shortcuts(target, log)
        remove_uninstall_registry(target, log)
        report(88, "Портативный режим")
        log("Портативный режим: ярлыки и запись удаления не создаются.")
    else:
        try:
            marker.unlink()
        except OSError:
            pass
        report(85, "Ярлыки и запись удаления")
        created = create_shortcuts(
            target, log,
            desktop=options.desktop_shortcut,
            start_menu=options.start_menu_shortcut,
        )
        if (options.desktop_shortcut or options.start_menu_shortcut) and created == 0:
            log("[WARN] ярлыки не созданы; приложение можно запускать "
                "через ChatHub.exe или start_windows.bat.")
        write_uninstall_registry(target, new_version, log)

    if options.create_profile:
        report(93, "Первый профиль")
        safe = _sanitize_profile_name(options.profile_name)
        if safe and (target / "UserData" / safe).exists():
            log(f"Профиль «{safe}» уже существует — пропущен.")
        else:
            profile = create_profile(
                target, options.profile_name, options.profile_services
            )
            log(f"Создан профиль: {profile.name}")

    report(96, "Проверка установки")
    installed = read_version(target)
    if installed != new_version:
        raise InstallError(
            f"После установки версия {installed}, ожидалась {new_version}."
        )
    log(f"Установлен Chat Hub {installed}.")
    report(100, "Готово")
    return installed


def launch_app(target: Path) -> bool:
    target = Path(target)
    exe = target / "ChatHub.exe"
    bat = target / "start_windows.bat"
    try:
        if exe.exists():
            subprocess.Popen([str(exe)], cwd=str(target))
            return True
        if bat.exists():
            subprocess.Popen(
                ["cmd", "/c", str(bat)], cwd=str(target),
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            return True
    except OSError:
        return False
    return False


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _print_check(deps: list[Dependency], target: Path) -> int:
    print(f"{APP_NAME} {read_version()} — проверка системы")
    print(f"Система: {windows_title()}")
    print(f"Каталог: {target}")
    print("-" * 70)
    for line in summary_lines(deps):
        print(line)
    print("-" * 70)
    missing = missing_required(deps)
    if missing:
        print("Не готово: " + ", ".join(dep.title for dep in missing))
        return 2
    print("Все обязательные компоненты на месте.")
    return 0


def _cli_log(line: str) -> None:
    print(line, flush=True)


def main(argv: list[str] | None = None) -> int:
    # В windowed-сборке PyInstaller sys.stdout/stderr могут быть None.
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")
    # Консоль Windows может быть в cp1251/cp866: не падаем на символах
    # вроде стрелок, а заменяем их.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except Exception:  # noqa: BLE001
            pass
    parser = argparse.ArgumentParser(
        prog="installer_windows.py",
        description="Установщик Chat Hub для Windows.",
    )
    parser.add_argument("--check", action="store_true",
                        help="только проверить систему")
    parser.add_argument("--auto", action="store_true",
                        help="установить без графического интерфейса")
    parser.add_argument("--dir", default=str(DEFAULT_TARGET),
                        help="каталог установки")
    parser.add_argument("--install-deps", action="store_true",
                        help="установить встроенное окружение (или скачать из сети)")
    parser.add_argument("--portable", action="store_true",
                        help="портативный режим: без ярлыков и реестра")
    parser.add_argument("--no-desktop", action="store_true",
                        help="не создавать ярлык на Рабочем столе")
    parser.add_argument("--no-start-menu", action="store_true",
                        help="не создавать ярлык в меню Пуск")
    parser.add_argument("--no-run", action="store_true",
                        help="не запускать приложение после установки")
    parser.add_argument("--profile", default=None,
                        help="создать профиль с указанным именем")
    parser.add_argument("--services", choices=("yandex", "max", "both"),
                        default="both", help="мессенджеры нового профиля")
    args = parser.parse_args(argv)

    target = Path(args.dir).expanduser()
    if args.auto:
        ok, message = validate_target(target)
        if not ok:
            print(f"ОШИБКА: {message}")
            return 1
    deps = run_checks(target)
    if args.check:
        return _print_check(deps, target)

    if args.auto:
        missing = missing_required(deps)
        if missing:
            if not args.install_deps and runtime_bundle_path() is None:
                print("Не хватает: " + ", ".join(
                    dep.title for dep in missing))
                print("Повторите с --install-deps или запустите мастер.")
                return 1
            try:
                install_dependencies(target, _cli_log)
            except InstallError as exc:
                print(f"ОШИБКА: {exc}")
                return 1
            deps = run_checks(target)
            missing = missing_required(deps)
            if missing:
                print("Не хватает: " + ", ".join(
                    dep.title for dep in missing))
                return 1
        try:
            version = perform_install(
                payload_dir(),
                InstallOptions(
                    target=target,
                    portable=args.portable,
                    desktop_shortcut=not (args.no_desktop or args.portable),
                    start_menu_shortcut=not (
                        args.no_start_menu or args.portable),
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
            launch_app(target)
        return 0

    try:
        from installer_gui import run_wizard
    except Exception as exc:  # noqa: BLE001
        print("Не удалось запустить графический установщик.")
        print(f"Причина: {exc}")
        print("Запустите: installer_windows.py --auto --install-deps")
        return 1
    return run_wizard(payload_dir=payload_dir(), target=target)


if __name__ == "__main__":
    sys.exit(main())
