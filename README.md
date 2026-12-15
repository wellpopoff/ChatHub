# Chat Hub

Кроссплатформенное десктопное приложение для **Яндекс Телемоста** и **MAX**
в одном окне: изолированные профили, вкладки, уведомления, звонки,
демонстрация экрана, приватность и обход TUN/VPN.

Текущая версия: **1.3.1**.

> Проект не является официальным клиентом Яндекс Телемоста, MAX, Яндекс или
> VK. Приложение открывает официальные веб-версии сервисов во встроенном
> Qt WebEngine. Товарные знаки принадлежат их правообладателям.

## Возможности

- **Профили** с полной изоляцией cookies, `localStorage`, IndexedDB и кэша;
  у каждого профиля свои вкладки и настройки отображения.
- **Вкладки Телемост/MAX** с подсчётом непрочитанных и уведомлениями.
- **Звонки**: камера, микрофон, выбор устройства, демонстрация экрана с
  выбором конкретного экрана или окна (включая Wayland/xdg-desktop-portal).
- **Отображение**: «Версия для ПК» / «Мобильная версия» и масштаб отдельно
  для каждого профиля.
- **Уведомления, трей и single instance**; на macOS — нативная строка меню.
- **Приватность**: JS-щиты от сбора отпечатка, подмена локальных IP в WebRTC,
  отключение лишних API, отдельный журнал `chathub.log` и ZIP-диагностика.
- **Обход TUN/VPN** для доменов Телемоста, MAX и VK (на Linux/Windows/macOS;
  на Windows потребуется UAC, на macOS — пароль администратора).
- **Кодеки H.264/AAC** для видео MP4: на Linux встроены библиотеки ffmpeg,
  на Windows/macOS используется Qt 6.7.2 Fsu0413 с проприетарными кодеками.
- **Установщики с двумя режимами** — интеграция в систему или полностью
  портативная версия (данные и настройки внутри папки приложения).
- **Встроенная справка** (`GUIDE.md`) в приложении и установщике.

## Платформы

| ОС | Требования | Интерфейс |
|---|---|---|
| Linux | KDE Plasma 6 (Wayland/X11), Python 3.10+, системный PySide6 с Qt WebEngine 6.7+ | KDE/Breeze |
| Windows | Windows 10/11 x64 | `windows11` (PyQt6) |
| macOS | macOS 12+, Apple Silicon (`arm64`) | системный macOS (PyQt6) |

## Загрузка и установка

Готовые сборки публикуются в разделе **[Releases](../../releases/latest)**.

| Файл | Платформа | Как установить |
|---|---|---|
| `chathub-1.3.1-linux-installer.run` | Linux | `chmod +x` и запустить; мастер установит зависимости и предложит режим |
| `ChatHubSetup.exe` | Windows x64 | Запустить мастер: интеграция в систему или portable |
| `chathub-1.3.1-windows.zip` | Windows x64 | Распаковать и запустить `setup_windows.bat` (portable) |
| `ChatHub-macOS-arm64.dmg` | macOS Apple Silicon | Открыть DMG, перетащить **Chat Hub** в Applications или запустить **Chat Hub Setup** |

Рядом с файлами публикуются контрольные суммы `.sha256`.

> Сборки не подписаны сертификатами Microsoft или Apple Developer ID:
> Windows SmartScreen и macOS Gatekeeper могут показать предупреждение.
> На macOS это нормально для локальной/adhoc-подписи — откройте приложение
> через правый клик → «Открыть». Инструкции: [Linux](docs/README_INSTALL.md),
> [Windows](docs/README_WINDOWS.md), [macOS](docs/README_MACOS.md).

При обновлении профили и настройки в `UserData` сохраняются. Закрытие окна
на macOS скрывает приложение в трей/строку меню; если приложение ещё
запущено, установщик сам закроет его перед копированием новой версии.

## Кодеки видео

Официальные колёса `PyQt6-WebEngine` не содержат H.264/AAC, поэтому видео
MP4 в MAX и Телемосте без патча не воспроизводится:

- **Linux** — в пакет вшиты библиотеки ffmpeg (`libx264` и др.).
- **Windows** — `installers/windows/codecs/qt672-codecs.zip` (Qt 6.7.2 Fsu0413).
- **macOS** — `installers/macos/codecs/qt672-macos-codecs.tar.xz` (Qt 6.7.2
  macOS Universal Fsu0413, `-DFEATURE_webengine_proprietary_codecs=ON`).

Проверка в собранном приложении:

```bash
"Chat Hub --codec-check"
# ожидается строка CODECS {... "h264_aac":"probably" ...} и код возврата 0
```

H.264/AAC — проприетарные кодеки: при распространении сборок необходимо
учитывать лицензионные требования и патентные отчисления. Подробности —
в [docs/CODECS.md](docs/CODECS.md), а также в README соответствующих
каталогов `codecs/` и `ffmpeg/`.

## Где хранятся данные

- **Linux:** `~/.local/share/ChatHub/` (профили — `UserData/`, журнал —
  `~/.local/share/ChatHub/chathub.log`); в портативном режиме — внутри папки
  приложения.
- **Windows:** `%LOCALAPPDATA%\ChatHub\`; portable-версия хранит `runtime\`,
  `UserData` и журнал в своей папке.
- **macOS:** `~/Library/Application Support/ChatHub/UserData/`, журнал —
  `~/Library/Logs/ChatHub/chathub.log`; portable-режим использует
  `CHATHUB_DATA_DIR` и хранит данные в `data/` рядом с приложением.

## Документация

| Документ | О чём |
|---|---|
| [docs/USER_GUIDE.md](docs/USER_GUIDE.md) | Подробное руководство пользователя и диагностика |
| [docs/FUNCTIONALITY.md](docs/FUNCTIONALITY.md) | Полное описание функций и поведения |
| [docs/guides/LINUX.md](docs/guides/LINUX.md), [WINDOWS.md](docs/guides/WINDOWS.md), [MACOS.md](docs/guides/MACOS.md) | Встроенные руководства по ОС |
| [docs/README_INSTALL.md](docs/README_INSTALL.md), [README_WINDOWS.md](docs/README_WINDOWS.md), [README_MACOS.md](docs/README_MACOS.md) | Установка и обновление |
| [docs/FEATURE_PARITY.md](docs/FEATURE_PARITY.md) | Паритет функций Linux/Windows/macOS |
| [docs/CODECS.md](docs/CODECS.md) | Кодеки видео и сборка QtWebEngine |
| [docs/BUILD_LINUX.md](docs/BUILD_LINUX.md), [BUILD_WINDOWS.md](docs/BUILD_WINDOWS.md), [BUILD_MACOS.md](docs/BUILD_MACOS.md) | Сборка из исходников |
| [docs/INSTALLER_WINDOWS.md](docs/INSTALLER_WINDOWS.md), [INSTALLER_MACOS.md](docs/INSTALLER_MACOS.md) | Qt-установщики для Windows и macOS |
| [docs/GITHUB_RELEASE.md](docs/GITHUB_RELEASE.md) | Публикация репозитория и релизов на GitHub |
| [CHANGELOG.md](CHANGELOG.md) | История изменений |

## Сборка из исходников

Требования и подробные шаги — в `docs/BUILD_*.md`. Кратко:

**Linux** (Fedora/KDE Plasma 6, Python 3.10+, системный PySide6):

```bash
python3 -m py_compile src/app.py src/ui_kde.py src/ui_desktop.py \
    installers/linux/installer_linux.py installers/linux/installer_gui.py
bash installers/linux/build_linux_package.sh
```

**Windows 10/11 x64** (PowerShell; для сборки установщика нужен Python 3.12):

```bat
installers\windows\build_windows_package.bat
installers\windows\build_windows_installer.bat
```

**macOS 12+ Apple Silicon** (Xcode CLT; скрипт сам создаст окружение):

```bash
bash installers/macos/build_macos.command
```

Если проект лежит в облачной синхронизируемой папке, окружение сборки лучше
вынести наружу и не собирать напрямую в синхронизируемом `dist/`:

```bash
CHATHUB_MACOS_VENV="$HOME/Library/Caches/chathub-macos-venv" \
    bash installers/macos/build_macos.command
```

> **Крупные бинарные ассеты не хранятся в git.** В репозитории только код,
> документация и небольшие скрипты. `dist/`, `build/`, архивы кодеков
> (`installers/macos/codecs/*.tar.xz`, `installers/windows/codecs/*.zip`) и
> библиотеки `installers/linux/ffmpeg/*.so*` исключены через `.gitignore`,
> потому что превышают лимиты GitHub. Для сборки из чистого клона скачайте
> их из ассетов релиза (см. [docs/GITHUB_RELEASE.md](docs/GITHUB_RELEASE.md))
> и положите в указанные каталоги.

## Структура проекта

```text
ChatHub/
├── src/
│   ├── app.py                   # логика: WebEngine, профили, приватность, VPN, диагностика
│   ├── ui_kde.py                # KDE Plasma 6 и общие платформенные элементы
│   └── ui_desktop.py            # нативный интерфейс Windows 11 / macOS
├── assets/                      # иконки chathub.png, chathub.ico
├── installers/
│   ├── linux/                   # установка, запуск, сборка и Qt-мастер
│   ├── windows/                 # portable setup, сборка ZIP и Qt-установщик
│   └── macos/                   # сборка .app/.dmg, Qt-мастер и кодек-патч
├── docs/                        # руководства, сборка, установщики, релизы
├── .github/workflows/ci.yml     # проверка синтаксиса Python/shell на GitHub Actions
├── CHANGELOG.md
├── CONTRIBUTING.md
├── SECURITY.md
├── LICENSE                      # MIT (только код проекта)
└── VERSION
```

## Разработка и участие

- [CONTRIBUTING.md](CONTRIBUTING.md) — как предложить изменение и какие
  проверки прогнать перед PR.
- [SECURITY.md](SECURITY.md) — как сообщить об уязвимости.
- [docs/GITHUB_RELEASE.md](docs/GITHUB_RELEASE.md) — как опубликовать
  репозиторий и прикрепить крупные артефакты к GitHub Releases.

## Лицензия

Код проекта распространяется по лицензии **MIT** — см. [LICENSE](LICENSE).
Сторонние компоненты (Qt/PyQt6, QtWebEngine, ffmpeg, патчи кодеков Fsu0413
и др.) распространяются под собственными лицензиями; проприетарные кодеки
H.264/AAC требуют отдельного учёта при распространении.
