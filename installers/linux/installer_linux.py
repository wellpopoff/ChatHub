#!/usr/bin/env python3
"""Ядро и CLI установщика Chat Hub для Linux.

Графический интерфейс находится в installer_gui.py и использует функции
этого модуля. CLI-режимы (--check, --auto) работают без PySide6, чтобы
установщик можно было запустить и на минимальной системе.
"""

from __future__ import annotations

import argparse
import os
import platform
import shlex
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

APP_NAME = "Chat Hub"
DEFAULT_TARGET = Path.home() / ".local" / "share" / "ChatHub"

# Файлы приложения, которые нужно установить/обновить.
APP_FILES = [
    "app.py",
    "ui_kde.py",
    "updater.py",
    "autostart.py",
    "chathub.png",
    "VERSION",
    "install_linux.sh",
    "update_linux.sh",
    "uninstall_linux.sh",
    "start_linux.sh",
    "run_linux.sh",
    "installer_linux.py",
    "installer_gui.py",
    "installer_bootstrap.sh",
    "README_INSTALL.md",
    "FUNCTIONALITY.md",
    "USER_GUIDE.md",
    "GUIDE.md",
]
EXECUTABLE_FILES = {
    "install_linux.sh",
    "update_linux.sh",
    "uninstall_linux.sh",
    "start_linux.sh",
    "run_linux.sh",
    "installer_bootstrap.sh",
}


class InstallError(RuntimeError):
    """Ошибка установки, пригодная для показа пользователю."""


@dataclass
class Dependency:
    key: str
    title: str
    required: bool
    status: str = "unknown"  # ok | missing | warn | info
    details: str = ""
    packages: list[str] = field(default_factory=list)
    hint: str = ""


@dataclass
class InstallOptions:
    target: Path
    desktop_shortcut: bool = True
    bin_launcher: bool = True
    create_profile: bool = False
    profile_name: str = "Main"
    profile_services: str = "yandex,max"
    portable: bool = False


# ---------------------------------------------------------------------------
# Общие сведения о системе
# ---------------------------------------------------------------------------

def payload_dir() -> Path:
    return Path(__file__).resolve().parent


def project_root() -> Path:
    """Корень исходников (или каталог плоского пакета)."""
    here = payload_dir()
    if (here / "app.py").exists():
        return here
    for parent in (here, *here.parents):
        if (parent / "src" / "app.py").exists():
            return parent
    return here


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
    if (root / "docs" / "README_INSTALL.md").exists():
        return root / "docs"
    return payload_dir()


def asset_path(name: str) -> Path:
    path = assets_dir() / name
    if path.exists():
        return path
    return payload_dir() / name


def guides_dir() -> Path:
    root = project_root()
    candidate = root / "docs" / "guides"
    if candidate.exists():
        return candidate
    return payload_dir()


def guide_source_path() -> Path:
    for name in ("GUIDE.md", "LINUX.md"):
        path = guides_dir() / name
        if path.exists():
            return path
    return payload_dir() / "GUIDE.md"


def guide_text() -> str:
    for path in (guide_source_path(), payload_dir() / "GUIDE.md"):
        try:
            text = path.read_text(encoding="utf-8", errors="replace").strip()
        except OSError:
            continue
        if text:
            return text
    return ""


def ffmpeg_source_dir() -> Path:
    candidate = payload_dir() / "ffmpeg"
    if candidate.exists():
        return candidate
    return project_root() / "installers" / "linux" / "ffmpeg"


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


def read_os_release() -> dict[str, str]:
    data: dict[str, str] = {}
    try:
        with open("/etc/os-release", "r", encoding="utf-8") as handle:
            for line in handle:
                if "=" not in line:
                    continue
                key, value = line.rstrip("\n").split("=", 1)
                data[key] = value.strip('"')
    except OSError:
        pass
    return data


def os_title() -> str:
    data = read_os_release()
    return data.get("PRETTY_NAME") or platform.platform()


def package_manager() -> str | None:
    for name in ("dnf", "apt-get", "zypper", "pacman"):
        if shutil.which(name):
            return name
    return None


def is_root() -> bool:
    return os.geteuid() == 0


def system_python() -> str:
    """Python для создания .venv; системный предпочтительнее."""
    for candidate in ("/usr/bin/python3", shutil.which("python3")):
        if candidate and Path(candidate).exists():
            return candidate
    return sys.executable


def session_type() -> str:
    value = os.environ.get("XDG_SESSION_TYPE", "").strip().lower()
    if value:
        return value
    if os.environ.get("WAYLAND_DISPLAY"):
        return "wayland"
    if os.environ.get("DISPLAY"):
        return "x11"
    return "unknown"


def is_wayland() -> bool:
    return session_type() == "wayland"


def has_gui() -> bool:
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def _run(args: list[str], timeout: float = 15.0) -> tuple[int, str]:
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
    except Exception as exc:  # noqa: BLE001
        return 1, str(exc)


def _qt_platform_dirs() -> list[Path]:
    dirs: list[Path] = []
    try:
        code = (
            "from PySide6.QtCore import QLibraryInfo;"
            "print(QLibraryInfo.path(QLibraryInfo.LibraryPath.PluginsPath))"
        )
        rc, out = _run([system_python(), "-c", code], timeout=10)
        if rc == 0 and out.strip():
            dirs.append(Path(out.strip()) / "platforms")
    except Exception:  # noqa: BLE001
        pass
    dirs.extend(
        Path(path) / "platforms"
        for path in (
            "/usr/lib64/qt6/plugins",
            "/usr/lib/qt6/plugins",
            "/usr/lib/x86_64-linux-gnu/qt6/plugins",
            "/usr/lib/aarch64-linux-gnu/qt6/plugins",
        )
    )
    return dirs


def _has_qt_wayland_plugin() -> bool:
    for directory in _qt_platform_dirs():
        try:
            if any(directory.glob("libqwayland*.so")):
                return True
        except OSError:
            continue
    # PySide6 из pip кладёт плагины внутрь пакета.
    try:
        import PySide6  # noqa: F401
        base = Path(PySide6.__file__).resolve().parent
        return any((base / "Qt" / "plugins" / "platforms").glob("libqwayland*.so"))
    except Exception:  # noqa: BLE001
        return False


# ---------------------------------------------------------------------------
# Пакеты для разных дистрибутивов
# ---------------------------------------------------------------------------

def packages_for(pm: str | None) -> dict[str, list[str]]:
    if pm == "dnf":
        return {
            "python": ["python3"],
            "pyside6": ["python3-pyside6"],
            "venv": ["python3-libs"],
            "qtwayland": ["qt6-qtwayland"],
            "portal": ["xdg-desktop-portal", "xdg-desktop-portal-kde", "pipewire"],
            "pipewire": ["pipewire"],
            "pkexec": ["polkit"],
        }
    if pm == "apt-get":
        return {
            "python": ["python3"],
            "pyside6": [
                "python3-pyside6.qtwidgets",
                "python3-pyside6.qtwebenginewidgets",
            ],
            "venv": ["python3-venv"],
            "qtwayland": ["qt6-wayland"],
            "portal": ["xdg-desktop-portal", "xdg-desktop-portal-kde", "pipewire"],
            "pipewire": ["pipewire"],
            "pkexec": ["policykit-1"],
        }
    if pm == "zypper":
        return {
            "python": ["python3"],
            "pyside6": ["python3-pyside6"],
            "venv": ["python3"],
            "qtwayland": ["qt6-wayland"],
            "portal": ["xdg-desktop-portal", "xdg-desktop-portal-kde", "pipewire"],
            "pipewire": ["pipewire"],
            "pkexec": ["polkit"],
        }
    if pm == "pacman":
        return {
            "python": ["python"],
            "pyside6": ["pyside6"],
            "venv": ["python"],
            "qtwayland": ["qt6-wayland"],
            "portal": ["xdg-desktop-portal", "xdg-desktop-portal-kde", "pipewire"],
            "pipewire": ["pipewire"],
            "pkexec": ["polkit"],
        }
    return {}


# ---------------------------------------------------------------------------
# Проверки
# ---------------------------------------------------------------------------

def check_python() -> Dependency:
    python = system_python()
    rc, out = _run(
        [python, "-c", "import sys; print('%d.%d' % sys.version_info[:2])"]
    )
    if rc != 0:
        return Dependency("python", "Python 3.10+", True, "missing",
                          "python3 не найден", ["python3"])
    version = out.strip()
    try:
        major, minor = (int(part) for part in version.split(".")[:2])
        ok = (major, minor) >= (3, 10)
    except ValueError:
        ok = False
    return Dependency(
        "python", "Python 3.10+", True,
        "ok" if ok else "missing",
        f"найден Python {version}" if ok else f"найден Python {version}, нужен 3.10+",
    )


def check_pyside() -> Dependency:
    python = system_python()
    code = (
        "import PySide6;"
        "from PySide6.QtWebEngineWidgets import QWebEngineView;"
        "from PySide6.QtWebEngineCore import QWebEngineDesktopMediaRequest;"
        "print(PySide6.__version__)"
    )
    rc, out = _run([python, "-c", code], timeout=25)
    if rc == 0:
        return Dependency("pyside6", "PySide6 + Qt WebEngine 6.7+", True, "ok",
                          f"PySide6 {out.strip()}")
    detail = out.strip().splitlines()[-1] if out.strip() else "не импортируется"
    return Dependency(
        "pyside6", "PySide6 + Qt WebEngine 6.7+", True, "missing",
        detail,
        hint="Нужен системный PySide6 с Qt WebEngine 6.7+ (выбор источника "
             "демонстрации экрана).",
    )


def check_venv() -> Dependency:
    python = system_python()
    rc, _ = _run([python, "-m", "ensurepip", "--version"])
    return Dependency(
        "venv", "Модуль venv / ensurepip", True,
        "ok" if rc == 0 else "missing",
        "доступен" if rc == 0 else "python3-venv не установлен",
    )


def check_portal() -> Dependency:
    rc, out = _run(["busctl", "--user", "list"], timeout=10)
    present = rc == 0 and "org.freedesktop.impl.portal.desktop.kde" in out
    if present:
        return Dependency("portal", "Портал KDE (демонстрация экрана)", is_wayland(),
                          "ok", "org.freedesktop.impl.portal.desktop.kde найден")
    required = is_wayland()
    return Dependency(
        "portal", "Портал KDE (демонстрация экрана)", required,
        "missing" if required else "warn",
        "KDE-бэкенд портала не найден" if required
        else "не нужен в сеансе X11",
        hint="Без портала в Wayland не работает демонстрация экрана."
             " После установки перезайдите в сеанс KDE.",
    )


def check_pipewire() -> Dependency:
    rc, out = _run(["systemctl", "--user", "is-active", "pipewire"], timeout=8)
    active = rc == 0 and out.strip() == "active"
    required = is_wayland()
    return Dependency(
        "pipewire", "PipeWire", required,
        "ok" if active else ("missing" if required else "warn"),
        "активен" if active else "не запущен",
        hint="Нужен для передачи видео с экрана в Wayland.",
    )


def check_qtwayland() -> Dependency:
    if not is_wayland():
        return Dependency("qtwayland", "Плагин Qt Wayland", False, "info",
                          "не требуется в сеансе X11")
    ok = _has_qt_wayland_plugin()
    return Dependency(
        "qtwayland", "Плагин Qt Wayland", True,
        "ok" if ok else "missing",
        "libqwayland найден" if ok else "плагин Qt Wayland не найден",
    )


def check_pkexec() -> Dependency:
    path = shutil.which("pkexec")
    return Dependency(
        "pkexec", "pkexec (обход VPN)", False,
        "ok" if path else "warn",
        path or "не найден",
        hint="Без pkexec переключатель «Обход VPN» не сможет добавить "
             "маршруты через графический запрос пароля.",
    )


def check_display() -> Dependency:
    gui = has_gui()
    kind = "Wayland" if is_wayland() else ("X11" if gui else "нет")
    return Dependency("display", "Графическая сессия", True,
                      "ok" if gui else "missing",
                      f"сеанс: {kind}")


def run_checks() -> list[Dependency]:
    pm = package_manager()
    deps = [
        check_display(),
        check_python(),
        check_pyside(),
        check_venv(),
        check_portal(),
        check_pipewire(),
        check_qtwayland(),
        check_pkexec(),
    ]
    mapping = packages_for(pm)
    for dep in deps:
        if dep.status in ("missing", "warn") and dep.key in mapping:
            dep.packages = list(mapping[dep.key])
    return deps


def missing_packages(deps: list[Dependency]) -> list[str]:
    packages: list[str] = []
    for dep in deps:
        if dep.required and dep.status == "missing":
            for package in dep.packages:
                if package not in packages:
                    packages.append(package)
    return packages


def summary_lines(deps: list[Dependency]) -> list[str]:
    lines = []
    for dep in deps:
        mark = {"ok": "[OK]", "missing": "[НЕТ]", "warn": "[!]", "info": "[i]"}.get(
            dep.status, "[?]"
        )
        lines.append(f"{mark:5} {dep.title}: {dep.details}")
    return lines


# ---------------------------------------------------------------------------
# Установка зависимостей
# ---------------------------------------------------------------------------

def package_command(pm: str, packages: list[str]) -> list[list[str]]:
    if pm == "dnf":
        return [["dnf", "install", "-y", *packages]]
    if pm == "apt-get":
        return [
            ["env", "DEBIAN_FRONTEND=noninteractive", "apt-get", "update"],
            ["env", "DEBIAN_FRONTEND=noninteractive", "apt-get", "install", "-y",
             *packages],
        ]
    if pm == "zypper":
        return [["zypper", "--non-interactive", "install", *packages]]
    if pm == "pacman":
        return [["pacman", "-S", "--noconfirm", "--needed", *packages]]
    return []


def install_packages(
    packages: list[str],
    log,
    progress=None,
) -> bool:
    pm = package_manager()
    if not packages:
        log("Все необходимые пакеты уже установлены.")
        return True
    if not pm:
        log("Не удалось определить пакетный менеджер (dnf/apt/zypper/pacman).")
        log("Установите пакеты вручную: " + " ".join(packages))
        return False
    commands = package_command(pm, packages)
    if not commands:
        log("Нет команды установки для этого дистрибутива.")
        return False

    if is_root():
        prefix: list[str] = []
    elif shutil.which("pkexec"):
        prefix = ["pkexec"]
    else:
        log("Не найден pkexec, а установщик запущен не от root.")
        log("Выполните вручную:")
        for command in commands:
            log("  sudo " + " ".join(shlex.quote(part) for part in command))
        return False

    total = len(commands)
    for index, command in enumerate(commands, start=1):
        full = prefix + command
        log("$ " + " ".join(shlex.quote(part) for part in full))
        try:
            process = subprocess.Popen(
                full,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                errors="replace",
                bufsize=1,
            )
        except Exception as exc:  # noqa: BLE001
            log(f"Не удалось запустить: {exc}")
            return False
        assert process.stdout is not None
        for line in process.stdout:
            log(line.rstrip())
        code = process.wait()
        if code != 0:
            log(f"Команда завершилась с кодом {code}.")
            return False
        if progress:
            progress(int(index * 100 / total), "Установка зависимостей")
    log("Системные зависимости установлены.")
    return True


# ---------------------------------------------------------------------------
# Установка приложения
# ---------------------------------------------------------------------------

def _sanitize_profile_name(name: str) -> str:
    return "".join(c for c in name if c.isalnum() or c in (" ", "-", "_")).strip()


def chathub_running(target: Path) -> bool:
    """Проверяет, запущен ли Chat Hub именно из указанного каталога."""
    marker = str(Path(target).expanduser() / "app.py")
    try:
        entries = list(Path("/proc").iterdir())
    except OSError:
        return False
    for entry in entries:
        if not entry.name.isdigit():
            continue
        try:
            raw = (entry / "cmdline").read_bytes()
        except OSError:
            continue
        args = [part.decode("utf-8", "replace") for part in raw.split(b"\0") if part]
        if len(args) < 2:
            continue
        executable = os.path.basename(args[0]).lower()
        if "python" not in executable:
            continue
        if any(argument == marker for argument in args[1:]):
            return True
    return False


def existing_profiles(target: Path) -> list[str]:
    data_dir = Path(target) / "UserData"
    try:
        return sorted(
            entry.name
            for entry in data_dir.iterdir()
            if entry.is_dir() and not entry.name.startswith(".")
        )
    except OSError:
        return []


def validate_target(target: Path) -> tuple[bool, str]:
    target = Path(target).expanduser()
    if not target.is_absolute():
        return False, "Укажите абсолютный путь."
    if target == Path("/"):
        return False, "Нельзя устанавливать приложение в корень файловой системы."
    if "\n" in str(target) or "\x00" in str(target):
        return False, "Недопустимые символы в пути."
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
    if target.exists():
        if not (target / "VERSION").exists() and not (target / "app.py").exists():
            try:
                if any(target.iterdir()):
                    return False, (
                        "Каталог не пуст и не похож на установленный Chat Hub. "
                        "Выберите другой каталог."
                    )
            except OSError:
                pass
    return True, ""


def disk_free_text(target: Path) -> str:
    try:
        probe = Path(target).expanduser()
        while not probe.exists() and probe != probe.parent:
            probe = probe.parent
        usage = shutil.disk_usage(probe)
        return f"свободно {usage.free / (1024 ** 3):.1f} ГБ из {usage.total / (1024 ** 3):.1f} ГБ"
    except OSError:
        return "не удалось определить"


def _copy_file(source: Path, destination: Path) -> None:
    if source.resolve() == destination.resolve():
        return
    temp = destination.with_name(destination.name + ".new")
    shutil.copy2(source, temp)
    os.replace(temp, destination)


def _desktop_dirs() -> tuple[Path, Path, Path]:
    data_home = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return data_home / "applications", data_home / "icons" / "hicolor" / "128x128" / "apps", Path.home() / ".local" / "bin"


def _write_desktop_entry(target: Path) -> Path:
    applications, icons, _bin = _desktop_dirs()
    applications.mkdir(parents=True, exist_ok=True)
    icons.mkdir(parents=True, exist_ok=True)
    icon_source = target / "chathub.png"
    if icon_source.exists():
        shutil.copy2(icon_source, icons / "chathub.png")
    entry = applications / "chathub.desktop"
    entry.write_text(
        "[Desktop Entry]\n"
        "Type=Application\n"
        f'Name={APP_NAME}\n'
        "Comment=Яндекс Телемост и MAX в одном окне\n"
        f'Exec="{target / "run_linux.sh"}"\n'
        f"Path={target}\n"
        "Icon=chathub\n"
        "Terminal=false\n"
        "Categories=Network;InstantMessaging;\n"
        "Keywords=chat;messenger;telemost;max;vpn;\n"
        "StartupWMClass=chathub\n"
        "StartupNotify=true\n",
        encoding="utf-8",
    )
    entry.chmod(0o755)
    return entry


def _remove_integration(target: Path) -> None:
    applications, _icons, bin_dir = _desktop_dirs()
    entry = applications / "chathub.desktop"
    try:
        if entry.exists() and str(target / "run_linux.sh") in entry.read_text(
            encoding="utf-8", errors="replace"
        ):
            entry.unlink()
    except OSError:
        pass
    launcher = bin_dir / "chathub"
    try:
        if launcher.exists() and str(target / "run_linux.sh") in launcher.read_text(
            encoding="utf-8", errors="replace"
        ):
            launcher.unlink()
    except OSError:
        pass


def _write_launcher(target: Path) -> Path:
    _applications, _icons, bin_dir = _desktop_dirs()
    bin_dir.mkdir(parents=True, exist_ok=True)
    launcher = bin_dir / "chathub"
    launcher.write_text(
        "#!/bin/sh\n"
        f'exec "{target / "run_linux.sh"}" "$@"\n',
        encoding="utf-8",
    )
    launcher.chmod(0o755)
    return launcher


def _update_desktop_caches() -> None:
    applications, icons, _bin = _desktop_dirs()
    for command in (
        ["update-desktop-database", str(applications)],
        ["gtk-update-icon-cache", "-f", "-t", str(icons.parent.parent.parent)],
        ["kbuildsycoca6", "--noincremental"],
    ):
        if shutil.which(command[0]):
            _run(command, timeout=20)


def _create_venv(target: Path, log) -> Path:
    venv = target / ".venv"
    python = venv / "bin" / "python3"
    cfg = venv / "pyvenv.cfg"
    if python.exists() and cfg.exists():
        text = cfg.read_text(encoding="utf-8", errors="replace")
        if "include-system-site-packages = true" in text:
            rc, _ = _run(
                [str(python), "-c", "import PySide6.QtWebEngineWidgets"],
                timeout=20,
            )
            if rc == 0:
                log("Используется существующая среда .venv.")
                return venv
    if venv.exists():
        log("Пересоздание .venv…")
        shutil.rmtree(venv)
    log("Создание .venv с доступом к системному PySide6…")
    result = subprocess.run(
        [system_python(), "-m", "venv", "--system-site-packages", str(venv)],
        capture_output=True,
        text=True,
        errors="replace",
    )
    if result.returncode != 0:
        raise InstallError(
            "Не удалось создать .venv. Нужен пакет python3-venv.\n"
            + (result.stderr or "").strip()
        )
    rc, out = _run(
        [str(python), "-c", "import PySide6.QtWebEngineWidgets"], timeout=25
    )
    if rc != 0:
        raise InstallError(
            ".venv не видит системный PySide6/QtWebEngine.\n"
            + out.strip()
        )
    return venv


def create_profile(target: Path, name: str, services: str) -> Path:
    safe = _sanitize_profile_name(name)
    if not safe:
        raise InstallError("Недопустимое имя профиля.")
    profile = Path(target) / "UserData" / safe
    if profile.exists():
        raise InstallError(f"Профиль «{safe}» уже существует.")
    profile.mkdir(parents=True)
    if services == "both":
        content = "yandex,max"
    elif services in ("yandex", "max"):
        content = services
    else:
        content = "yandex,max"
    (profile / "services.txt").write_text(content, encoding="utf-8")
    return profile


def perform_install(
    source: Path,
    options: InstallOptions,
    log,
    progress=None,
) -> str:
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

    old_version = ""
    try:
        old_version = (target / "VERSION").read_text(encoding="utf-8").strip()
    except OSError:
        pass
    new_version = read_version(source)

    def report(value: int, text: str) -> None:
        if progress:
            progress(value, text)

    report(5, "Проверка каталога")
    target.mkdir(parents=True, exist_ok=True)
    log(f"Каталог установки: {target}")
    if old_version and old_version != new_version:
        log(f"Обновление: {old_version} → {new_version}")
    elif old_version:
        log(f"Переустановка версии {new_version}")
    else:
        log(f"Новая установка: {new_version}")

    report(15, "Копирование файлов")
    copy_sources: dict[str, Path] = {}
    for name in ("app.py", "ui_kde.py", "updater.py", "autostart.py"):
        copy_sources[name] = app_source_dir() / name
    copy_sources["chathub.png"] = asset_path("chathub.png")
    copy_sources["VERSION"] = version_file()
    for name in (
        "install_linux.sh",
        "update_linux.sh",
        "uninstall_linux.sh",
        "start_linux.sh",
        "run_linux.sh",
        "installer_linux.py",
        "installer_gui.py",
        "installer_bootstrap.sh",
    ):
        copy_sources[name] = payload_dir() / name
    for name in ("README_INSTALL.md", "FUNCTIONALITY.md", "USER_GUIDE.md"):
        copy_sources[name] = docs_dir() / name
    copy_sources["GUIDE.md"] = guide_source_path()

    copied = 0
    for name in APP_FILES:
        src = copy_sources.get(name)
        if src is None or not src.exists():
            continue
        _copy_file(src, target / name)
        if name in EXECUTABLE_FILES:
            (target / name).chmod(0o755)
        copied += 1
    log(f"Скопировано файлов: {copied}")
    cache = target / "__pycache__"
    if cache.is_dir():
        shutil.rmtree(cache, ignore_errors=True)

    ffmpeg_src = ffmpeg_source_dir()
    if ffmpeg_src.is_dir():
        ffmpeg_dst = target / "ffmpeg"
        shutil.copytree(ffmpeg_src, ffmpeg_dst, dirs_exist_ok=True)
        log(f"Вшитые кодеки ffmpeg: {ffmpeg_dst}")

    report(35, "Виртуальное окружение")
    _create_venv(target, log)

    marker = target / ".portable"
    if options.portable:
        try:
            marker.write_text("portable", encoding="utf-8")
        except OSError:
            pass
        _remove_integration(target)
        report(75, "Портативный режим")
        log("Портативный режим: ярлыки и интеграция в систему не создаются.")
    else:
        try:
            marker.unlink()
        except OSError:
            pass
        report(75, "Ярлыки и команда запуска")
        if options.desktop_shortcut:
            entry = _write_desktop_entry(target)
            log(f"Ярлык в меню приложений: {entry}")
        if options.bin_launcher:
            launcher = _write_launcher(target)
            log(f"Команда запуска: {launcher}")
        _update_desktop_caches()

    if options.create_profile:
        report(90, "Первый профиль")
        profile = create_profile(target, options.profile_name, options.profile_services)
        log(f"Создан профиль: {profile.name}")

    report(95, "Проверка установки")
    installed_version = read_version(target)
    if installed_version != new_version:
        raise InstallError(
            f"После установки версия {installed_version}, ожидалась {new_version}."
        )
    log(f"Установлен Chat Hub {installed_version}.")

    report(100, "Готово")
    return installed_version


def launch_app(target: Path) -> bool:
    runner = Path(target) / "run_linux.sh"
    if not runner.exists():
        return False
    try:
        subprocess.Popen(
            [str(runner)],
            cwd=str(target),
            start_new_session=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return True
    except OSError:
        return False


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _print_check(deps: list[Dependency]) -> int:
    print(f"{APP_NAME} {read_version()} — проверка системы")
    print(f"Дистрибутив: {os_title()}")
    print(f"Сеанс: {session_type()}")
    print(f"Пакетный менеджер: {package_manager() or 'не найден'}")
    print("-" * 70)
    for line in summary_lines(deps):
        print(line)
    missing = missing_packages(deps)
    print("-" * 70)
    if missing:
        print("Не хватает пакетов: " + " ".join(missing))
        pm = package_manager()
        if pm:
            commands = package_command(pm, missing)
            for command in commands:
                print("  sudo " + " ".join(shlex.quote(part) for part in command))
        return 2
    print("Все обязательные компоненты на месте.")
    return 0


def _cli_log(line: str) -> None:
    print(line, flush=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="installer_linux.py",
        description="Установщик Chat Hub для Linux.",
    )
    parser.add_argument("--check", action="store_true",
                        help="только проверить систему и зависимости")
    parser.add_argument("--auto", action="store_true",
                        help="установить без графического интерфейса")
    parser.add_argument("--dir", default=str(DEFAULT_TARGET),
                        help="каталог установки")
    parser.add_argument("--install-deps", action="store_true",
                        help="установить недостающие пакеты через pkexec/sudo")
    parser.add_argument("--no-desktop", action="store_true",
                        help="не создавать ярлык в меню приложений")
    parser.add_argument("--no-launcher", action="store_true",
                        help="не создавать команду ~/.local/bin/chathub")
    parser.add_argument("--no-run", action="store_true",
                        help="не запускать приложение после установки")
    parser.add_argument("--portable", action="store_true",
                        help="портативная установка: без ярлыков и интеграции")
    parser.add_argument("--profile", default=None,
                        help="создать профиль с указанным именем")
    parser.add_argument("--services", choices=("yandex", "max", "both"),
                        default="both", help="мессенджеры для нового профиля")
    args = parser.parse_args(argv)

    deps = run_checks()
    if args.check:
        return _print_check(deps)

    if args.auto:
        missing = missing_packages(deps)
        if missing:
            if args.install_deps:
                if not install_packages(missing, _cli_log):
                    return 1
                deps = run_checks()
                missing = missing_packages(deps)
            if missing:
                print("Не хватает зависимостей: " + " ".join(missing))
                pm = package_manager()
                if pm:
                    for command in package_command(pm, missing):
                        print("  sudo " + " ".join(command))
                return 1
        try:
            version = perform_install(
                payload_dir(),
                InstallOptions(
                    target=Path(args.dir),
                    desktop_shortcut=not args.no_desktop and not args.portable,
                    bin_launcher=not args.no_launcher and not args.portable,
                    create_profile=bool(args.profile),
                    profile_name=args.profile or "Main",
                    profile_services=args.services,
                    portable=args.portable,
                ),
                _cli_log,
                lambda value, text: _cli_log(f"[{value:3d}%] {text}"),
            )
        except InstallError as exc:
            print(f"ОШИБКА: {exc}")
            return 1
        print(f"Chat Hub {version} установлен в {Path(args.dir).expanduser()}")
        if not args.no_run:
            launch_app(Path(args.dir))
        return 0

    if not has_gui():
        print("Нет графической сессии. Запустите с --auto или --check.")
        return 1
    try:
        from installer_gui import run_wizard
    except Exception as exc:  # noqa: BLE001
        print("Не удалось запустить графический установщик.")
        print(f"Причина: {exc}")
        print("Установите PySide6 или запустите: installer_linux.py --auto")
        return 1
    return run_wizard(
        payload_dir=payload_dir(),
        version=read_version(),
        deps=deps,
    )


if __name__ == "__main__":
    sys.exit(main())
