#!/bin/sh
# Запуск установленного Chat Hub с записью диагностики в chathub.log.
DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR" || exit 1

# Вшитые кодеки ffmpeg (H.264/HEVC/AAC и др.) — не зависим от системы.
if [ -d "$DIR/ffmpeg" ]; then
    export LD_LIBRARY_PATH="$DIR/ffmpeg${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
fi

# Портативная версия: все кэши/конфиги Chromium и Qt — внутри папки.
if [ -f "$DIR/.portable" ]; then
    export HOME="$DIR/home"
    export XDG_CONFIG_HOME="$HOME/.config"
    export XDG_CACHE_HOME="$HOME/.cache"
    export XDG_DATA_HOME="$HOME/.local/share"
    mkdir -p "$XDG_CONFIG_HOME" "$XDG_CACHE_HOME" "$XDG_DATA_HOME" 2>/dev/null || true
fi

if [ -f "$DIR/app.py" ]; then
    APP="$DIR/app.py"
else
    APP="$DIR/../../src/app.py"
fi

if [ -x "$DIR/.venv/bin/python3" ]; then
    PYTHON="$DIR/.venv/bin/python3"
elif [ -x "$DIR/../../.venv/bin/python3" ]; then
    PYTHON="$DIR/../../.venv/bin/python3"
else
    PYTHON="python3"
fi

exec "$PYTHON" "$APP" "$@" >> "$DIR/chathub.log" 2>&1
