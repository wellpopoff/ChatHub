# Chat Hub

Кроссплатформенное десктопное приложение для **Яндекс Телемоста** и **MAX**
в одном окне: изолированные профили, вкладки, уведомления, звонки,
демонстрация экрана, приватность и изоляция профилей.

Текущая версия: **1.3.10**. Сайт проекта: [wellpopoff.github.io/ChatHub](https://wellpopoff.github.io/ChatHub/).

> Проект не является официальным клиентом Яндекс Телемоста, MAX, Яндекс или
> VK. Приложение открывает официальные веб-версии сервисов во встроенном
> Qt WebEngine. Товарные знаки принадлежат их правообладателям.

## О программе

**Chat Hub** — неофициальный кроссплатформенный десктоп-клиент для работы с
веб-версиями **Яндекс Телемоста** и **MAX** в одном окне. Приложение не
подменяет серверы и не перехватывает трафик: оно открывает официальные
веб-страницы сервисов во встроенном браузерном движке **Qt WebEngine**
(Chromium) и добавляет к ним удобную оболочку для повседневной работы:
профили, вкладки, уведомления, звонки, демонстрацию экрана и настройки
приватности.

Программа рассчитана на пользователей, которым нужно держать несколько
аккаунтов и оба мессенджера под рукой на Linux (KDE Plasma 6), Windows 10/11
или macOS (Apple Silicon), не смешивая cookies, кэш и активные сессии.

### Что умеет

- **Одно окно для двух сервисов.** Вкладки Телемоста и MAX с подсчётом
  непрочитанных, переключение профилей, отдельное действие «Вернуться в чат».
- **Изолированные профили.** У каждого профиля собственные `cookies`,
  `localStorage`, IndexedDB, кэш Chromium, вкладки, настройки отображения и
  масштаб («Версия для ПК» / «Мобильная версия»). Профили можно создавать,
  удалять и переносить вместе с папкой приложения.
- **Звонки и демонстрация экрана.** Камера, микрофон, выбор устройства,
  демонстрация экрана с выбором конкретного экрана или окна (включая
  Wayland/xdg-desktop-portal и разрешения Screen Recording на macOS).
- **Приватность.** JS-щит и флаги Chromium убирают локальные IP-адреса из
  WebRTC/SDP и статистики, нормализуют `Network Information API`, отключают
  WebGL, 3D-API, лишние фоновые запросы и системные шрифты; Canvas оставлен
  рабочим для звонков MAX. Приложение не имеет собственного сервера и не
  отправляет телеметрию.
- **Кодеки видео.** MP4 (H.264/AAC) воспроизводится на всех трёх ОС — см.
  раздел «Кодеки видео».
- **Уведомления, трей, single instance и автозагрузка.** Пункт «Система →
  Запуск вместе с системой» работает на всех ОС.
- **Установщики и портативный режим.** Для каждой ОС есть установщик с
  выбором режима: интеграция в систему (ярлыки, меню, удаление) или
  полностью портативная папка, где `UserData`, настройки, журнал и кэш
  лежат рядом с приложением.
- **Диагностика и справка.** Журнал `chathub.log`, ZIP-архив диагностики и
  встроенная справка (`GUIDE.md`) в приложении и установщике.

### Как устроено

- **Ядро** — `src/app.py`: `ChatHubApp(QMainWindow)`, `QWebEngineProfile` на
  каждый профиль, вкладки, разрешения, уведомления, трей, single instance,
  загрузки, диагностика и JS-щиты.
- **Интерфейс**: `src/ui_kde.py` — KDE/Breeze и общие компоненты (вкладки,
  справка, выбор источника экрана); `src/ui_desktop.py` — нативные меню и
  строка состояния для Windows 11 и macOS.
- **Платформы**: на Linux используется системный PySide6 (нативный стиль
  Breeze) с подменой имён модулей на PyQt6; на Windows и macOS — PyQt6 в
  переносимом окружении Python 3.12 embeddable.
- **Сборка и поставка**: скрипты и Qt-мастера в `installers/linux`,
  `installers/windows`, `installers/macos`; крупные бинарные ассеты
  публикуются в GitHub Releases, а не в git.
- **Данные** хранятся только локально: на Linux — в
  `~/.local/share/ChatHub`, на Windows — в `%LOCALAPPDATA%\ChatHub`, на
  macOS — в `~/Library/Application Support/ChatHub`; приложение не имеет
  собственного сервера и не отправляет телеметрию.

### Ограничения и важные замечания

- Это **неофициальный** клиент; интерфейс и защита веб-версий Телемоста и
  MAX могут меняться, поэтому отдельные функции иногда требуют обновления.
- На Windows и macOS версия Chromium/Qt WebEngine зафиксирована (6.7.2) ради
  стабильной работы кодек-патча; отдельного пункта обновления Chromium в
  этих сборках нет — обновления выходят вместе с новой версией Chat Hub.
- H.264/AAC — проприетарные кодеки: лицензионные замечания приведены в
  разделе «Кодеки видео».
- Сборки пока не подписаны сертификатами Microsoft Authenticode и Apple
  Developer ID, поэтому SmartScreen/Gatekeeper могут показать предупреждение.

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
| `chathub-1.3.8-linux-installer.run` | Linux | `chmod +x` и запустить; мастер установит зависимости и предложит режим |
| `chathub-1.3.10-windows-installer.exe` | Windows x64 | Запустить мастер: интеграция в систему или portable. Полностью офлайн — Python/PyQt6/кодеки внутри |
| `chathub-1.3.10-windows.zip` | Windows x64 | Распаковать и запустить `setup_windows.bat` (portable, без скачивания зависимостей) |
| `chathub-1.3.10-macos-arm64.dmg` | macOS Apple Silicon | Открыть DMG, перетащить **Chat Hub** в Applications или запустить **Chat Hub Setup** (интеграция/portable) |

Рядом с файлами публикуются контрольные суммы `.sha256`.

> В релизе `v1.3.10` опубликованы Windows- и macOS-артефакты 1.3.10
> (новая иконка `icon-26`, «Открыть папку пользователя», исправление
> консольного окна после обновления Windows; для macOS — включая
> legacy-алиас `ChatHub-macOS-arm64.dmg`). Linux 1.3.8 доступен в `v1.3.8`;
> Linux-сборку 1.3.10 нужно пересобрать на Linux.

Windows-установщик и portable ZIP **не требуют интернета при установке**:
внутри уже лежат Python 3.12 embeddable, PyQt6/QtWebEngine 6.7.2 и патч
кодеков H.264/AAC. Имя установщика версионируется так же, как у Linux.

> Сборки не подписаны сертификатами Microsoft или Apple Developer ID:
> Windows SmartScreen и macOS Gatekeeper могут показать предупреждение.
> На macOS это нормально для локальной/adhoc-подписи — откройте приложение
> через правый клик → «Открыть». Инструкции: [Linux](docs/README_INSTALL.md),
> [Windows](docs/README_WINDOWS.md), [macOS](docs/README_MACOS.md).

При обновлении профили и настройки в `UserData` сохраняются. Закрытие окна
на macOS скрывает приложение в трей/строку меню; если приложение ещё
запущено, установщик сам закроет его перед копированием новой версии.

## Скриншоты

Все скриншоты сняты в изолированной песочнице с демо-профилями «Демо»,
«Работа» и «Личное» — реальные данные пользователей не используются.

| Приложение | |
|---|---|
| ![Главное окно: Телемост, несколько демо-профилей и вкладок](docs/images/screenshots/01-main-telemost.png) | ![Главное окно: вкладка MAX, вход по QR-коду](docs/images/screenshots/02-main-max.png) |
| ![Меню «Вид»: версия для ПК/мобильная, масштаб](docs/images/screenshots/03-view-menu.png) | ![Меню «Система»: справка, диагностика, журнал, автозагрузка, обновления](docs/images/screenshots/04-system-menu.png) |
| ![Меню «Профиль»: новый и удалить профиль, выход](docs/images/screenshots/05-profile-menu.png) | |

Установщик Windows (полностью офлайн, зависимости и кодеки внутри):

| | |
|---|---|
| ![Установщик: приветствие](docs/images/screenshots/06-installer-welcome.png) | ![Установщик: выбор каталога](docs/images/screenshots/07-installer-location.png) |
| ![Установщик: проверка системы](docs/images/screenshots/08-installer-check.png) | ![Установщик: режим установки, ярлыки и первый профиль](docs/images/screenshots/09-installer-options.png) |

## Кодеки видео

Официальные колёса `PyQt6-WebEngine` не содержат H.264/AAC, поэтому видео
MP4 в MAX и Телемосте без патча не воспроизводится:

- **Linux** — в пакет вшиты библиотеки ffmpeg (`libx264` и др.).
- **Windows** — встроен в установщик и portable ZIP (готовый `runtime` с
  PyQt6 6.7.1 / Qt 6.7.2 и патчем из `installers/windows/codecs/qt672-codecs.zip`).
- **macOS** — `installers/macos/codecs/qt672-macos-codecs.tar.xz` (Qt 6.7.2
  macOS Universal Fsu0413, `-DFEATURE_webengine_proprietary_codecs=ON`).

Проверка в собранном приложении:

```bash
# Windows (из папки установки)
runtime\python.exe app.py --codec-check
# macOS
"Chat Hub.app/Contents/MacOS/Chat Hub" --codec-check
# Linux (из папки приложения)
python3 app.py --codec-check
```

Ожидается строка `CODECS {... "h264_aac":"probably" ...}` и код возврата 0.
H.264/AAC — проприетарные кодеки: при распространении сборок учитывайте
лицензионные и патентные требования; подробности —
в [docs/CODECS.md](docs/CODECS.md) и README каталогов `codecs/` и `ffmpeg/`.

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
│   ├── app.py                   # логика: WebEngine, профили, приватность, диагностика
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

## Разработка с использованием ИИ

**Код, документация и скрипты сборки частично написаны с помощью
искусственного интеллекта** — ассистента OpenCode и больших языковых моделей —
под управлением, проверкой и редактурой автора проекта. ИИ-инструменты
использовались для черновиков кода, текстов, инструкций по сборке, разбора
ошибок и подготовки релизных материалов. Ответственность за итоговый код,
архитектурные решения, лицензирование и распространение несёт автор проекта;
ИИ не указан и не рассматривается как автор или правообладатель.

## Лицензия

Код проекта распространяется по лицензии **MIT** — см. [LICENSE](LICENSE).
Сторонние компоненты (Qt/PyQt6, QtWebEngine, ffmpeg, патчи кодеков Fsu0413
и др.) распространяются под собственными лицензиями; проприетарные кодеки
H.264/AAC требуют отдельного учёта при распространении.
