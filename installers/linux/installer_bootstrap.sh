#!/bin/bash
# Минимальная подготовка графического установщика: нужен только PySide6
# с Qt Widgets. Qt WebEngine, портал и PipeWire проверяет уже сам мастер.
set -u

PAYLOAD_DIR="$(cd "$(dirname "$0")" && pwd)"

if python3 -c 'import PySide6.QtWidgets' >/dev/null 2>&1; then
    exit 0
fi

echo "Для графического установщика нужен PySide6 (Qt Widgets)."
echo "Проверка пакетного менеджера…"

PM=""
PKGS=()
if command -v dnf >/dev/null 2>&1; then
    PM="dnf"
    PKGS=(python3-pyside6)
elif command -v apt-get >/dev/null 2>&1; then
    PM="apt-get"
    PKGS=(python3-pyside6.qtwidgets)
elif command -v zypper >/dev/null 2>&1; then
    PM="zypper"
    PKGS=(python3-pyside6)
elif command -v pacman >/dev/null 2>&1; then
    PM="pacman"
    PKGS=(pyside6)
fi

if [ -z "$PM" ]; then
    echo "ОШИБКА: не удалось определить пакетный менеджер." >&2
    echo "Установите PySide6 вручную и запустите установщик снова." >&2
    exit 1
fi

run_root() {
    if [ "$(id -u)" -eq 0 ]; then
        "$@"
    elif command -v pkexec >/dev/null 2>&1; then
        pkexec "$@"
    else
        return 127
    fi
}

case "$PM" in
    dnf)
        run_root dnf install -y "${PKGS[@]}" || rc=$?
        ;;
    apt-get)
        run_root env DEBIAN_FRONTEND=noninteractive apt-get update || true
        run_root env DEBIAN_FRONTEND=noninteractive apt-get install -y "${PKGS[@]}" || rc=$?
        ;;
    zypper)
        run_root zypper --non-interactive install "${PKGS[@]}" || rc=$?
        ;;
    pacman)
        run_root pacman -S --noconfirm --needed "${PKGS[@]}" || rc=$?
        ;;
esac

if [ "${rc:-0}" -eq 127 ]; then
    echo "ОШИБКА: нет pkexec и установщик запущен не от root." >&2
    echo "Установите PySide6 вручную:" >&2
    case "$PM" in
        dnf) echo "  sudo dnf install -y python3-pyside6" >&2 ;;
        apt-get) echo "  sudo apt install -y python3-pyside6.qtwidgets" >&2 ;;
        zypper) echo "  sudo zypper install python3-pyside6" >&2 ;;
        pacman) echo "  sudo pacman -S pyside6" >&2 ;;
    esac
    exit 1
fi

if ! python3 -c 'import PySide6.QtWidgets' >/dev/null 2>&1; then
    echo "ОШИБКА: PySide6 всё ещё не импортируется." >&2
    echo "Установите его вручную и повторите запуск." >&2
    exit 1
fi

exit 0
