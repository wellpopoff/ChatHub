# ChatHub — состояние проекта для продолжения работы

Дата снимка: 30.12.2026. Версия: **1.3.10**.

Инструкция для новой сессии/агента: `AGENTS.md` (читается автоматически).

## Структура

- `src/app.py` — основная логика: WebEngine, профили, приватность, VPN, уведомления, отображение, журнал, диагностика, обновление Chromium, автообновление.
- `src/updater.py` — GitHub Releases API, версии, SHA-256, загрузка обновлений.
- `src/ui_kde.py` — интерфейс KDE Plasma 6 + общие функции (вкладки, справка, выбор источника экрана).
- `src/ui_desktop.py` — интерфейс Windows 11 / macOS; переиспользует `ui_kde`.
- `assets/` — иконки `chathub.png`, `chathub.ico`.
- `installers/linux/` — установка/запуск, Qt-мастер, сборка tar.gz и `.run`.
- `installers/windows/` — portable setup и сборка ZIP.
- `installers/macos/` — PyInstaller-спецификация и сборка `.app`/`.dmg`.
- `docs/` — пользовательская документация, инструкции по сборке/установщикам, `guides/` и `agents/`.
- `VERSION` — текущая версия пакета.
- `dist/` — только актуальные пакеты и контрольные суммы (в git не входят).
- `README.md` — публичный обзор проекта и структуры.

## GitHub и лицензия

- Репозиторий опубликован: <https://github.com/wellpopoff/ChatHub>
  (ветка `main`, remote `origin`), сайт проекта —
  <https://wellpopoff.github.io/ChatHub/>. Добавлены: `LICENSE` (MIT),
  публичный `README.md`, `CHANGELOG.md`, `CONTRIBUTING.md`, `SECURITY.md`,
  `.gitignore`, `.gitattributes`, шаблоны issue и
  `.github/workflows/ci.yml` (проверка синтаксиса Python/shell и гигиены
  репозитория). Инструкция по публикации и релизу —
  `docs/GITHUB_RELEASE.md`, заметки релизов — `docs/releases/`.
- В git хранятся только исходники, документация, скрипты и небольшие
  текстовые ассеты. Исключены через `.gitignore`: `dist/`, `build/`,
  `.venv*`, `__pycache__/`, `*.log`, `.DS_Store`, архивы кодеков
  (`installers/macos/codecs/*.tar.xz`, `installers/windows/codecs/*.zip`) и
  библиотеки `installers/linux/ffmpeg/*.so*` — они публикуются в GitHub
  Releases.
- В Release `v1.3.10` (Latest, 30.12.2026) опубликованы Linux-, Windows- и macOS-артефакты
  1.3.10 (исправление консольного окна после автообновления, иконка `icon-26`,
  новые скриншоты): `chathub-1.3.10-linux-installer.run`, `.sha256`,
  `chathub-1.3.10-linux-ffmpeg.tar.gz`, `.sha256`, `chathub-1.3.10-windows-installer.exe`,
  `.sha256`, `chathub-1.3.10-windows.zip`, `.sha256`, `chathub-1.3.10-macos-arm64.dmg`,
  `.sha256`, legacy-алиас `ChatHub-macOS-arm64.dmg` и `.sha256`. Linux-сборка 1.3.10
  собрана и опубликована 30.12.2026.
- В Release `v1.3.9` (30.12.2026) опубликованы Windows-артефакты 1.3.9 с новой иконкой `icon-26` (`chathub-1.3.9-windows-installer.exe`, `.sha256`,
  `chathub-1.3.9-windows.zip`, `.sha256`). Linux 1.3.8 — в `v1.3.8`, macOS 1.3.7 — в `v1.3.7`.
- В Release `v1.3.8` (21.12.2026) опубликованы Linux- и Windows-артефакты 1.3.8
  (`chathub-1.3.8-linux-installer.run`, `.sha256`, `chathub-1.3.8-linux-ffmpeg.tar.gz`,
  `chathub-1.3.8-windows-installer.exe`, `.sha256`, `chathub-1.3.8-windows.zip`, `.sha256`).
  Windows-сборка 1.3.8 собрана и опубликована 21.12.2026; macOS 1.3.8 нужно пересобрать на Apple Silicon.
- В Release `v1.3.7` (21.12.2026) опубликованы Linux-, macOS- и Windows-артефакты 1.3.7:
  `chathub-1.3.7-linux-installer.run`, `.sha256`, `chathub-1.3.7-linux-ffmpeg.tar.gz`,
  `chathub-1.3.7-macos-arm64.dmg`, `.sha256`, legacy-алиас `ChatHub-macOS-arm64.dmg`
  и `.sha256`, `chathub-1.3.7-windows-installer.exe`, `.sha256`, `chathub-1.3.7-windows.zip`
  и `.sha256`. Windows-сборка 1.3.7 собрана и опубликована 21.12.2026.
- В Release `v1.3.6` (20.12.2026; Windows- и macOS-сборки добавлены
  21.12.2026) опубликованы артефакты 1.3.6 для Linux, Windows и macOS
  (`chathub-1.3.6-linux-installer.run`, `chathub-1.3.6-linux-ffmpeg.tar.gz`,
  `chathub-1.3.6-windows-installer.exe`, `chathub-1.3.6-windows.zip`,
  `chathub-1.3.6-macos-arm64.dmg`, legacy-алиас `ChatHub-macOS-arm64.dmg`
  и их `.sha256`).
- В Release `v1.3.5` (16.12.2026; macOS-сборка добавлена 17.12.2026)
  опубликованы артефакты 1.3.5 для Linux, Windows и macOS, архив ffmpeg и
  кодек-патчи; SHA-256 локальных файлов совпадают с digest GitHub.
- Код проекта — MIT; сторонние компоненты (Qt/PyQt6/QtWebEngine, ffmpeg,
  кодек-патчи Fsu0413, H.264/AAC) сохраняют собственные лицензии.

## Linux

- Статус: **1.3.10 собрана и опубликована** в Release `v1.3.10` —
  `chathub-1.3.10-linux-installer.run` и `chathub-1.3.10-linux-ffmpeg.tar.gz`
  (SHA-256 установщика `90b69e14f80719109cc281c15e006ff3e1c7600176cc206f0a8f299551d824a6`); 1.3.8 — в Release `v1.3.8`
  (SHA-256 установщика `12e9b8a604cdea5ae290e300c46ac08252674f902eb14a1972d046153c8a93a7`); 1.3.6 — в Release `v1.3.6`
  (SHA-256 установщика `89a1652aec47f9949740114016e84bdb5088af410968b85d065857197cb44e7c`). Предыдущая сборка
  1.3.5 — в Release `v1.3.5`.
- Установка/обновление: `installers/linux/install_linux.sh` (проверяет и при необходимости сама ставит зависимости через `dnf`/`apt` с sudo).
- Сборка пакетов: `installers/linux/build_linux_package.sh` → `dist/chathub-<версия>-linux.tar.gz` и `.run`.
- Запуск установленного приложения: `run_linux.sh`, лог — `~/.local/share/ChatHub/chathub.log`.
- Режимы: интеграция в систему или портативная установка (`--portable`, маркер `.portable`).
- `UserData`, `.venv*`, `dist/`, `build/`, логи и крупные бинарные ассеты
  кодеков не входят в git — см. `.gitignore` и `docs/GITHUB_RELEASE.md`.

## Windows

- Portable-установка: `installers/windows/setup_windows.bat` — офлайн, распаковывает встроенный `runtime.zip` (Python 3.12 + PyQt6/QtWebEngine + кодеки) в `runtime\`; системный Python и интернет не нужны.
- Запуск: `ChatHub.exe` или `start_windows.bat`.
- Сборка ZIP: `installers/windows/build_windows_package.bat` → `dist/chathub-<версия>-windows.zip`.
- Qt-установщик: `installers/windows/installer_windows.py`, `installer_gui.py`, `build_windows_installer.bat` + `build_windows_runtime.py/.bat` → `dist\chathub-<версия>-windows-installer.exe`; режимы «интеграция»/«portable», встроенный `GUIDE.md`, полностью офлайн (внутри `runtime\runtime.zip`).
- **Плавное видео на Windows** — 15.12.2026: `--disable-gpu/--disable-gpu-compositing/--disable-software-rasterizer` теперь только на Linux; на Windows включены GPU-ускорение и `--enable-accelerated-video-decode` (иначе MP4 H.264/AAC декодировался программно и тормозил). WebGL/3D-API по-прежнему отключены.
- **Кодеки H.264/AAC** — 15.12.2026: официальные колёса `PyQt6-WebEngine` собраны без проприетарных кодеков (в 6.140.1 `canPlayType` для H.264/AAC пустой). В Windows-сборку добавлен патч `installers/windows/codecs/qt672-codecs.zip` — файлы QtWebEngine 6.7.2 из сборки Fsu0413 с `-DFEATURE_webengine_proprietary_codecs=ON`. Версии зафиксированы: `PyQt6==6.7.1`, `PyQt6-Qt6==6.7.2`, `PyQt6-WebEngine==6.7.0`, `PyQt6-WebEngine-Qt6==6.7.2`; `setup_windows.bat` и `installer_windows.py` применяют патч в `runtime\Lib\site-packages\PyQt6\Qt6`, маркер `runtime\.chathub-codecs`. Проверено: `canPlayType` → `probably`, реальный MP4 H.264+AAC проигрывается (`readyState=4`, 320×240, без ошибок). Подробности — `installers/windows/codecs/README.md`.
- Статус: **1.3.10 офлайн-сборки собраны и проверены на Windows 11 x64 (30.12.2026)**: `dist\chathub-1.3.10-windows-installer.exe` (SHA-256 `8d6572b83dc6405c5c024dd60fc795804380acbc6526b7d57bc9b2cd9b2cefdf`, ~223 МБ) и `dist\chathub-1.3.10-windows.zip` (SHA-256 `53714e48373fea6b06e2fe579698c3c088608cef9474fb10a6d08e6de5540826`, ~184 МБ). Внутри: новая иконка `icon-26` (`assets/chathub.png` 1024×1024, `assets/chathub.ico` 16–256), `create_chat_icon()` загружает иконку из комплекта, helper обновления запускает `ChatHub.exe`/`pythonw.exe` напрямую без консольного окна, `start_windows.bat` закрывает окно старого `cmd /K`-запуска. Проверено: `--check`, `--auto --portable`, `--codec-check` → все `probably` (код 0), `GUIDE.md` 1.3.10, иконки, `updater.py`, portable ZIP, юнит-тесты 37 OK (2 Linux-only skipped). Артефакты добавлены в Release v1.3.10. Предыдущая сборка 1.3.9 — в Release v1.3.9.
- Инструкции: `docs/BUILD_WINDOWS.md`, `docs/INSTALLER_WINDOWS.md`.
- Обновление Chromium: пункт «Проверить обновление Chromium…» скрыт (стек PyQt6/Qt 6.7.2 зафиксирован под кодеки H.264/AAC).

## macOS

- Статус: **macOS 1.3.10 собрана и опубликована 30.12.2026** в Release
  `v1.3.10`: `chathub-1.3.10-macos-arm64.dmg` (~341 МБ, 357 106 038 байт,
  SHA-256 `cef6f78745da8c3fbba00cee091b4b0bdfca9d0c58f0319ad1877bd1e730fa1f`) и
  legacy-алиас `ChatHub-macOS-arm64.dmg` для апдейтеров <= 1.3.5. Версия
  1.3.7 (SHA-256 `1877791311…2621`) остаётся в Release `v1.3.7`, 1.3.6 —
  в `v1.3.6`.
- Сборка только на Apple Silicon: `bash installers/macos/build_macos.command` → `dist/Chat Hub.app`, `dist/Chat Hub Setup.app` и `dist/chathub-1.3.10-macos-arm64.dmg`.
- Спецификации PyInstaller: `installers/macos/chathub.spec` (приложение) и `setup.spec` (мастер).
- Qt-мастер: `installer_macos.py` (ядро/CLI), `installer_gui.py` (QWizard), режимы «интеграция»/«portable», встроенный `GUIDE.md`; payload — `Contents/Resources/payload.zip`.
- Инструкции: `docs/BUILD_MACOS.md`, `docs/INSTALLER_MACOS.md`; для пользователя — `docs/README_MACOS.md`.
- Права микрофона/камеры/экрана прописаны в `Info.plist`.
- Подпись: локальный самоподписанный сертификат **«ChatHub Local Signing»**
  (`installers/macos/create_signing_cert.command`); без него — ad-hoc.
- `Versions` фреймворка QtWebEngine после подписи read-only, чтобы Qt не
  ломал подпись при запуске.
- При старте приложение проверяет `CGPreflightScreenCaptureAccess()` и
  запрашивает доступ к записи экрана; в диалоге выбора источника при пустом
  списке есть кнопка «Открыть настройки».
- **1.3.10 собрана 30.12.2026 на macOS 27.3.1 / arm64** во внешнем venv:
  `Chat Hub.app`, `Chat Hub Setup.app`, `chathub-1.3.10-macos-arm64.dmg`
  (357 106 038 байт, SHA-256
  `cef6f78745da8c3fbba00cee091b4b0bdfca9d0c58f0319ad1877bd1e730fa1f`),
  подпись «ChatHub Local Signing» валидна, `--codec-check` → все `probably`
  (код 0), `Chat Hub Setup --check` → 0, GUIDE/README 1.3.10, новая иконка
  `icon-26` (`chathub.png` 1024×1024, `chathub.icns`), пункт «Открыть папку
  пользователя», `updater.py` с fallback-выбором релиза. Проверены
  портативная установка/переустановка поверх read-only `Versions`/удаление,
  37 юнит-тестов; DMG и legacy-алиас опубликованы в Release `v1.3.10`.
  `updater.py --check` для 1.3.7 видит 1.3.10 и верный SHA-256, для 1.3.10 —
  актуальную версию.
- **1.3.7 собрана 21.12.2026 на macOS 27.3 / arm64** во внешнем venv:
  `Chat Hub.app`, `Chat Hub Setup.app`, `chathub-1.3.7-macos-arm64.dmg`
  (355 936 921 байт, SHA-256
  `1877791311e32f782f5e6d6a5237c8e6bafdc16a96347318480dd6d24beb2621`),
  подпись «ChatHub Local Signing» валидна, `--codec-check` → все `probably`
  (код 0), `Chat Hub Setup --check` → 0, GUIDE/README 1.3.7. Сборка
  опубликована в Release `v1.3.7` (включая legacy-алиас). Причина отчёта
  пользователя об ошибке проверки обновлений: Latest Release `v1.3.7` сначала
  содержал только Linux-ассеты; после публикации macOS DMG `updater.py --check`
  для 1.3.6 видит 1.3.7 и верный SHA-256.
- **1.3.6 собрана 21.12.2026 на macOS 27.3 / arm64** во внешнем venv
  (`CHATHUB_MACOS_VENV="$HOME/Library/Caches/chathub-macos-venv"`):
  `Chat Hub.app`, `Chat Hub Setup.app`, DMG; подпись «ChatHub Local Signing»
  валидна, `--codec-check` → все `probably` (код 0), `Chat Hub Setup --check`
  → 0, `GUIDE.md`/`README_MACOS.md` версии 1.3.6. Проверены портативная
  установка, переустановка поверх read-only `Versions`, удаление через
  `--uninstall`, 32 юнит-теста; в установщик и macOS-helper добавлено
  корректное удаление старых `.app`/бэкапов с read-only `Versions` и откат
  при ошибке `ditto`. `updater.py --check` для 1.3.5 видит 1.3.6 и
  `chathub-1.3.6-macos-arm64.dmg` с верным SHA-256.
- **1.3.5 собрана 17.12.2026 на macOS 27.3 / arm64 с тем же функционалом,
  что Linux/Windows**: автозагрузка (`LaunchAgent`), автообновление через
  GitHub Releases, кодеки H.264/AAC, режимы интеграция/portable и встроенный
  `GUIDE.md`. В `chathub.spec` включены `updater` и `autostart`;
  `installer_macos.py` удаляет LaunchAgent при деинсталляции.
  Кодек-патч: `installers/macos/codecs/qt672-macos-codecs.tar.xz` (120 МБ,
  SHA-256 `14671a9cc9e8f168f99fd63b2d54d5bc6c9ec28f2c03adca38103df15b7a7882`,
  Qt 6.7.2 macOS Universal Fsu0413, `q6_7mal` с
  `-DFEATURE_webengine_proprietary_codecs=ON`). `build_macos.command` фиксирует
  PyQt6 6.7.1 / Qt 6.7.2 / WebEngine 6.7.0 / WebEngine-Qt6 6.7.2, применяет
  патч до PyInstaller и проверяет `--codec-check` до сборки.
- Артефакты: `dist/Chat Hub.app`, `dist/Chat Hub Setup.app`,
  `dist/chathub-1.3.5-macos-arm64.dmg` (339 МБ). SHA-256 DMG:
  `50cf4300ea43ea35f81657254a9ce40959ee1840934a45f507d9e2358bcafbb4`;
  payload.zip: `7198a89089a971d83d61809d5ea466aedadfc04d1e2de414b57f191493121eac`.
  DMG и `.sha256` опубликованы в Release `v1.3.5`.
- Проверки macOS 1.3.5: версия в `Info.plist` и `VERSION` — 1.3.5; DMG
  смонтирован и проверен (0 дубликатов `* (2)`, `codesign` валиден, подпись
  «ChatHub Local Signing»); `Chat Hub --codec-check` → exit 0 у `.app`, у
  копии из DMG и портативной установки; `Chat Hub Setup --check` → exit 0;
  `--auto --portable` создаёт профиль `Main`; юнит-тесты (21) проходят;
  имя DMG версионируется как у Linux/Windows (`chathub-<версия>-macos-arm64.dmg`),
  для старых апдейтеров в Release остаётся алиас `ChatHub-macOS-arm64.dmg`;
  при запуске приложение видит версию 1.3.5 и пишет в журнал
  `Updates: latest version 1.3.5` (без ложного предложения обновиться);
  `GUIDE.md` совпадает с `docs/guides/MACOS.md`.
- Сборка идёт в локальном временном каталоге вне проекта; готовые `.app`,
  установщик и DMG копируются в `dist/` через `ditto` только после подписи
  и упаковки, после чего подпись итоговых копий проверяется, а SHA-256 DMG
  пишется в `dist/chathub-<версия>-macos-arm64.dmg.sha256` (для 1.3.6 —
  `dist/chathub-1.3.6-macos-arm64.dmg.sha256`). Для проектов в облачной
  папке окружение сборки выносится наружу через `CHATHUB_MACOS_VENV`
  (по умолчанию остаётся `.venv-macos`).
- **Важно про Yandex Disk:** облачная синхронизация папки проекта может
  со временем подменить symlink-каталоги `.framework` в распакованных
  `dist/Chat Hub.app` / `dist/Chat Hub Setup.app` на пустые папки и `* (2)`,
  из-за чего `codesign --verify` для них падает. Архивы `payload.zip` и
  `dist/chathub-1.3.5-macos-arm64.dmg` при этом остаются чистыми и валидными;
  для установки используйте DMG (внутри `.app` и `Chat Hub Setup.app`) или
  копию вне синхронизируемой папки.
- Проверено: `"Chat Hub --codec-check"` → `h264_aac: probably` (код 0) у `.app`,
  у копии из DMG и у портативной установки; при запущенном `Chat Hub`
  установка из DMG сама закрывает процесс (`Chat Hub закрыт`) и продолжается
  (`--check` показывает предупреждение, а не ошибку); `codesign --verify --deep --strict`
  для `.app` и мастера; `Chat Hub Setup.app --check` показывает кодеки
  «Готово»; портативная установка `--auto --portable` создаёт профиль и
  проверяет кодеки; мастер конструируется без блокировки на проверке кодеков.
  Подпись — локальный «ChatHub Local Signing», без notarization.
- Установщик проверяет кодеки автоматически: `--check`, фоновая проверка в
  мастере, повторная проверка установленной копии и предупреждение на
  финальной странице; при отсутствии H.264/AAC установка не блокируется.
- Исправлены ошибки установщика: `chathub_running()` больше не даёт ложных
  срабатываний на shell-команды и `--codec-check` (точное имя процесса +
  проверка аргументов); запущенный `Chat Hub Setup.app` всегда использует
  собственный payload, а не распакованный `dist/Chat Hub.app` рядом.
- Обновление при запущенном Chat Hub: проверка «Запущенный Chat Hub» больше
  не блокирует установку (предупреждение «будет закрыт автоматически»).
  Перед копированием установщик сам завершает процесс Chat Hub (`SIGTERM`,
  при необходимости `SIGKILL`) — это важно, потому что закрытие окна на macOS
  скрывает приложение в трее/строке меню, а процесс остаётся запущенным.
- Пункт «Проверить обновление Chromium…» на macOS скрыт (как и на Windows):
  QtWebEngine 6.7.2 зафиксирован вместе с патчем кодеков.
- Ручные проверки TCC, звонка MAX, демонстрации экрана и реального
  воспроизведения MP4 на целевой машине ещё нужны.

## Что уже реализовано

- Нативные интерфейсы: KDE/Breeze, Windows 11, macOS; общее меню «Система».
- «Вернуться в чат», одна встроенная «Справка» (`GUIDE.md`) во всех версиях.
- «Настройки отображения»: ПК/мобильная версия и масштаб отдельно для каждого профиля.
- Выбор источника демонстрации экрана на всех платформах (общий `choose_desktop_media`).
- Индикатор VPN в строке меню (Linux) / строке состояния (Windows/macOS).
- Установщик Linux с автоматической установкой зависимостей.
- Portable-установщик Windows и сборка macOS `.app`/`.dmg`.
- Медиаправа для попапов MAX и обновление состояния медиа для новых документов.
- Журнал `chathub.log`: сообщения JS-щита, ошибки страниц, предупреждения Qt, исключения Python.
- Меню «Система»: ZIP-диагностика, журнал; обновление Chromium скрыто на Windows/macOS (стек с кодеками зафиксирован).
- Чтение canvas разрешено (фикс звонка MAX), добавлены логи `window.open` и `createWindow`.
- MAX-аудиозвонок проверен 20.11.2026 — работает; ошибок canvas в логе нет.

## Открытые задачи

1. **Ubuntu KDE, демонстрация экрана: «нет источников»**. Установщик ставит `xdg-desktop-portal-kde`/`pipewire`; проверить после перезахода в сеанс и сравнить Wayland/X11. Состояние портала попадает в `portal.txt`.
2. **macOS 1.3.10 опубликована** в Release `v1.3.10` (DMG + legacy-алиас,
   SHA-256 совпадает; 1.3.7 — в `v1.3.7`). Осталось ручное тестирование на
   чистой ОС: установка из DMG/мастера в `/Applications` и portable, TCC
   (микрофон/камера/экран), звонок MAX, демонстрация экрана, автообновление
   1.3.7 → 1.3.10 через UI и воспроизведение реального MP4 H.264/AAC.
3. **Проверить Windows-установщик 1.3.10 на чистой VM без Python** и подписать
   артефакты (Authenticode); на macOS — подпись/notarization при наличии
   Developer ID. Сейчас macOS подписана локальным сертификатом, без
   notarization.
4. **Лицензирование кодеков H.264/AAC**: проприетарные кодеки в патчах
   Windows/macOS требуют учёта лицензионных отчислений при распространении
   (ответственность распространителя).

## Решено

- **macOS 1.3.1: кодеки H.264/AAC и проверка в установщике** — 15.12.2026.
  Собран кодек-патч `installers/macos/codecs/qt672-macos-codecs.tar.xz` из
  Qt 6.7.2 macOS Universal Fsu0413; `build_macos.command` фиксирует стек
  PyQt6 6.7.1 / Qt 6.7.2, применяет патч и проверяет `--codec-check`.
  Установщик (`installer_macos.py`/`installer_gui.py`) проверяет кодеки
  фоновым запуском `Chat Hub --codec-check`, показывает статус в `--check`
  и мастере, повторяет проверку после установки и предупреждает на финальной
  странице, не блокируя установку. Пункт обновления Chromium на macOS скрыт.
  Проверены `.app`, DMG, подпись, `--check`, портативная установка.
- **Windows/macOS: нативные версии** — 1.2.0. `ui_desktop.py`, portable-установщик Windows, `chathub.spec` для macOS.
- **Windows portable: `ModuleNotFoundError: ui_desktop`** — 1.2.1. `python312._pth` включает изолированный режим, каталог скрипта не попадал в `sys.path`. Теперь `app.py` добавляет его сам, а `setup_windows.bat` проверяет наличие файлов.
- **Windows-установщик: ложный успех** — 1.2.2. Проверяются код `csc.exe`, наличие `ChatHub.exe`, код PowerShell и ярлыки; `--setup-windows` возвращает код 1 при ошибке. Плюс TLS 1.2/`-UseBasicParsing`, проверка `_pth`, `runtime`, 64-битной Windows, запущенного ChatHub и администратора, MessageBox в лаунчере, очистка `QT_*`/`PYTHON*`, строгая сборка ZIP с верхней папкой и `.sha256`.
- **Wayland: фиктивный список источников демонстрации экрана** — 1.2.3. На Wayland Qt WebEngine отдаёт по одному фиктивному экрану/окну, реальный выбор делегирован xdg-desktop-portal (QTBUG-140239). Теперь ChatHub сначала спрашивает «Весь экран / Отдельное окно», затем системный диалог KDE выбирает источник. Лишние системные диалоги на Qt 6.11.2 — QTBUG-151340, исправлен в Qt 6.11.3+/6.13.
- **Qt-установщик для Linux** — 1.3.0. `installer_linux.py` (ядро/CLI), `installer_gui.py` (мастер), `installer_bootstrap.sh`, self-extracting `.run`. Мастер проверяет систему, ставит недостающие пакеты через pkexec, даёт выбрать каталог и режим (интеграция/portable), обновляет с сохранением `UserData`, создаёт профиль. CLI: `--check`, `--auto`, `--text`, `--portable`. Встроенное руководство: `docs/guides/LINUX.md` → `GUIDE.md`.
- **Встроенные руководства** — `docs/guides/{LINUX,WINDOWS,MACOS}.md`; во всех версиях один пункт «Система → Справка» открывает `GUIDE.md`; установщик Linux/Windows/macOS содержит тот же гайд. Старый краткий `HELP_HTML` удалён.
- **Кодеки видео** — 1.3.1. Linux: ffmpeg вшит в пакет. Windows и macOS: Qt 6.7.2 Fsu0413 с `-DFEATURE_webengine_proprietary_codecs=ON` (`installers/windows/codecs/qt672-codecs.zip`, `installers/macos/codecs/qt672-macos-codecs.tar.xz`), `--codec-check` возвращает `h264_aac: probably`.
- **Версия 1.3.10: консоль после обновления и новые скриншоты** — 30.12.2026. Helper обновления Windows запускает `ChatHub.exe`/`pythonw.exe` напрямую вместо `start_windows.bat` через `start`/`cmd /K`; `start_windows.bat` закрывает окно старого helper-запуска. Скриншоты в `docs/images/screenshots/` пересняты с иконкой `icon-26` в изолированной песочнице с демо-профилями. Windows-сборка 1.3.10 собрана и опубликована в Release v1.3.10; macOS-сборка 1.3.10 собрана и опубликована 30.12.2026 (DMG + legacy-алиас, иконка `icon-26`, «Открыть папку пользователя», fallback в `updater.py`); Linux-сборка 1.3.10 собрана и опубликована 30.12.2026 (иконка `icon-26`, «Открыть папку пользователя», fallback в `updater.py`).
- **Версия 1.3.9: новая иконка приложения** — 30.12.2026. Заменена иконка на набор `icon-26` (`assets/chathub.png` 1024×1024, `assets/chathub.ico` 16–256, иконка сайта и `favicon.ico`); `create_chat_icon()` загружает иконку из комплекта и не перерисовывает файлы при запуске. Windows-сборка 1.3.9 собрана и опубликована в Release v1.3.9; Linux/macOS 1.3.9 — пересобрать на целевых ОС.
- **Версия 1.3.8: «Открыть папку пользователя»** — 21.12.2026. В меню «Система» добавлен пункт открытия `UserData` в файловом менеджере (Linux/Windows/macOS), обновлены документация и гайды; Linux- и Windows-пакеты 1.3.8 собраны и опубликованы в Release v1.3.8 (macOS 1.3.8 — на Apple Silicon).
- **Версия 1.3.7: Linux, Windows и macOS** — 21.12.2026. Синхронизированы правки `src/app.py` из 1.3.6 (владение страницей/очистка профиля/`sys.excepthook`), Linux-helper удаляет `temp_dir` обновления; документация и гайды обновлены до 1.3.7; Linux-, Windows- и macOS-пакеты 1.3.7 собраны и опубликованы в Release v1.3.7. `updater.py` ищет ближайший более новый релиз с asset для текущей ОС, если в Latest его нет, и возвращает «актуально», если подходящего релиза нет — устранена ошибка «Не удалось проверить обновления» на Windows при Latest без Windows-сборки; добавлены тесты fallback.
- **Версия 1.3.6: исправление зависаний** — 20.12.2026. Исправлено падение renderer-процесса QtWebEngine (автоперезагрузка вкладки, до 3 падений за 5 минут), подавлен шум `preloaded` в журнале, уточнена подсказка ошибки обновлений, исправлена проверка автозагрузки Windows. `VERSION` 1.3.6; Linux-, Windows- и macOS-пакеты собраны и опубликованы в Release v1.3.6. 21.12.2026 по итогам ревью исправлены: валидация каталога и деинсталлятор Windows, кириллица в путях helper-обновления Windows, удаление страниц/истории падений при удалении профиля, журнал и восстановление в macOS-helper обновления, `sys.excepthook` при `pythonw.exe`, проверка патча кодеков в runtime и ошибка проверки системы в мастере; Windows-сборки 1.3.6 пересобраны и переопубликованы; затем macOS 1.3.6 собрана и опубликована (включая фикс удаления read-only `Versions` в установщике/апдейтере).
- **Версия 1.3.5: автозагрузка** — 16.12.2026. `src/autostart.py`, пункт «Система → Запуск вместе с системой» в `ui_kde.py`/`ui_desktop.py`, обработчики в `app.py`, упаковка Linux/Windows/macOS, удаление записей при деинсталляции, тесты `tests/test_autostart.py`. `VERSION` 1.3.5; Linux-пакеты 1.3.5 собраны; Release v1.3.5 с Linux asset’ами опубликован.
- **Версия 1.3.4** — 16.12.2026. Аудит: ruff/pyflakes/compileall/bash -n — чисто, ошибок не выявлено. `VERSION` 1.3.4; Linux-пакеты 1.3.4 собраны; Release v1.3.4 с Linux asset’ами опубликован; mock e2e 1.3.3 → 1.3.4 (SHA-256, установка, `UserData`) пройден. Локальная 1.3.3 не трогалась.
- **Версия 1.3.2 и проверка автообновления** — 16.12.2026. `VERSION` 1.3.2; Linux-пакеты 1.3.2 собраны. Механизм обновления проверен end-to-end на mock GitHub API: 1.3.1 → проверка релиза v1.3.2 → выбор asset → SHA-256 → загрузка → установка `.run --auto` → `UserData` сохранён, версия 1.3.2. Репозиторий исправлен на реальный `wellpopoff/ChatHub` (Release v1.3.1); для реальной проверки 1.3.1→1.3.2 нужен Release `v1.3.2` с asset’ами. Улучшено сообщение 404, добавлена настройка `updates/repo`.
- **Автообновление через GitHub Releases** — 1.3.1. `src/updater.py` проверяет `releases/latest` репозитория `wellpopoff/ChatHub`, сравнивает версию, выбирает asset по ОС, проверяет SHA-256, скачивает с прогрессом. В приложении: автопроверка через 12 сек и раз в 24 часа, пункт «Система → Проверить обновления…», диалог «Обновить/Позже/Пропустить», helper для Linux/Windows/macOS. Документация: `docs/UPDATER.md`.
- **Версия 1.3.1** — 15.12.2026. Поднята версия, обновлены инструкции сборки Windows/macOS, единая «Справка», в Linux вшиты кодеки ffmpeg (включая `libx264`), Windows и macOS 1.3.1 пересобраны с кодеками H.264/AAC.
- **Портативный режим и паритет экрана** — 1.3.0. Маркер `.portable`/`CHATHUB_DATA_DIR` переносит `UserData`, `config`, журнал и кэши внутрь папки; `run_linux.sh` изолирует HOME. Выбор источника экрана подключён на Windows/macOS через общий `choose_desktop_media`.
- **Windows/macOS: «Вернуться в чат» отдельным пунктом** — 1.3.0. В `ui_desktop.py` действие вынесено из меню «Вид» в отдельный кликабельный пункт строки меню: «Профиль | Вернуться в чат | Вид | Безопасность | Система».
- **Вшитые кодеки ffmpeg** — 1.3.0. В `installers/linux/ffmpeg/` включены `libavcodec-freeworld` и совместимые `libavformat/libavutil/libswresample/libswscale` + зависимости. `run_linux.sh`/`start_linux.sh` подключают их через `LD_LIBRARY_PATH`; установщик копирует каталог `ffmpeg/`. Видео H.264/AAC воспроизводится без системных кодеков.
- **MAX, аудиозвонок: «неизвестная ошибка»** — 1.1.4. Причина: `--disable-reading-from-canvas` ломал `toDataURL()`/`captureStream()`. Флаг убран, звонок проверен.
- **macOS 1.3.0: сборка `.app`/`.dmg` и Qt-мастер** — 05.12.2026. Собраны
  `Chat Hub.app`, `Chat Hub Setup.app`, DMG. Мастер: проверки macOS/arm64/
  payload/подпись/карантин/запущенный Chat Hub/место, режимы интеграция
  (`/Applications` или `~/Applications`) и portable (`Portable.command`,
  `data/`), первый профиль, встроенное руководство. CLI: `--check`,
  `--auto`, `--portable`, `--uninstall`.
- **macOS/Windows 1.3.0: падение при запуске** — 05.12.2026.
  `AttributeError: module 'ui_desktop' has no attribute 'reset_tabs'`.
  `ui_desktop.py` теперь реэкспортирует `reset_tabs` и `add_tab` из `ui_kde`.
- **macOS: битая раскладка QtWebEngineCore.framework** — 05.12.2026.
  В колесе PyQt6 6.14 есть пустой `Versions/Resources`, PyInstaller выбирал
  его вместо `A`, Helpers/Resources оказывались не там, верхние симлинки
  вели в никуда, `codesign --verify --deep` падал. `build_macos.command`
  удаляет пустышку перед сборкой и проверяет `Helpers/QtWebEngineProcess`
  и подпись после неё.
- **macOS: bundle id и подпись** — 05.12.2026. Приложение снова собирается
  с `ru.chathub.desktop` (как 1.2.0), мастер — `ru.chathub.setup`.
  QtWebEngine при первом запуске создаёт пустой `Versions/Resources`, после
  чего `codesign --verify` запускавшейся копии может ругаться; на запуск не
  влияет, сборка и DMG до первого запуска валидны.
- **macOS 1.3.0: запись экрана и TCC** — 05.12.2026. Симптом: сайт писал
  «у браузера нет доступа», в настройках Chat Hub был выключен Screen
  Recording. Добавлены: проверка `CGPreflightScreenCaptureAccess()` при
  старте, системный запрос `CGRequestScreenCaptureAccess()`, подсказка и
  кнопка «Открыть настройки» в диалоге выбора источника, запись состояния в
  `chathub.log` и `screen.txt` в диагностике.
- **Стабильная подпись macOS** — 05.12.2026. Сертификат
  «ChatHub Local Signing» (`create_signing_cert.command`), `build_macos.command`
  подписывает им приложение и мастер; каталог `Versions` QtWebEngine
  делается read-only, чтобы Qt не создавал `Versions/Resources` и не ломал
  подпись. TCC-разрешения переживают пересборки.

## Быстрая проверка Linux

```bash
cd ChatHub
bash installers/linux/build_linux_package.sh
# или установка из dist:
tar -xzf dist/chathub-1.3.5-linux.tar.gz -C /tmp
cd /tmp/chathub-1.3.5-linux
bash install_linux.sh
```

Версия 1.3.5: Linux-, Windows- и macOS-пакеты собраны и опубликованы в
Release `v1.3.5` (см. `dist/` и
<https://github.com/wellpopoff/ChatHub/releases/tag/v1.3.5>).
Обновление 1.3.4 → 1.3.5 проверено на Linux через mock GitHub API и
опубликованный Release `v1.3.5`. macOS 1.3.5 (Apple Silicon) собрана
17.12.2026, подписана локальным сертификатом «ChatHub Local Signing» и
добавлена в релиз; ручные проверки TCC/звонков/экрана/реального видео ещё
нужны. Инструкции: `docs/BUILD_WINDOWS.md`, `docs/BUILD_MACOS.md`,
`docs/INSTALLER_WINDOWS.md`, `docs/INSTALLER_MACOS.md`.
