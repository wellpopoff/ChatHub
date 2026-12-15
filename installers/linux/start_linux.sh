#!/bin/bash
# Прямой запуск Chat Hub из исходников или из установленного каталога.

DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR" || exit 1

if [ -f "$DIR/.portable" ]; then
    export HOME="$DIR/home"
    export XDG_CONFIG_HOME="$HOME/.config"
    export XDG_CACHE_HOME="$HOME/.cache"
    export XDG_DATA_HOME="$HOME/.local/share"
    mkdir -p "$XDG_CONFIG_HOME" "$XDG_CACHE_HOME" "$XDG_DATA_HOME" 2>/dev/null || true
fi

if [ -d "$DIR/ffmpeg" ]; then
    export LD_LIBRARY_PATH="$DIR/ffmpeg${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
fi

echo "Запуск Chat Hub (в режиме прямого соединения без VPN)..."

unset http_proxy https_proxy all_proxy HTTP_PROXY HTTPS_PROXY ALL_PROXY

export QT_QPA_PLATFORM="wayland;xcb"

if [ -f "$DIR/app.py" ]; then
    APP="$DIR/app.py"
    VENV="$DIR/.venv/bin/python3"
else
    APP="$DIR/../../src/app.py"
    VENV="$DIR/../../.venv/bin/python3"
fi

if [ -x "$VENV" ] && "$VENV" -c 'import PySide6.QtWebEngineWidgets' >/dev/null 2>&1; then
    PYTHON="$VENV"
    echo "Используется автономная среда .venv (системный PySide6)"
elif python3 -c 'import PySide6.QtWebEngineWidgets' >/dev/null 2>&1; then
    PYTHON="python3"
    echo "Используется системный python3"
else
    echo "Ошибка: не найден PySide6 с QtWebEngine."
    echo "  Fedora:         sudo dnf install python3-pyside6"
    echo "  Kubuntu/Ubuntu: sudo apt install python3-pyside6.qtwidgets python3-pyside6.qtwebenginewidgets"
    echo "Затем повторите установку: bash install_linux.sh"
    exit 1
fi

nohup "$PYTHON" "$APP" > "$DIR/chathub.log" 2>&1 &

echo "Лог запуска записывается в файл $DIR/chathub.log"
