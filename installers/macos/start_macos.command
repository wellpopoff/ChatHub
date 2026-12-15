#!/bin/bash
# Прямой запуск Chat Hub на macOS (из исходников или из плоского каталога).
DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR" || exit 1

if [ -f "$DIR/app.py" ]; then
    APP="$DIR/app.py"
else
    APP="$DIR/../../src/app.py"
fi

if [ -x "$DIR/.venv-macos/bin/python3" ]; then
    exec "$DIR/.venv-macos/bin/python3" "$APP" "$@"
elif [ -x "$DIR/../../.venv-macos/bin/python3" ]; then
    exec "$DIR/../../.venv-macos/bin/python3" "$APP" "$@"
elif [ -x "$DIR/.venv/bin/python3" ]; then
    exec "$DIR/.venv/bin/python3" "$APP" "$@"
else
    exec python3 "$APP" "$@"
fi
