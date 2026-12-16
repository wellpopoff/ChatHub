#!/bin/bash
# Установка и обновление Chat Hub для KDE Plasma 6 / Linux.
# Установщик сам проверяет и при необходимости ставит системные зависимости.
# Обновление заменяет программные файлы, но сохраняет UserData с профилями.

set -u

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/../.." 2>/dev/null && pwd || true)"
if [ -f "$SCRIPT_DIR/app.py" ]; then
    APP_SRC="$SCRIPT_DIR"
    ASSETS_DIR="$SCRIPT_DIR"
    DOCS_DIR="$SCRIPT_DIR"
    VERSION_FILE="$SCRIPT_DIR/VERSION"
else
    APP_SRC="$ROOT_DIR/src"
    ASSETS_DIR="$ROOT_DIR/assets"
    DOCS_DIR="$ROOT_DIR/docs"
    VERSION_FILE="$ROOT_DIR/VERSION"
fi
APP_NAME="Chat Hub"
DEFAULT_TARGET="$HOME/.local/share/ChatHub"
TARGET_DIR="${CHATHUB_HOME:-$DEFAULT_TARGET}"
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
DESKTOP_DIR="$DATA_HOME/applications"
ICON_DIR="$DATA_HOME/icons/hicolor/128x128/apps"
BIN_DIR="$HOME/.local/bin"
VENV_DIR="$TARGET_DIR/.venv"
INSTALL_DEPS=1
PORTABLE=0

for arg in "$@"; do
    case "$arg" in
        --no-deps) INSTALL_DEPS=0 ;;
        --portable) PORTABLE=1 ;;
        -h|--help)
            echo "Использование: bash install_linux.sh [--no-deps] [--portable]"
            echo "  --no-deps   не устанавливать системные зависимости автоматически"
            echo "  --portable  портативная установка без ярлыков и интеграции"
            exit 0
            ;;
        *) echo "Неизвестный аргумент: $arg"; exit 1 ;;
    esac
done

fail() {
    echo ""
    echo "ОШИБКА: $*"
    echo ""
    exit 1
}

if [ "$(id -u)" -eq 0 ]; then
    fail "не запускайте установщик от root или через sudo.
Он устанавливает приложение в домашний каталог обычного пользователя.
Системные зависимости установщик поставит сам через sudo."
fi

[ -f "$APP_SRC/app.py" ] || fail "не найден app.py (ожидался в $APP_SRC)."
[ -f "$APP_SRC/ui_kde.py" ] || fail "не найден ui_kde.py (ожидался в $APP_SRC)."
[ -f "$APP_SRC/updater.py" ] || fail "не найден updater.py (ожидался в $APP_SRC)."
[ -f "$APP_SRC/autostart.py" ] || fail "не найден autostart.py (ожидался в $APP_SRC)."
[ -f "$ASSETS_DIR/chathub.png" ] || fail "не найден chathub.png (ожидался в $ASSETS_DIR)."

VERSION="$(cat "$VERSION_FILE" 2>/dev/null || echo "unknown")"
OLD_VERSION=""
if [ -f "$TARGET_DIR/VERSION" ]; then
    OLD_VERSION="$(cat "$TARGET_DIR/VERSION" 2>/dev/null || true)"
fi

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
    fail "Chat Hub уже запущен из $TARGET_DIR.
Закройте его через меню трея → «Выход» и повторите установку."
fi

echo ""
echo "=== $APP_NAME: установка / обновление ==="
echo "Версия: $VERSION"
echo "Каталог: $TARGET_DIR"
if [ -n "$OLD_VERSION" ] && [ "$OLD_VERSION" != "$VERSION" ]; then
    echo "Обновление: $OLD_VERSION → $VERSION"
elif [ -n "$OLD_VERSION" ]; then
    echo "Переустановка версии $VERSION"
fi
echo ""

# --- Определение дистрибутива и проверка зависимостей ---------------------
if command -v dnf >/dev/null 2>&1; then
    PM="dnf"
elif command -v apt-get >/dev/null 2>&1; then
    PM="apt"
else
    PM=""
fi

IS_WAYLAND=0
if [ "${XDG_SESSION_TYPE:-}" = "wayland" ] || [ -n "${WAYLAND_DISPLAY:-}" ]; then
    IS_WAYLAND=1
fi

python_ok() {
    python3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)' >/dev/null 2>&1
}
pyside_ok() {
    python3 -c 'import PySide6.QtWebEngineWidgets' >/dev/null 2>&1
}
qt67_ok() {
    python3 -c 'from PySide6.QtWebEngineCore import QWebEngineDesktopMediaRequest' >/dev/null 2>&1
}
venv_ok() {
    python3 -m ensurepip --version >/dev/null 2>&1
}
portal_ok() {
    command -v busctl >/dev/null 2>&1 &&
        busctl --user list 2>/dev/null | grep -q "org.freedesktop.impl.portal.desktop.kde"
}

DEP_PACKAGES=()
add_pkg() {
    for package in "$@"; do
        [ -n "$package" ] || continue
        DEP_PACKAGES+=("$package")
    done
}

if ! command -v python3 >/dev/null 2>&1; then
    add_pkg python3
    if [ "$PM" = "dnf" ]; then
        add_pkg python3-pyside6 python3-libs
    elif [ "$PM" = "apt" ]; then
        add_pkg python3-venv python3-pyside6.qtwidgets python3-pyside6.qtwebenginewidgets \
            libgl1 libxkbcommon-x11-0 libxcb-cursor0 libxcb-icccm4 \
            libxcb-image0 libxcb-keysyms1 libxcb-render-util0 libxcb-shape0
    fi
elif ! python_ok; then
    add_pkg python3
fi

if command -v python3 >/dev/null 2>&1 && (! pyside_ok || ! qt67_ok); then
    if [ "$PM" = "dnf" ]; then
        add_pkg python3-pyside6
    elif [ "$PM" = "apt" ]; then
        add_pkg python3-pyside6.qtwidgets python3-pyside6.qtwebenginewidgets \
            libgl1 libxkbcommon-x11-0 libxcb-cursor0 libxcb-icccm4 \
            libxcb-image0 libxcb-keysyms1 libxcb-render-util0 libxcb-shape0
    fi
fi

if command -v python3 >/dev/null 2>&1 && ! venv_ok; then
    if [ "$PM" = "apt" ]; then
        add_pkg python3-venv
    elif [ "$PM" = "dnf" ]; then
        add_pkg python3-libs
    fi
fi

if ! command -v pkexec >/dev/null 2>&1; then
    if [ "$PM" = "dnf" ]; then
        add_pkg polkit
    elif [ "$PM" = "apt" ]; then
        add_pkg policykit-1
    fi
fi

if [ "$IS_WAYLAND" -eq 1 ]; then
    if [ "$PM" = "dnf" ]; then
        rpm -q qt6-qtwayland >/dev/null 2>&1 || add_pkg qt6-qtwayland
    elif [ "$PM" = "apt" ]; then
        dpkg-query -W -f='${Status}' qt6-wayland 2>/dev/null | grep -q "install ok installed" \
            || add_pkg qt6-wayland
    fi
    if ! portal_ok; then
        add_pkg xdg-desktop-portal xdg-desktop-portal-kde pipewire
    fi
fi

manual_deps_command() {
    if [ "${#DEP_PACKAGES[@]}" -eq 0 ]; then
        return
    fi
    if [ "$PM" = "dnf" ]; then
        echo "  sudo dnf install -y ${DEP_PACKAGES[*]}"
    elif [ "$PM" = "apt" ]; then
        echo "  sudo apt-get update"
        echo "  sudo apt-get install -y ${DEP_PACKAGES[*]}"
    else
        echo "  Установите вручную: PySide6 с QtWebEngine 6.7+, python3-venv,"
        echo "  xdg-desktop-portal-kde и pipewire (для Wayland), pkexec."
    fi
}

if [ "${#DEP_PACKAGES[@]}" -gt 0 ]; then
    echo "Не хватает системных компонентов:"
    printf '  - %s\n' "${DEP_PACKAGES[@]}"
    echo ""
    if [ "$INSTALL_DEPS" -eq 0 ]; then
        echo "Автоматическая установка отключена (--no-deps)."
        echo "Установите вручную:"
        manual_deps_command
        echo ""
        if ! python3 -c 'import PySide6.QtWebEngineWidgets' >/dev/null 2>&1; then
            fail "без PySide6 приложение не запустится."
        fi
    elif [ -z "$PM" ]; then
        fail "не удалось определить пакетный менеджер.
Установите зависимости вручную и повторите запуск."
    else
        command -v sudo >/dev/null 2>&1 \
            || fail "для установки зависимостей нужен sudo (или установите пакеты вручную)."
        echo "Установка зависимостей через $PM (потребуется пароль администратора)..."
        if ! sudo -v; then
            fail "не удалось получить права администратора.
Запустите установщик из терминала и введите пароль sudo."
        fi
        if [ "$PM" = "dnf" ]; then
            sudo dnf install -y "${DEP_PACKAGES[@]}" || {
                echo ""
                echo "Не удалось установить пакеты. Команда для ручной установки:"
                manual_deps_command
                exit 1
            }
        else
            sudo apt-get update || {
                echo ""
                echo "Не удалось обновить список пакетов. Команда для ручной установки:"
                manual_deps_command
                exit 1
            }
            sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y "${DEP_PACKAGES[@]}" || {
                echo ""
                echo "Не удалось установить пакеты. Команда для ручной установки:"
                manual_deps_command
                exit 1
            }
        fi
        echo ""
    fi
fi

# Повторная проверка после установки.
command -v python3 >/dev/null 2>&1 || fail "python3 не найден после установки зависимостей."
python_ok || fail "нужен Python 3.10 или новее. Установлен: $(python3 --version 2>&1).
Обновите Python средствами дистрибутива."
pyside_ok || fail "PySide6 с QtWebEngine не установлен или не импортируется.
Проверьте установку пакета PySide6 для вашего дистрибутива."
qt67_ok || fail "нужен Qt WebEngine 6.7 или новее (выбор источника демонстрации экрана).
Обновите PySide6/Qt WebEngine средствами дистрибутива."
venv_ok || fail "модуль venv/ensurepip недоступен.
Установите python3-venv (Debian/Ubuntu) или python3-libs (Fedora)."

if [ "$IS_WAYLAND" -eq 1 ] && ! portal_ok; then
    echo "ВНИМАНИЕ: портал KDE для демонстрации экрана пока не зарегистрирован."
    echo "После установки перезайдите в сеанс KDE."
    echo ""
fi

mkdir -p "$TARGET_DIR" || fail "не удалось создать каталог установки."
if [ "$PORTABLE" -eq 0 ]; then
    mkdir -p "$DESKTOP_DIR" "$ICON_DIR" "$BIN_DIR" || fail "не удалось создать каталоги интеграции."
fi

# --- Файлы приложения ------------------------------------------------------
for name in app.py ui_kde.py updater.py autostart.py; do
    cp -f "$APP_SRC/$name" "$TARGET_DIR/$name.new" || fail "не удалось скопировать $name."
    mv -f "$TARGET_DIR/$name.new" "$TARGET_DIR/$name" || fail "не удалось заменить $name."
done

cp -f "$ASSETS_DIR/chathub.png" "$TARGET_DIR/chathub.png.new" || fail "не удалось скопировать chathub.png."
mv -f "$TARGET_DIR/chathub.png.new" "$TARGET_DIR/chathub.png" || fail "не удалось заменить chathub.png."
cp -f "$VERSION_FILE" "$TARGET_DIR/VERSION.new" || fail "не удалось скопировать VERSION."
mv -f "$TARGET_DIR/VERSION.new" "$TARGET_DIR/VERSION" || fail "не удалось заменить VERSION."

for name in installer_linux.py installer_gui.py installer_bootstrap.sh; do
    if [ ! -f "$SCRIPT_DIR/$name" ]; then
        continue
    fi
    cp -f "$SCRIPT_DIR/$name" "$TARGET_DIR/$name.new" || fail "не удалось скопировать $name."
    if [ "$name" = "installer_bootstrap.sh" ] || [ "$name" = "installer_linux.py" ]; then
        chmod +x "$TARGET_DIR/$name.new"
    fi
    mv -f "$TARGET_DIR/$name.new" "$TARGET_DIR/$name" || fail "не удалось заменить $name."
done

for name in install_linux.sh update_linux.sh uninstall_linux.sh start_linux.sh run_linux.sh; do
    if [ -f "$SCRIPT_DIR/$name" ]; then
        cp -f "$SCRIPT_DIR/$name" "$TARGET_DIR/$name.new" || fail "не удалось скопировать $name."
        chmod +x "$TARGET_DIR/$name.new"
        mv -f "$TARGET_DIR/$name.new" "$TARGET_DIR/$name" || fail "не удалось заменить $name."
    fi
done

for name in README_INSTALL.md FUNCTIONALITY.md USER_GUIDE.md; do
    if [ -f "$DOCS_DIR/$name" ]; then
        cp -f "$DOCS_DIR/$name" "$TARGET_DIR/$name" || true
    fi
done

GUIDE_SRC="$DOCS_DIR/guides/LINUX.md"
if [ ! -f "$GUIDE_SRC" ]; then
    GUIDE_SRC="$DOCS_DIR/GUIDE.md"
fi
if [ ! -f "$GUIDE_SRC" ]; then
    GUIDE_SRC="$SCRIPT_DIR/GUIDE.md"
fi
if [ -f "$GUIDE_SRC" ]; then
    cp -f "$GUIDE_SRC" "$TARGET_DIR/GUIDE.md" || true
fi

# --- Вшитые кодеки ffmpeg ---------------------------------------------------
if [ -d "$SCRIPT_DIR/ffmpeg" ]; then
    mkdir -p "$TARGET_DIR/ffmpeg"
    cp -a "$SCRIPT_DIR/ffmpeg/." "$TARGET_DIR/ffmpeg/" || fail "не удалось скопировать кодеки ffmpeg."
fi

# --- Виртуальное окружение с системным PySide6 ----------------------------
if [ -x "$VENV_DIR/bin/python3" ] \
    && "$VENV_DIR/bin/python3" -c 'import PySide6.QtWebEngineWidgets' >/dev/null 2>&1 \
    && grep -q "include-system-site-packages = true" "$VENV_DIR/pyvenv.cfg" 2>/dev/null; then
    echo "Используется существующая среда .venv."
else
    if [ -d "$VENV_DIR" ]; then
        echo "Пересоздание .venv под системный PySide6..."
        rm -rf "$VENV_DIR" || fail "не удалось удалить старую .venv."
    fi
    echo "Создание .venv..."
    if ! python3 -m venv --system-site-packages "$VENV_DIR"; then
        echo ""
        echo "Не удалось создать виртуальное окружение."
        echo "Установите пакет python3-venv (Debian/Ubuntu) или python3-libs (Fedora)"
        echo "и повторите установку."
        echo ""
        fail "повторите установку после установки пакета venv."
    fi
fi

if ! "$VENV_DIR/bin/python3" -c 'import PySide6.QtWebEngineWidgets' >/dev/null 2>&1; then
    fail ".venv не видит системный PySide6/QtWebEngine. Проверьте установку PySide6."
fi

# --- Иконка, ярлык и launcher ---------------------------------------------
remove_integration() {
    if [ -f "$DESKTOP_DIR/chathub.desktop" ] \
        && grep -Fq "Exec=\"$TARGET_DIR/run_linux.sh\"" "$DESKTOP_DIR/chathub.desktop"; then
        rm -f "$DESKTOP_DIR/chathub.desktop"
    fi
    if [ -f "$BIN_DIR/chathub" ] && grep -Fq "$TARGET_DIR/run_linux.sh" "$BIN_DIR/chathub"; then
        rm -f "$BIN_DIR/chathub"
    fi
}

if [ "$PORTABLE" -eq 1 ]; then
    : > "$TARGET_DIR/.portable"
    remove_integration
    echo "Портативный режим: ярлыки и интеграция в систему не создаются."
else
    rm -f "$TARGET_DIR/.portable"
cp -f "$TARGET_DIR/chathub.png" "$ICON_DIR/chathub.png" || true

cat > "$DESKTOP_DIR/chathub.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Chat Hub
Comment=Яндекс Телемост и MAX в одном окне
Exec="$TARGET_DIR/run_linux.sh"
Path=$TARGET_DIR
Icon=chathub
Terminal=false
Categories=Network;InstantMessaging;
Keywords=chat;messenger;telemost;max;vpn;
StartupWMClass=chathub
StartupNotify=true
EOF
chmod +x "$DESKTOP_DIR/chathub.desktop" || true

cat > "$BIN_DIR/chathub" <<EOF
#!/bin/sh
exec "$TARGET_DIR/run_linux.sh" "\$@"
EOF
chmod +x "$BIN_DIR/chathub" || true

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$DESKTOP_DIR" >/dev/null 2>&1 || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -f -t "$DATA_HOME/icons/hicolor" >/dev/null 2>&1 || true
fi
if command -v kbuildsycoca6 >/dev/null 2>&1; then
    kbuildsycoca6 --noincremental >/dev/null 2>&1 || true
fi
fi

echo ""
echo "Готово."
if [ -n "$OLD_VERSION" ]; then
    echo "Chat Hub обновлён до версии $VERSION."
else
    echo "Chat Hub установлен, версия $VERSION."
fi
if [ "$PORTABLE" -eq 1 ]; then
    echo "Запуск: bash $TARGET_DIR/run_linux.sh (папку можно перенести)."
else
    echo "Запуск: меню приложений → «Chat Hub» или команда: $BIN_DIR/chathub"
fi
echo "Профили: $TARGET_DIR/UserData (при обновлении сохраняются)."
if [ "$PORTABLE" -eq 0 ] && ! echo ":$PATH:" | grep -q ":$BIN_DIR:"; then
    echo "Примечание: $BIN_DIR отсутствует в PATH; ярлык в меню работает независимо."
fi
echo ""
