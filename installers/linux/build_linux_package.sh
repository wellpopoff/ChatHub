#!/bin/bash
# Сборка tar.gz для установки/обновления Chat Hub на Linux.
# Запуск: bash installers/linux/build_linux_package.sh
# Результат: dist/chathub-<версия>-linux.tar.gz (+ .run).
set -eu

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
cd "$ROOT"

VERSION="$(cat VERSION 2>/dev/null || echo unknown)"
PACKAGE_NAME="chathub-${VERSION}-linux"
BUILD_DIR="$ROOT/build/linux"
STAGE_DIR="$BUILD_DIR/$PACKAGE_NAME"
DIST_DIR="$ROOT/dist"
ARCHIVE="$DIST_DIR/$PACKAGE_NAME.tar.gz"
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

chmod +x "$SCRIPT_DIR"/*.sh "$SCRIPT_DIR/installer_linux.py"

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
tar -czf "$ARCHIVE" -C "$BUILD_DIR" "$PACKAGE_NAME"
(cd "$DIST_DIR" && sha256sum "$(basename "$ARCHIVE")" > "$(basename "$ARCHIVE").sha256")

echo ""
echo "Пакет готов:"
echo "  $ARCHIVE"
echo "  $ARCHIVE.sha256"
echo ""
echo "Установка:"
echo "  tar -xzf $PACKAGE_NAME.tar.gz"
echo "  cd $PACKAGE_NAME"
echo "  bash install_linux.sh"
echo ""
ls -lh "$ARCHIVE" "$ARCHIVE.sha256"

if [ -x "$SCRIPT_DIR/build_linux_installer.sh" ]; then
    echo ""
    echo "Сборка self-extracting установщика…"
    bash "$SCRIPT_DIR/build_linux_installer.sh"
fi
