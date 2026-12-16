#!/bin/bash
# Удаление Chat Hub.
# По умолчанию профили (UserData) сохраняются.
# Для полного удаления вместе с профилями: bash uninstall_linux.sh --purge

set -u

DEFAULT_TARGET="$HOME/.local/share/ChatHub"
TARGET_DIR="${CHATHUB_HOME:-$DEFAULT_TARGET}"
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
DESKTOP_FILE="$DATA_HOME/applications/chathub.desktop"
ICON_FILE="$DATA_HOME/icons/hicolor/128x128/apps/chathub.png"
BIN_FILE="$HOME/.local/bin/chathub"
AUTOSTART_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/autostart"
AUTOSTART_FILE="$AUTOSTART_DIR/chathub.desktop"
PURGE=0

for arg in "$@"; do
    case "$arg" in
        --purge) PURGE=1 ;;
        -h|--help)
            echo "Использование: bash uninstall_linux.sh [--purge]"
            echo "  --purge  удалить также профили и все данные UserData"
            exit 0
            ;;
        *)
            echo "Неизвестный аргумент: $arg"
            exit 1
            ;;
    esac
done

is_chathub_running() {
    ps -u "$(id -u)" -o args= 2>/dev/null | awk -v target="$TARGET_DIR/app.py" '
        index($0, target) {
            split($0, parts, " ")
            if (parts[1] ~ /(^|\/)python([0-9.]+)?$/)
                found = 1
        }
        END { exit(found ? 0 : 1) }
    '
}

if is_chathub_running; then
    echo "ОШИБКА: Chat Hub запущен из $TARGET_DIR."
    echo "Закройте его через меню трея → «Выход» и повторите удаление."
    exit 1
fi

rm -f "$DESKTOP_FILE" "$ICON_FILE" "$BIN_FILE" 2>/dev/null || true
if [ -f "$AUTOSTART_FILE" ] && grep -Fq "$TARGET_DIR" "$AUTOSTART_FILE"; then
    rm -f "$AUTOSTART_FILE" 2>/dev/null || true
fi

if [ "$PURGE" -eq 1 ]; then
    if [ -d "$TARGET_DIR" ]; then
        rm -rf "$TARGET_DIR" || {
            echo "ОШИБКА: не удалось удалить $TARGET_DIR."
            exit 1
        }
    fi
    echo "Chat Hub удалён вместе с профилями и данными."
else
    if [ -d "$TARGET_DIR" ]; then
        # Удаляем код, среду и служебные файлы, но сохраняем UserData.
        rm -rf "$TARGET_DIR/.venv" "$TARGET_DIR/__pycache__" \
               "$TARGET_DIR/app.py" "$TARGET_DIR/ui_kde.py" \
               "$TARGET_DIR/updater.py" "$TARGET_DIR/autostart.py" \
               "$TARGET_DIR/chathub.png" "$TARGET_DIR/VERSION" \
               "$TARGET_DIR/install_linux.sh" "$TARGET_DIR/update_linux.sh" \
               "$TARGET_DIR/uninstall_linux.sh" "$TARGET_DIR/start_linux.sh" \
               "$TARGET_DIR/run_linux.sh" \
               "$TARGET_DIR/README_INSTALL.md" "$TARGET_DIR/FUNCTIONALITY.md" \
               "$TARGET_DIR/USER_GUIDE.md" "$TARGET_DIR/chathub.log" \
               2>/dev/null || true
        if [ -d "$TARGET_DIR/UserData" ]; then
            echo "Chat Hub удалён. Профили сохранены в:"
            echo "  $TARGET_DIR/UserData"
        else
            rmdir "$TARGET_DIR" 2>/dev/null || true
            echo "Chat Hub удалён."
        fi
    else
        echo "Chat Hub не был установлен в $TARGET_DIR."
    fi
fi

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$DATA_HOME/applications" >/dev/null 2>&1 || true
fi
if command -v kbuildsycoca6 >/dev/null 2>&1; then
    kbuildsycoca6 --noincremental >/dev/null 2>&1 || true
fi

echo "Готово."
