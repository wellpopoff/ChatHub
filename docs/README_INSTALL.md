# Chat Hub — установка и обновление на Linux / KDE Plasma 6

Пакет предназначен для других ПК с KDE Plasma 6. Установка выполняется
в домашний каталог пользователя, без root и sudo.

## Требования

- KDE Plasma 6 (Wayland или X11).
- Python 3.10 или новее.
- Системный **PySide6** с модулем **QtWebEngine**, версия Qt WebEngine
  **6.7 или новее** (нужна для выбора источника демонстрации экрана).
- Пакет `python3-venv`.

Fedora:

```bash
sudo dnf install python3 python3-pyside6 python3-venv -y
```

Kubuntu/Ubuntu:

```bash
sudo apt update
sudo apt install python3 python3-venv \
    python3-pyside6.qtwidgets python3-pyside6.qtwebenginewidgets -y
```

Проверка:

```bash
python3 -c "import PySide6.QtWebEngineWidgets; print('PySide6 OK')"
python3 -c "from PySide6.QtWebEngineCore import QWebEngineDesktopMediaRequest; print('Qt WebEngine 6.7+ OK')"
```

## Графический установщик (.run)

Самодостаточный установщик с мастером на Qt:

```bash
chmod +x chathub-1.3.10-linux-installer.run
./chathub-1.3.10-linux-installer.run
```

Мастер:

- проверяет систему: Python 3.10+, PySide6/Qt WebEngine 6.7+, venv,
  портал KDE, PipeWire, плагин Qt Wayland и pkexec;
- показывает состояние каждого компонента и умеет **установить недостающие
  системные пакеты** через `pkexec` (графический запрос пароля);
- позволяет выбрать каталог установки (по умолчанию
  `~/.local/share/ChatHub`) и показывает свободное место;
- определяет, будет это новая установка или обновление, и сохраняет
  `UserData`;
- создаёт ярлык в меню приложений, команду `~/.local/bin/chathub` и, при
  желании, первый профиль (Телемост/MAX);
- после установки может сразу запустить приложение.

Текстовые режимы того же установщика:

```bash
./chathub-1.3.10-linux-installer.run --check
./chathub-1.3.10-linux-installer.run --text
./chathub-1.3.10-linux-installer.run --auto --dir ~/.local/share/ChatHub
./chathub-1.3.10-linux-installer.run --auto --portable --dir ~/ChatHub
```

## Режимы установки

- **С интеграцией в систему** (по умолчанию): приложение ставится в
  выбранный каталог, создаётся ярлык в меню приложений, иконка и команда
  `~/.local/bin/chathub`.
- **Портативная версия**: создаётся только папка приложения. Ярлыки,
  иконка в системе и команда в `PATH` не создаются. В папке появляется
  маркер `.portable`; настройки (`config/`), профили (`UserData/`) и кэши
  Chromium/Qt (`home/`) хранятся внутри неё, поэтому папку можно перенести
  целиком.

В графическом мастере режим выбирается на странице «Режим, ярлыки и
первый профиль». В CLI и `.run` используется флаг `--portable`.

## Установка из tar-пакета (если он есть)

В GitHub Releases публикуется self-extracting установщик
`chathub-1.3.10-linux-installer.run` (см. раздел выше). Обычный tar-пакет
`chathub-1.3.10-linux.tar.gz` создаётся локально командой
`bash installers/linux/build_linux_package.sh`; если он у вас есть,
`install_linux.sh` лежит в корне распакованного каталога. В репозитории
исходников тот же скрипт находится в `installers/linux/install_linux.sh`.

```bash
tar -xzf chathub-1.3.10-linux.tar.gz
cd chathub-1.3.10-linux
bash install_linux.sh
```

Портативно из tar-пакета:

```bash
bash install_linux.sh --portable
```

Установщик:

- проверяет Python 3.10+, PySide6/QtWebEngine 6.7+, venv, pkexec и портал
  KDE для демонстрации экрана;
- при необходимости **сам устанавливает** недостающие системные пакеты
  через `dnf` или `apt` (потребуется пароль `sudo`);
- копирует приложение в `~/.local/share/ChatHub`;
- создаёт `.venv` с доступом к системному PySide6;
- ставит иконку и ярлык **Chat Hub** в меню приложений;
- создаёт команду `~/.local/bin/chathub`.

Если нужно установить зависимости вручную или нет доступа к sudo:

```bash
bash install_linux.sh --no-deps
```

После установки запустите **Chat Hub** из меню приложений или:

```bash
~/.local/bin/chathub
```

## Обновление

Скачайте новый `.run` из GitHub Releases и запустите его (мастер сохранит
`UserData`), либо, если у вас есть tar-пакет, распакуйте и запустите
`install_linux.sh`:

```bash
tar -xzf chathub-1.3.10-linux.tar.gz
cd chathub-1.3.10-linux
bash install_linux.sh
```

Или одной командой из уже установленного Chat Hub для tar-пакета:

```bash
bash ~/.local/share/ChatHub/update_linux.sh chathub-1.3.10-linux.tar.gz
```

Обновление заменяет программные файлы и при необходимости пересоздаёт
`.venv`, но **не удаляет** `UserData` — профили, cookies, настройки профилей
и история остаются.

Если Chat Hub запущен, установщик попросит закрыть его через меню трея →
«Выход».

Каталог установки можно изменить:

```bash
CHATHUB_HOME="$HOME/Apps/ChatHub" bash install_linux.sh
```

## Удаление

Без удаления профилей:

```bash
bash ~/.local/share/ChatHub/uninstall_linux.sh
```

С удалением профилей и всех данных:

```bash
bash ~/.local/share/ChatHub/uninstall_linux.sh --purge
```

Если при установке задавался другой `CHATHUB_HOME`, задайте его и при
удалении:

```bash
CHATHUB_HOME="$HOME/Apps/ChatHub" bash uninstall_linux.sh
```

## Где хранятся данные

```
~/.local/share/ChatHub/UserData/<имя профиля>/
```

Диагностический лог:

```
~/.local/share/ChatHub/chathub.log
```

Настройки отображения (режим ПК/мобильный и масштаб) хранятся отдельно для
каждого профиля в `~/.config/ChatHub/ChatHub.conf`.

## Диагностика проблем

В приложении есть меню **«Система»**:

- **«Собрать диагностику…»** (Ctrl+Shift+D) сохраняет ZIP с журналом
  `chathub.log`, сведениями о звуковых устройствах, сети, портале KDE,
  профилях и состоянии активной страницы. Cookies и содержимое чатов в архив
  не попадают.
- **«Открыть журнал»** открывает `~/.local/share/ChatHub/chathub.log`
  в системном просмотрщике.

Порядок для проблемы со звонком MAX: включите «Камера и микрофон»,
воспроизведите ошибку, сразу откройте «Система» → «Собрать диагностику…»
и отправьте полученный ZIP разработчику.

## Демонстрация экрана не находит источники

На Wayland Qt WebEngine получает экраны и окна через портал KDE. Установите:

Fedora:

```bash
sudo dnf install xdg-desktop-portal xdg-desktop-portal-kde pipewire
```

Kubuntu/Ubuntu:

```bash
sudo apt install xdg-desktop-portal xdg-desktop-portal-kde pipewire
```

Затем **перезайдите в сеанс KDE**. Если список всё равно пуст, временно
проверьте сеанс X11 — там захват работает без портала.

Проверка портала:

```bash
busctl --user list | grep org.freedesktop.impl.portal.desktop.kde
```

## Сборка нового пакета

Из корня проекта:

```bash
bash installers/linux/build_linux_package.sh
```

Результат:

```
dist/chathub-<версия>-linux.tar.gz
dist/chathub-<версия>-linux.tar.gz.sha256
dist/chathub-<версия>-linux-installer.run
dist/chathub-<версия>-linux-installer.run.sha256
```

Проверка контрольной суммы:

```bash
cd dist
sha256sum -c chathub-1.3.10-linux.tar.gz.sha256
```

## Замечания

- Пакет не содержит PySide6/QtWebEngine: используется системная установка
  дистрибутива — так сохраняется нативный Breeze и обновления безопасности.
- Кодеки ffmpeg (H.264/HEVC/AAC и др.) вшиты в пакет и не требуют
  отдельной установки системных кодеков.
- Windows и macOS этим пакетом не затрагиваются.
- Если `~/.local/bin` отсутствует в `PATH`, запускайте приложение из меню
  приложений или полным путём `~/.local/bin/chathub`.
