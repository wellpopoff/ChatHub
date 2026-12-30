# Chat Hub — сборка для Linux

Актуальная версия: **1.3.10**. Сборка выполняется на Linux с KDE Plasma 6
(проверено на Fedora 45 / Wayland).

## Структура

```
src/app.py, src/ui_kde.py     # код приложения
assets/chathub.png            # иконка
installers/linux/             # установщики, запуск, сборка
docs/                         # документация
VERSION                       # версия
dist/                         # результат сборки
```

## Требования

- Python 3.10+.
- Системный PySide6 с Qt WebEngine 6.7+.
- `python3-venv` / `python3-libs`.
- `pkexec` (polkit) — для установки зависимостей и обхода VPN.
- `tar`, `sha256sum`, `gzip`.

Fedora:

```bash
sudo dnf install python3 python3-pyside6 python3-libs polkit -y
```

Kubuntu/Ubuntu:

```bash
sudo apt update
sudo apt install python3 python3-venv \
    python3-pyside6.qtwidgets python3-pyside6.qtwebenginewidgets \
    policykit-1 -y
```

Проверка:

```bash
python3 -c "import PySide6.QtWebEngineWidgets; print('PySide6 OK')"
python3 -c "from PySide6.QtWebEngineCore import QWebEngineDesktopMediaRequest; print('Qt WebEngine 6.7+ OK')"
```

## Сборка

Из корня проекта:

```bash
python3 -m py_compile src/app.py src/ui_kde.py src/ui_desktop.py \
    installers/linux/installer_linux.py installers/linux/installer_gui.py
bash installers/linux/build_linux_package.sh
```

Скрипт собирает сразу два артефакта:

```
dist/chathub-<версия>-linux.tar.gz
dist/chathub-<версия>-linux.tar.gz.sha256
dist/chathub-<версия>-linux-installer.run
dist/chathub-<версия>-linux-installer.run.sha256
```

- `tar.gz` — обычный пакет с `install_linux.sh`.
- `.run` — self-extracting установщик с Qt-мастером.
- В оба пакета кладётся `GUIDE.md` из `docs/guides/LINUX.md`; он же
  копируется в каталог установки и открывается из приложения.
- В пакеты включается каталог `ffmpeg/` с вшитыми кодеками (бинарные
  `installers/linux/ffmpeg/*.so*` не хранятся в git — скачайте
  `chathub-1.3.10-linux-ffmpeg.tar.gz` из GitHub Releases и распакуйте в
  `installers/linux`, см. `docs/GITHUB_RELEASE.md`)
  (`installers/linux/ffmpeg`), чтобы видео не зависело от системных кодеков.

Отдельно `.run` можно собрать так:

```bash
bash installers/linux/build_linux_installer.sh
```

## Проверка сборки

```bash
cd dist
sha256sum -c chathub-1.3.10-linux.tar.gz.sha256
sha256sum -c chathub-1.3.10-linux-installer.run.sha256

# проверка системы
bash chathub-1.3.10-linux-installer.run --check

# установка во временный каталог
HOME=/tmp/chathub-test bash chathub-1.3.10-linux-installer.run \
    --auto --dir /tmp/chathub-install --no-run --no-desktop --no-launcher

# портативная установка: без ярлыков и записей вне папки
HOME=/tmp/chathub-test bash chathub-1.3.10-linux-installer.run \
    --auto --portable --dir /tmp/chathub-portable --no-run
```

Установка из tar-пакета:

```bash
tar -xzf dist/chathub-1.3.10-linux.tar.gz -C /tmp
cd /tmp/chathub-1.3.10-linux
bash install_linux.sh
```

## Qt-мастер

- `installers/linux/installer_linux.py` — ядро и CLI (`--check`, `--auto`,
  `--text`, `--install-deps`).
- `installers/linux/installer_gui.py` — мастер QWizard.
- `installers/linux/installer_bootstrap.sh` — ставит PySide6, если его нет.

Мастер проверяет систему, ставит недостающие пакеты через `pkexec`, даёт
выбрать каталог и режим:
- **с интеграцией в систему** — ярлык, иконка, команда `chathub` в PATH;
- **портативная версия** — только папка, настройки и `UserData` внутри неё,
  маркер `.portable`.

Затем создаётся первый профиль.

## Обновление версии

1. Измените `VERSION` в корне.
2. Обновите документацию и `PROJECT_STATE.md`.
3. Пересоберите пакеты:

```bash
bash installers/linux/build_linux_package.sh
```

4. Удалите из `dist/` артефакты предыдущих версий.

## Установка на этом ПК

```bash
bash dist/chathub-1.3.10-linux-installer.run
```

или

```bash
tar -xzf dist/chathub-1.3.10-linux.tar.gz -C /tmp
cd /tmp/chathub-1.3.10-linux
bash install_linux.sh
```

Профили и настройки сохраняются в `~/.local/share/ChatHub/UserData`.
