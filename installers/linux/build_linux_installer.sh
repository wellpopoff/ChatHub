#!/bin/bash
# Сборка самодостаточного установщика dist/chathub-<версия>-linux-installer.run.
# Запуск: bash installers/linux/build_linux_installer.sh
set -eu

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
cd "$ROOT"

VERSION="$(cat VERSION 2>/dev/null || echo unknown)"
PACKAGE_NAME="chathub-${VERSION}-linux"
BUILD_DIR="$ROOT/build/installer-payload"
STAGE_DIR="$BUILD_DIR/$PACKAGE_NAME"
DIST_DIR="$ROOT/dist"
PAYLOAD="$BUILD_DIR/$PACKAGE_NAME.tar.gz"
RUN_FILE="$DIST_DIR/${PACKAGE_NAME}-installer.run"
SRC="$ROOT/src"
ASSETS="$ROOT/assets"
DOCS="$ROOT/docs"

REQUIRED=(
    "$SRC/app.py"
    "$SRC/ui_kde.py"
    "$SRC/updater.py"
    "$SRC/autostart.py"
    "$ASSETS/chathub.png"
    "$ROOT/VERSION"
    "$SCRIPT_DIR/install_linux.sh"
    "$SCRIPT_DIR/update_linux.sh"
    "$SCRIPT_DIR/uninstall_linux.sh"
    "$SCRIPT_DIR/start_linux.sh"
    "$SCRIPT_DIR/run_linux.sh"
    "$SCRIPT_DIR/installer_linux.py"
    "$SCRIPT_DIR/installer_gui.py"
    "$SCRIPT_DIR/installer_bootstrap.sh"
)
for file in "${REQUIRED[@]}"; do
    [ -f "$file" ] || {
        echo "ОШИБКА: не найден $file"
        exit 1
    }
done

rm -rf "$STAGE_DIR"
mkdir -p "$STAGE_DIR" "$DIST_DIR"
cp "$SRC/app.py" "$SRC/ui_kde.py" "$SRC/updater.py" "$SRC/autostart.py" "$STAGE_DIR/"
cp "$ASSETS/chathub.png" "$STAGE_DIR/"
cp "$ROOT/VERSION" "$STAGE_DIR/"
for name in install_linux.sh update_linux.sh uninstall_linux.sh \
            start_linux.sh run_linux.sh installer_bootstrap.sh \
            installer_linux.py installer_gui.py; do
    cp "$SCRIPT_DIR/$name" "$STAGE_DIR/$name"
done
for name in README_INSTALL.md FUNCTIONALITY.md USER_GUIDE.md; do
    [ -f "$DOCS/$name" ] && cp "$DOCS/$name" "$STAGE_DIR/$name"
done
if [ -f "$DOCS/guides/LINUX.md" ]; then
    cp "$DOCS/guides/LINUX.md" "$STAGE_DIR/GUIDE.md"
else
    echo "ОШИБКА: не найден docs/guides/LINUX.md"
    exit 1
fi
if [ -d "$SCRIPT_DIR/ffmpeg" ]; then
    cp -a "$SCRIPT_DIR/ffmpeg" "$STAGE_DIR/ffmpeg"
else
    echo "ОШИБКА: не найден installers/linux/ffmpeg (вшитые кодеки)"
    exit 1
fi
chmod +x "$STAGE_DIR"/*.sh "$STAGE_DIR/installer_linux.py"
tar -czf "$PAYLOAD" -C "$BUILD_DIR" "$PACKAGE_NAME"

cat > "$RUN_FILE" <<RUN_HEADER
#!/bin/bash
# Chat Hub $VERSION — самодостаточный установщик для Linux.
# Запуск:  bash chathub-$VERSION-linux-installer.run
# Текстовый режим:  bash chathub-$VERSION-linux-installer.run --text
set -u

VERSION="$VERSION"
PACKAGE_NAME="$PACKAGE_NAME"

case "\${1:-}" in
    -h|--help)
        cat <<HELP
Chat Hub $VERSION — установщик для Linux

Использование:
  bash chathub-$VERSION-linux-installer.run            графический мастер (Qt)
  bash chathub-$VERSION-linux-installer.run --text     текстовый установщик
  bash chathub-$VERSION-linux-installer.run --check    только проверить систему
  bash chathub-$VERSION-linux-installer.run --auto --dir ~/.local/share/ChatHub
                                                        установить без вопросов
  bash chathub-$VERSION-linux-installer.run --auto --portable --dir ~/ChatHub
                                                        портативная установка

Графический мастер позволяет выбрать режим (интеграция в систему или
портативная версия), каталог, проверить и установить зависимости,
обновить или установить приложение и создать первый профиль.
HELP
        exit 0
        ;;
esac

TMP_DIR="\$(mktemp -d "\${TMPDIR:-/tmp}/chathub-installer.XXXXXX")" || exit 1
cleanup() { rm -rf "\$TMP_DIR"; }
trap cleanup EXIT INT TERM

ARCHIVE_LINE="\$(awk '/^__CHATHUB_PAYLOAD_BELOW__\$/ {print NR + 1; exit 0}' "\$0")"
if [ -z "\$ARCHIVE_LINE" ]; then
    echo "ОШИБКА: установщик повреждён (не найден архив)." >&2
    exit 1
fi

echo "Распаковка Chat Hub $VERSION…"
tail -n +"\$ARCHIVE_LINE" "\$0" | tar -xzf - -C "\$TMP_DIR" || {
    echo "ОШИБКА: не удалось распаковать архив установщика." >&2
    exit 1
}
PAYLOAD="\$TMP_DIR/\$PACKAGE_NAME"
if [ ! -d "\$PAYLOAD" ]; then
    echo "ОШИБКА: в архиве нет каталога \$PACKAGE_NAME." >&2
    exit 1
fi

if [ "\${1:-}" = "--text" ]; then
    shift
    exec bash "\$PAYLOAD/install_linux.sh" "\$@"
fi

if [ -z "\${DISPLAY:-}\${WAYLAND_DISPLAY:-}" ]; then
    echo "Графическая сессия не обнаружена — запускаю текстовый установщик."
    exec bash "\$PAYLOAD/install_linux.sh" "\$@"
fi

if ! command -v python3 >/dev/null 2>&1; then
    echo "ОШИБКА: не найден python3. Установите Python 3.10+ и повторите запуск." >&2
    exit 1
fi

if ! python3 -c 'import PySide6.QtWidgets' >/dev/null 2>&1; then
    echo "Подготовка графического установщика (PySide6)…"
    if ! bash "\$PAYLOAD/installer_bootstrap.sh"; then
        echo "" >&2
        echo "Не удалось подготовить графический установщик." >&2
        echo "Можно запустить текстовый режим: \$0 --text" >&2
        exit 1
    fi
fi

exec python3 "\$PAYLOAD/installer_linux.py" "\$@"
exit 0
__CHATHUB_PAYLOAD_BELOW__
RUN_HEADER

cat "$PAYLOAD" >> "$RUN_FILE"
chmod +x "$RUN_FILE"
(cd "$DIST_DIR" && sha256sum "$(basename "$RUN_FILE")" > "$(basename "$RUN_FILE").sha256")

echo ""
echo "Установщик готов:"
echo "  $RUN_FILE"
echo "  $RUN_FILE.sha256"
echo ""
ls -lh "$RUN_FILE" "$RUN_FILE.sha256"
