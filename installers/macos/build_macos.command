#!/bin/bash

# Chat Hub — сборка macOS-приложения для Apple Silicon.
# Запуск:
#   chmod +x installers/macos/build_macos.command
#   ./installers/macos/build_macos.command
# или:
#   bash installers/macos/build_macos.command

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
SRC="$ROOT/src"
ASSETS="$ROOT/assets"
DOCS="$ROOT/docs"
# Окружение сборки по умолчанию лежит в проекте. Если проект находится в
# облачной синхронизации (Yandex Disk, Dropbox, iCloud), её лучше вынести
# наружу через CHATHUB_MACOS_VENV: синхронизация может портить symlink-раскладку
# .framework внутри site-packages.
VENV="${CHATHUB_MACOS_VENV:-$ROOT/.venv-macos}"
cd "$ROOT" || exit 1

LOG="$ROOT/build_macos.log"
exec > >(tee "$LOG") 2>&1

# Сборка идёт в локальном временном каталоге вне папки проекта. Это защищает
# symlink-раскладку .framework от облачной синхронизации (Yandex Disk и т.п.),
# которая может подменить symlink-каталоги на пустые папки и сломать подпись.
STAGE_ROOT="$(mktemp -d "${TMPDIR:-/private/tmp}/chathub-macos-build.XXXXXX")" \
    || { echo "ОШИБКА: не удалось создать временный каталог сборки."; exit 1; }
STAGE_DIST="$STAGE_ROOT/dist"
mkdir -p "$STAGE_DIST"

# Удаляет дерево, даже если внутри есть каталоги только для чтения
# (после сборки Versions фреймворка QtWebEngine делается read-only).
remove_tree() {
    [ -e "$1" ] || return 0
    chmod -R u+w "$1" 2>/dev/null || true
    rm -rf "$1"
}

cleanup_stage() {
    if [ -n "$STAGE_ROOT" ] && [ -d "$STAGE_ROOT" ]; then
        chmod -R u+w "$STAGE_ROOT" 2>/dev/null || true
        rm -rf "$STAGE_ROOT"
    fi
}
trap cleanup_stage EXIT

fail() {
    echo ""
    echo "ОШИБКА: $*"
    echo ""
    read -r -p "Нажмите Enter, чтобы закрыть..." _ || true
    exit 1
}

echo "=============================================="
echo " Chat Hub — сборка macOS (Apple Silicon)"
echo "=============================================="
echo "Проект: $ROOT"
echo "Лог:    $LOG"
echo "Стадия: $STAGE_ROOT"
echo "Венв:   $VENV"
echo ""

[ "$(uname -s)" = "Darwin" ] || fail "этот скрипт нужно запускать на macOS."
[ "$(id -u)" -ne 0 ] || fail "не запускайте сборку через sudo/root."
[ -f "$SRC/app.py" ] || fail "не найден src/app.py."
[ -f "$SRC/ui_kde.py" ] || fail "не найден src/ui_kde.py."
[ -f "$SRC/ui_desktop.py" ] || fail "не найден src/ui_desktop.py."
[ -f "$SRC/autostart.py" ] || fail "не найден src/autostart.py."
[ -f "$SRC/updater.py" ] || fail "не найден src/updater.py."
[ -f "$ROOT/VERSION" ] || fail "не найден VERSION."
[ -f "$SCRIPT_DIR/chathub.spec" ] || fail "не найден installers/macos/chathub.spec."
[ -f "$ASSETS/chathub.png" ] || fail "не найден assets/chathub.png (иконка)."

echo "macOS: $(sw_vers -productVersion)"
echo "Архитектура: $(uname -m)"
if [ "$(uname -m)" != "arm64" ]; then
    fail "нужна сборка на Apple Silicon (arm64). Сейчас: $(uname -m)."
fi

# Подпись: локальный самоподписанный сертификат даёт стабильный code identity,
# поэтому разрешения macOS (TCC: микрофон, камера, запись экрана) переживают
# пересборки. Без сертификата — ad-hoc, как раньше.
SIGN_IDENTITY="${CHATHUB_SIGN_IDENTITY:-ChatHub Local Signing}"
if security find-identity -v -p codesigning 2>/dev/null | grep -Fq "\"$SIGN_IDENTITY\""; then
    SIGN_MODE="$SIGN_IDENTITY"
else
    SIGN_MODE="ad-hoc"
fi
echo "Подпись: $SIGN_MODE"

if ! xcode-select -p >/dev/null 2>&1; then
    echo "Xcode Command Line Tools не найдены. Запускаю установку..."
    xcode-select --install >/dev/null 2>&1 || true
    echo "Подтвердите установку в системном окне. Ожидание до 4 минут..."
    for _ in $(seq 1 120); do
        if xcode-select -p >/dev/null 2>&1; then
            break
        fi
        sleep 2
    done
    xcode-select -p >/dev/null 2>&1 \
        || fail "Xcode Command Line Tools не установлены. Выполните: xcode-select --install"
fi

# --- Python: ищем arm64 Python 3.10+, иначе ставим приватный через uv ---
PYTHON_BIN=""

find_system_python() {
    for candidate in python3.13 python3.12 python3.11 python3.10 python3; do
        if command -v "$candidate" >/dev/null 2>&1; then
            if "$candidate" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)' >/dev/null 2>&1; then
                local arch
                arch="$("$candidate" -c 'import platform; print(platform.machine())' 2>/dev/null || true)"
                if [ "$arch" = "arm64" ]; then
                    PYTHON_BIN="$(command -v "$candidate")"
                    return 0
                fi
            fi
        fi
    done
    return 1
}

ensure_uv() {
    if command -v uv >/dev/null 2>&1; then
        return 0
    fi
    echo "uv не найден — устанавливаю uv (без sudo)..."
    command -v curl >/dev/null 2>&1 || return 1
    curl -LsSf https://astral.sh/uv/install.sh | sh || return 1
    export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
    command -v uv >/dev/null 2>&1
}

install_python_via_uv() {
    ensure_uv || return 1
    echo "Установка Python 3.12 через uv..."
    uv python install 3.12 || return 1
    PYTHON_BIN="$(uv python find 3.12 2>/dev/null || true)"
    [ -n "$PYTHON_BIN" ] && [ -x "$PYTHON_BIN" ] || return 1
    local arch
    arch="$("$PYTHON_BIN" -c 'import platform; print(platform.machine())' 2>/dev/null || true)"
    [ "$arch" = "arm64" ] || return 1
    return 0
}

install_python_via_brew() {
    command -v brew >/dev/null 2>&1 || return 1
    echo "Пробую установить Python через Homebrew..."
    brew install python@3.12 || return 1
    local prefix
    prefix="$(brew --prefix python@3.12 2>/dev/null || true)"
    if [ -n "$prefix" ] && [ -x "$prefix/bin/python3.12" ]; then
        PYTHON_BIN="$prefix/bin/python3.12"
        return 0
    fi
    PYTHON_BIN="$(command -v python3.12 2>/dev/null || true)"
    [ -n "$PYTHON_BIN" ] && [ -x "$PYTHON_BIN" ]
}

install_python_via_pkg() {
    local pkg_url="https://www.python.org/ftp/python/3.12.10/python-3.12.10-macos11.pkg"
    local pkg="/tmp/python-3.12.10-macos11.pkg"
    echo "Скачивание Python 3.12 с python.org..."
    command -v curl >/dev/null 2>&1 || return 1
    curl -L "$pkg_url" -o "$pkg" || return 1
    pkgutil --check-signature "$pkg" >/dev/null 2>&1 || return 1
    echo "Установка Python 3.12 (потребуется пароль администратора)..."
    sudo installer -pkg "$pkg" -target / || return 1
    PYTHON_BIN="/Library/Frameworks/Python.framework/Versions/3.12/bin/python3.12"
    [ -x "$PYTHON_BIN" ]
}

if find_system_python; then
    echo "Использую Python: $PYTHON_BIN"
elif install_python_via_uv; then
    echo "Использую Python: $PYTHON_BIN"
elif install_python_via_brew; then
    echo "Использую Python: $PYTHON_BIN"
elif install_python_via_pkg; then
    echo "Использую Python: $PYTHON_BIN"
else
    fail "Не удалось автоматически установить Python 3.10+ arm64. Установите Python 3.12 с python.org и запустите снова."
fi

"$PYTHON_BIN" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)' >/dev/null 2>&1 \
    || fail "выбранный Python не подходит (нужен 3.10+)."
PY_ARCH="$("$PYTHON_BIN" -c 'import platform; print(platform.machine())' 2>/dev/null || true)"
[ "$PY_ARCH" = "arm64" ] || fail "Python имеет архитектуру '$PY_ARCH', нужна arm64."

if [ -d "$VENV" ] && [ ! -x "$VENV/bin/python3" ]; then
    echo "Пересоздаю .venv-macos (нет исполняемого python3)..."
    remove_tree "$VENV"
fi
if [ -x "$VENV/bin/python3" ]; then
    if ! "$VENV/bin/python3" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)' >/dev/null 2>&1; then
        echo "Пересоздаю .venv-macos (старая версия Python)..."
        remove_tree "$VENV"
    else
        VENV_ARCH="$("$VENV/bin/python3" -c 'import platform; print(platform.machine())' 2>/dev/null || true)"
        if [ "$VENV_ARCH" != "arm64" ]; then
            echo "Пересоздаю .venv-macos (архитектура $VENV_ARCH, нужна arm64)..."
            remove_tree "$VENV"
        elif ! "$VENV/bin/python3" - <<'PY' >/dev/null 2>&1
import importlib.metadata as metadata
want = {
    "PyQt6": "6.7.1",
    "PyQt6-Qt6": "6.7.2",
    "PyQt6-WebEngine": "6.7.0",
    "PyQt6-WebEngine-Qt6": "6.7.2",
}
try:
    raise SystemExit(0 if all(metadata.version(k) == v for k, v in want.items()) else 1)
except Exception:
    raise SystemExit(1)
PY
        then
            echo "Пересоздаю .venv-macos (нужен стек PyQt6 6.7.1 / Qt 6.7.2)..."
            remove_tree "$VENV"
        fi
    fi
fi

if [ ! -x "$VENV/bin/python3" ]; then
    echo "Создание $VENV..."
    if command -v uv >/dev/null 2>&1; then
        if ! uv venv --seed --python "$PYTHON_BIN" "$VENV"; then
            rm -rf "$VENV"
            "$PYTHON_BIN" -m venv "$VENV" || fail "не удалось создать виртуальное окружение."
        fi
    else
        "$PYTHON_BIN" -m venv "$VENV" || fail "не удалось создать виртуальное окружение."
    fi
fi

PYQT_PACKAGES=(
    "PyQt6==6.7.1"
    "PyQt6-Qt6==6.7.2"
    "PyQt6-WebEngine==6.7.0"
    "PyQt6-WebEngine-Qt6==6.7.2"
    "pyinstaller>=6"
)

echo "Установка зависимостей (PyQt6 6.7.1 / Qt 6.7.2)..."
if command -v uv >/dev/null 2>&1; then
    uv pip install --python "$VENV/bin/python3" --upgrade pip || fail "не удалось обновить pip."
    uv pip install --python "$VENV/bin/python3" "${PYQT_PACKAGES[@]}" \
        || fail "не удалось установить PyQt6/PyInstaller."
else
    "$VENV/bin/python3" -m pip install --upgrade pip || fail "не удалось обновить pip."
    "$VENV/bin/python3" -m pip install "${PYQT_PACKAGES[@]}" \
        || fail "не удалось установить PyQt6/PyInstaller."
fi
"$VENV/bin/python3" -c 'import PyQt6.QtWebEngineWidgets, PyInstaller' \
    || fail "PyQt6/PyInstaller установлены, но не импортируются."
"$VENV/bin/python3" -c 'import PyQt6.QtWebEngineWidgets, PyInstaller; from PyQt6.QtCore import qVersion, PYQT_VERSION_STR; print("Qt", qVersion(), "PyQt", PYQT_VERSION_STR); raise SystemExit(0 if qVersion() == "6.7.2" and PYQT_VERSION_STR == "6.7.1" else 3)' \
    || fail "нужен PyQt6 6.7.1 / Qt 6.7.2 (удалите .venv-macos и повторите)."
PYINSTALLER_VERSION="$("$VENV/bin/pyinstaller" --version 2>/dev/null || echo "unknown")"
echo "PyInstaller: $PYINSTALLER_VERSION"
case "$PYINSTALLER_VERSION" in
    5.*|4.*|3.*|unknown)
        fail "нужен PyInstaller 6 или новее. Удалите .venv-macos и запустите сборку снова."
        ;;
esac

echo "Генерация chathub.icns..."
ICONSET="$ROOT/build/chathub.iconset"
ICNS="$ROOT/build/chathub.icns"
rm -rf "$ICONSET"
mkdir -p "$ICONSET"
for size in 16 32 128 256 512; do
    sips -z "$size" "$size" "$ASSETS/chathub.png" \
        --out "$ICONSET/icon_${size}x${size}.png" >/dev/null \
        || fail "sips: не удалось создать иконку ${size}x${size}."
    sips -z "$((size * 2))" "$((size * 2))" "$ASSETS/chathub.png" \
        --out "$ICONSET/icon_${size}x${size}@2x.png" >/dev/null \
        || fail "sips: не удалось создать иконку ${size}x${size}@2x."
done
iconutil -c icns "$ICONSET" -o "$ICNS" || fail "iconutil: не удалось собрать .icns."

echo "Подготовка руководства..."
mkdir -p "$ROOT/build"
if [ ! -f "$DOCS/guides/MACOS.md" ]; then
    fail "не найден docs/guides/MACOS.md."
fi
cp "$DOCS/guides/MACOS.md" "$ROOT/build/GUIDE.md"

echo "Применение патча кодеков H.264/AAC (Qt 6.7.2)..."
CODEC_ARCHIVE="$SCRIPT_DIR/codecs/qt672-macos-codecs.tar.xz"
[ -f "$CODEC_ARCHIVE" ] || fail "не найден кодек-патч $CODEC_ARCHIVE."
CODEC_SHA_EXPECTED="14671a9cc9e8f168f99fd63b2d54d5bc6c9ec28f2c03adca38103df15b7a7882"
CODEC_SHA="$(shasum -a 256 "$CODEC_ARCHIVE" | awk '{print $1}')"
[ "$CODEC_SHA" = "$CODEC_SHA_EXPECTED" ] \
    || fail "контрольная сумма кодек-патча не совпала ($CODEC_SHA). Пересоберите архив из Qt 6.7.2 Fsu0413."

PYQT_QT6="$("$VENV/bin/python3" -c 'import PyQt6, pathlib; print(pathlib.Path(PyQt6.__file__).resolve().parent / "Qt6")')"
[ -d "$PYQT_QT6/lib" ] || fail "не найден $PYQT_QT6/lib"

CODEC_TMP="$ROOT/build/qt672-codecs"
remove_tree "$CODEC_TMP"
mkdir -p "$CODEC_TMP"
tar -xf "$CODEC_ARCHIVE" -C "$CODEC_TMP" \
    || fail "не удалось распаковать кодек-патч."

for fw in QtWebEngineCore QtWebEngineWidgets QtWebEngineQuick QtWebEngineQuickDelegatesQml; do
    fw_src="$CODEC_TMP/qt6/lib/$fw.framework"
    [ -d "$fw_src" ] || continue
    fw_dst="$PYQT_QT6/lib/$fw.framework"
    remove_tree "$fw_dst"
    ditto "$fw_src" "$fw_dst" \
        || fail "не удалось заменить $fw.framework."
    echo "Кодек-патч: заменён $fw.framework"
done

CORE_FW="$PYQT_QT6/lib/QtWebEngineCore.framework"
[ -e "$CORE_FW/Helpers/QtWebEngineProcess.app/Contents/MacOS/QtWebEngineProcess" ] \
    || fail "битая раскладка QtWebEngineCore.framework после кодек-патча: нет Helpers/QtWebEngineProcess."
# На случай смешанного колеса: пустой Versions/Resources ломает сборку PyInstaller.
if [ -d "$CORE_FW/Versions/Resources" ] && [ ! -e "$CORE_FW/Versions/Resources/QtWebEngineCore" ] && [ ! -d "$CORE_FW/Versions/Resources/Helpers" ]; then
    remove_tree "$CORE_FW/Versions/Resources"
fi
xattr -cr "$PYQT_QT6/lib/QtWebEngineCore.framework" 2>/dev/null || true

# Ранняя проверка кодеков в окружении сборки.
remove_tree "$ROOT/build/codec-check-data"
CHATHUB_DATA_DIR="$ROOT/build/codec-check-data" \
    "$VENV/bin/python3" "$ROOT/src/app.py" --codec-check \
    > "$ROOT/build/codec-check-pre.txt" 2>&1 || true
cat "$ROOT/build/codec-check-pre.txt"
grep -q '"h264_aac":"probably"' "$ROOT/build/codec-check-pre.txt" \
    || fail "кодеки H.264/AAC не работают в .venv-macos (см. build/codec-check-pre.txt)."

echo "Сборка приложения через PyInstaller..."
remove_tree "$ROOT/dist/Chat Hub.app"
remove_tree "$ROOT/dist/Chat Hub"
remove_tree "$ROOT/dist/Chat Hub Setup.app"
remove_tree "$ROOT/dist/Chat Hub Setup"
# Qt 6.14 из PyPI содержит пустой Versions/Resources в QtWebEngineCore.framework.
# PyInstaller выбирает его как «версию» и собирает битую раскладку (Helpers
# и Resources оказываются не там, симлинки ведут в никуда). Убираем пустышку.
find "$VENV/lib" -type d -path "*/site-packages/PyQt6/Qt6/lib/QtWebEngineCore.framework" 2>/dev/null \
| while IFS= read -r fw; do
    [ -n "$fw" ] || continue
    bogus="$fw/Versions/Resources"
    if [ -d "$bogus" ] && [ ! -e "$bogus/QtWebEngineCore" ] && [ ! -d "$bogus/Helpers" ]; then
        echo "Исправление QtWebEngineCore.framework: удаляю $bogus"
        rm -rf "$bogus"
    fi
done

"$VENV/bin/pyinstaller" --clean --noconfirm \
    --distpath "$STAGE_DIST" --workpath "$STAGE_ROOT/work-pyinstaller" \
    "$SCRIPT_DIR/chathub.spec" \
    || fail "PyInstaller завершился с ошибкой."

APP_PATH="$STAGE_DIST/Chat Hub.app"
[ -d "$APP_PATH" ] || fail "не создан $APP_PATH."
[ -x "$APP_PATH/Contents/MacOS/Chat Hub" ] || fail "в .app нет исполняемого файла."

echo "Подпись приложения ($SIGN_MODE)..."
QTWEB_CORE="$APP_PATH/Contents/Frameworks/PyQt6/Qt6/lib/QtWebEngineCore.framework"
if [ ! -e "$QTWEB_CORE/Helpers/QtWebEngineProcess.app/Contents/MacOS/QtWebEngineProcess" ]; then
    fail "битая раскладка QtWebEngineCore.framework: нет Helpers/QtWebEngineProcess."
fi
if [ "$SIGN_MODE" = "ad-hoc" ]; then
    codesign --force --deep --sign - "$APP_PATH" >/dev/null 2>&1 \
        || echo "Предупреждение: ad-hoc подпись не удалась; приложение всё равно можно запустить."
else
    codesign --force --deep --sign "$SIGN_MODE" "$APP_PATH" \
        || fail "не удалось подписать Chat Hub.app сертификатом «$SIGN_MODE»."
fi
codesign --verify --deep --strict "$APP_PATH" \
    || fail "подпись Chat Hub.app не проходит проверку (WebEngine может не работать)."
# QtWebEngine при запуске создаёт Versions/Resources внутри фреймворка и тем
# самым ломает подпись. Запрещаем запись в Versions, чтобы TCC-разрешения
# (микрофон/камера/экран) оставались привязаны к валидной подписи.
chmod 555 "$QTWEB_CORE/Versions" 2>/dev/null || true
xattr -cr "$APP_PATH" 2>/dev/null || true

# --- Qt-установщик Chat Hub Setup.app (мастер интеграция/portable) ---
SETUP_PATH="$STAGE_DIST/Chat Hub Setup.app"
if [ -f "$SCRIPT_DIR/setup.spec" ]; then
    echo "Сборка установщика Chat Hub Setup.app..."
    "$VENV/bin/pyinstaller" --clean --noconfirm \
        --distpath "$STAGE_DIST" --workpath "$STAGE_ROOT/work-pyinstaller-setup" \
        "$SCRIPT_DIR/setup.spec" \
        || fail "PyInstaller не собрал Chat Hub Setup.app."

    [ -d "$SETUP_PATH" ] || fail "не создан $SETUP_PATH."
    echo "Встраивание Chat Hub.app в установщик (payload.zip)..."
    rm -rf "$SETUP_PATH/Contents/Resources/payload"
    rm -f "$SETUP_PATH/Contents/Resources/payload.zip"
    ditto -c -k --keepParent "$APP_PATH" \
        "$SETUP_PATH/Contents/Resources/payload.zip" \
        || fail "не удалось упаковать Chat Hub.app в установщик."
    cp "$DOCS/guides/MACOS.md" "$SETUP_PATH/Contents/Resources/GUIDE.md"
    # Подписываем только оболочку мастера: payload уже подписан и проверен,
    # а codesign --deep переподписывал бы тысячи файлов внутри Chat Hub.app.
    if [ "$SIGN_MODE" = "ad-hoc" ]; then
        codesign --force --sign - "$SETUP_PATH" >/dev/null 2>&1 \
            || echo "Предупреждение: ad-hoc подпись установщика не удалась."
    else
        codesign --force --sign "$SIGN_MODE" "$SETUP_PATH" >/dev/null 2>&1 \
            || echo "Предупреждение: подпись установщика сертификатом не удалась."
    fi
    codesign --verify --deep --strict "$SETUP_PATH" \
        || echo "Предупреждение: подпись установщика не проходит проверку."
    xattr -cr "$SETUP_PATH" 2>/dev/null || true
    echo "Установщик: $SETUP_PATH"
else
    SETUP_PATH=""
fi

VERSION="$(tr -d '[:space:]' < "$ROOT/VERSION")"
[ -n "$VERSION" ] || fail "не удалось прочитать VERSION."
DMG_NAME="chathub-${VERSION}-macos-arm64.dmg"
DMG="$STAGE_DIST/$DMG_NAME"
DMG_STAGE="$STAGE_ROOT/dmg"
echo "Создание DMG ($DMG_NAME)..."
remove_tree "$DMG_STAGE"
mkdir -p "$DMG_STAGE"
cp -R "$APP_PATH" "$DMG_STAGE/" || fail "не удалось подготовить DMG."
if [ -n "$SETUP_PATH" ] && [ -d "$SETUP_PATH" ]; then
    cp -R "$SETUP_PATH" "$DMG_STAGE/" || fail "не удалось добавить установщик в DMG."
fi
ln -s /Applications "$DMG_STAGE/Applications"
if [ -f "$DOCS/README_MACOS.md" ]; then
    cp "$DOCS/README_MACOS.md" "$DMG_STAGE/README.md"
fi
hdiutil create -volname "Chat Hub" -srcfolder "$DMG_STAGE" \
    -ov -format UDZO "$DMG" >/dev/null \
    || fail "не удалось создать DMG."
remove_tree "$DMG_STAGE"

# Публикация готовых артефактов в dist/ (целиком, после упаковки payload и DMG).
FINAL_APP="$ROOT/dist/Chat Hub.app"
FINAL_SETUP="$ROOT/dist/Chat Hub Setup.app"
FINAL_DMG="$ROOT/dist/$DMG_NAME"
mkdir -p "$ROOT/dist"
remove_tree "$FINAL_APP"
remove_tree "$ROOT/dist/Chat Hub"
remove_tree "$FINAL_SETUP"
remove_tree "$ROOT/dist/Chat Hub Setup"
# Старое неверсионированное имя больше не является артефактом сборки.
rm -f "$ROOT/dist/ChatHub-macOS-arm64.dmg" "$ROOT/dist/ChatHub-macOS-arm64.dmg.sha256"
ditto "$APP_PATH" "$FINAL_APP" || fail "не удалось скопировать Chat Hub.app в dist/."
if [ -n "$SETUP_PATH" ] && [ -d "$SETUP_PATH" ]; then
    ditto "$SETUP_PATH" "$FINAL_SETUP" || fail "не удалось скопировать Chat Hub Setup.app в dist/."
    SETUP_PATH="$FINAL_SETUP"
else
    SETUP_PATH=""
fi
ditto "$DMG" "$FINAL_DMG" || fail "не удалось скопировать DMG в dist/."
(cd "$ROOT/dist" && shasum -a 256 "$DMG_NAME" > "$DMG_NAME.sha256") \
    || fail "не удалось записать SHA-256 DMG."
APP_PATH="$FINAL_APP"
DMG="$FINAL_DMG"

# Проверяем итоговые копии в dist/ (на случай проблем синхронизации папки).
codesign --verify --deep --strict "$APP_PATH" \
    || fail "итоговый dist/Chat Hub.app не проходит проверку подписи."
if [ -n "$SETUP_PATH" ]; then
    codesign --verify --deep --strict "$SETUP_PATH" \
        || fail "итоговый dist/Chat Hub Setup.app не проходит проверку подписи."
fi
cleanup_stage

chmod +x "$SCRIPT_DIR/build_macos.command" "$SCRIPT_DIR/start_macos.command" "$SCRIPT_DIR/setup_macos.sh" 2>/dev/null || true

echo ""
echo "=============================================="
echo " ГОТОВО"
echo "=============================================="
echo "Приложение: $APP_PATH"
if [ -n "$SETUP_PATH" ]; then
    echo "Установщик: $SETUP_PATH"
fi
echo "DMG:        $DMG"
echo ""
echo "Запуск: open \"$APP_PATH\""
echo "Если Gatekeeper блокирует: xattr -dr com.apple.quarantine \"$APP_PATH\""
echo ""
open -R "$APP_PATH" >/dev/null 2>&1 || true
read -r -p "Нажмите Enter, чтобы закрыть..." _ || true
