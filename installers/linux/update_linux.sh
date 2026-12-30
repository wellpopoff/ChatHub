#!/bin/bash
# Обновление Chat Hub из нового архива или каталога с установщиком.
# Примеры:
#   bash update_linux.sh chathub-1.3.10-linux.tar.gz
#   bash update_linux.sh /путь/к/распакованному/chathub-1.3.10-linux

set -u

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

usage() {
    echo "Использование: bash update_linux.sh <архив.tar.gz | каталог>"
    echo ""
    echo "Укажите новый архив Chat Hub или распакованный каталог,"
    echo "в котором находится install_linux.sh."
}

if [ "$#" -lt 1 ]; then
    usage
    exit 1
fi

SOURCE="$1"
TEMP_DIR=""
cleanup() {
    if [ -n "$TEMP_DIR" ] && [ -d "$TEMP_DIR" ]; then
        rm -rf "$TEMP_DIR"
    fi
}
trap cleanup EXIT INT TERM

if [ -d "$SOURCE" ]; then
    INSTALL_DIR="$SOURCE"
elif [ -f "$SOURCE" ]; then
    TEMP_DIR="$(mktemp -d)" || exit 1
    echo "Распаковка $SOURCE..."
    tar -xzf "$SOURCE" -C "$TEMP_DIR" || {
        echo "ОШИБКА: не удалось распаковать архив."
        exit 1
    }
    INSTALLER="$(find "$TEMP_DIR" -maxdepth 3 -name install_linux.sh -print -quit)"
    if [ -z "$INSTALLER" ]; then
        echo "ОШИБКА: в архиве не найден install_linux.sh."
        exit 1
    fi
    INSTALL_DIR="$(dirname "$INSTALLER")"
else
    echo "ОШИБКА: путь не найден: $SOURCE"
    usage
    exit 1
fi

if [ ! -f "$INSTALL_DIR/install_linux.sh" ]; then
    echo "ОШИБКА: в $INSTALL_DIR нет install_linux.sh."
    usage
    exit 1
fi

echo "Запуск установщика из $INSTALL_DIR..."
bash "$INSTALL_DIR/install_linux.sh"
exit $?
