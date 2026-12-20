# История изменений

Все заметные изменения проекта Chat Hub. Формат основан на
[Keep a Changelog](https://keepachangelog.com/ru/1.1.0/), версии — по
[Semantic Versioning](https://semver.org/lang/ru/).

## [1.3.6] — 2026-12-20

### Исправлено

- «Зависание» после падения renderer-процесса QtWebEngine: вкладка
  автоматически перезагружается после аварийного завершения страницы
  (не более 3 падений за 5 минут, чтобы не зациклить перезагрузку).
- Шумные предупреждения `preloaded using link preload but not used` больше
  не забивают журнал.
- В диалоге ошибки проверки обновлений подсказка про интернет показывается
  только при сетевой ошибке, а не при 403/rate limit GitHub API.
- Проверка автозагрузки Windows корректно сравнивает команду в реестре.

## [1.3.5] — 2026-12-16

### Добавлено

- Пункт меню «Система → Запуск вместе с системой» (галочка автозагрузки)
  в Linux, Windows и macOS.
- Модуль `src/autostart.py`: автозагрузка через `.desktop` в
  `~/.config/autostart` (Linux), `HKCU\...\Run` (Windows) и
  `LaunchAgent` в `~/Library/LaunchAgents` (macOS).
- Удаление записей автозагрузки при удалении приложения на всех ОС.
- Тесты `tests/test_autostart.py` для Linux и логики команд Windows/macOS.

### Изменено

- Версия поднята до 1.3.5.
- `autostart.py` включён в Linux/Windows/macOS пакеты и установщики.
- macOS 1.3.5 (Apple Silicon, `.app`/`Chat Hub Setup.app`/DMG) собрана
  17.12.2026 с автозагрузкой, автообновлением и кодеками H.264/AAC;
  DMG переименован в `chathub-1.3.5-macos-arm64.dmg` (версия в имени, как у
  Linux/Windows) и опубликован в Release `v1.3.5`; для старых апдейтеров
  оставлен legacy-алиас `ChatHub-macOS-arm64.dmg`.
- Исправлено определение установленной версии в macOS-бандле
  (`updater.read_version` читает `Contents/Resources/VERSION`), чтобы
  автообновление не предлагало установить ту же версию 1.3.5.
- Восстановлен отсутствовавший `installers/windows/installer_windows.py`
  (из конфликтной копии) и обновлён под состав пакета.

## [1.3.4] — 2026-12-16

### Изменено

- Версия поднята до 1.3.4 для проверки автообновления 1.3.3 → 1.3.4.
- Повторный аудит кода: `ruff` (F/B/E9), `pyflakes`, `compileall`,
  `bash -n` — ошибок не выявлено.
- Пересобраны Linux-пакеты и опубликован GitHub Release `v1.3.4`.

## [1.3.3] — 2026-12-16

### Исправлено

- `src/app.py`: добавлен отсутствующий импорт `Path` — без него helper
  обновления падал после загрузки файла (`NameError: name 'Path' is not defined`).
- `src/updater.py`: исправлено определение локальной версии для
  `User-Agent` в установленной копии (`VERSION` рядом с `updater.py`).
- `src/app.py`: настройка `updates/repo` читается в главном потоке,
  сообщение об ошибке проверки больше не предлагает проверять интернет
  при 404/отсутствии релиза.
- Убраны неиспользуемые импорты в установщиках и `updater.py`.

### Изменено

- Версия поднята до 1.3.3.

## [1.3.2] — 2026-12-16

### Изменено

- Версия поднята до 1.3.2 для проверки автообновления 1.3.1 → 1.3.2.
- Обновлены инструкции релиза, сборки и автообновления под 1.3.2.
- Проверен механизм автообновления: GitHub Releases API, выбор asset,
  SHA-256, загрузка и helper установки на Linux.

## [1.3.1] — 2026-12-15

### Добавлено

- Встроенная справка `GUIDE.md` во всех версиях и установщиках; пункт меню
  «Система → Справка» открывает подробное руководство для текущей ОС.
- Поддержка видео MP4 (H.264/AAC):
  - Linux — в пакет вшиты библиотеки ffmpeg (`libavcodec-freeworld`,
    `libx264` и зависимости);
  - Windows — кодек-патч `installers/windows/codecs/qt672-codecs.zip`
    (Qt 6.7.2 Fsu0413, `-DFEATURE_webengine_proprietary_codecs=ON`);
  - macOS — кодек-патч `installers/macos/codecs/qt672-macos-codecs.tar.xz`
    (Qt 6.7.2 macOS Universal Fsu0413).
- Проверка кодеков `Chat Hub --codec-check`: возвращает `CODECS {...}` и код
  0 при поддержке H.264/AAC.
- Установщик macOS проверяет кодеки автоматически (в `--check`, мастере и
  после установки) и предупреждает, если сборка без H.264/AAC.

### Изменено

- Стек PyQt6/QtWebEngine для сборок Windows и macOS зафиксирован:
  `PyQt6==6.7.1`, `PyQt6-Qt6==6.7.2`, `PyQt6-WebEngine==6.7.0`,
  `PyQt6-WebEngine-Qt6==6.7.2`.
- Пункт «Проверить обновление Chromium…» скрыт на Windows и macOS:
  обновления Chromium выходят вместе с новой версией Chat Hub.
- На Windows включены GPU-ускорение и аппаратное декодирование видео.
- Сборка macOS идёт во временном каталоге вне папки проекта, готовые
  артефакты копируются в `dist/` после подписи и упаковки; SHA-256 DMG
  записывается автоматически. Для облачных папок добавлена переменная
  `CHATHUB_MACOS_VENV`.

### Исправлено

- macOS: установщик больше не считает запущенным Chat Hub из-за shell-команд
  или параллельного `--codec-check`; проверка ищет точное имя процесса и
  проверяет аргументы.
- macOS: `Chat Hub Setup.app` всегда использует собственный payload, а не
  распакованный `dist/Chat Hub.app` рядом.
- macOS: если окно Chat Hub закрыто крестиком (процесс остался в трее/строке
  меню), установщик сам завершает его перед обновлением, а не блокирует
  установку.
- Windows: исправлены случаи, когда видео в чатах тормозило из-за
  программного декодирования.

## [1.3.0] — 2026-12-05

### Добавлено

- Qt-установщик для Linux (`install_linux.py`, `installer_gui.py`,
  self-extracting `.run`): проверка и установка зависимостей через `pkexec`,
  выбор каталога, обновление с сохранением `UserData`, первый профиль.
- Qt-мастер для Windows (`ChatHubSetup.exe`) и macOS (`Chat Hub Setup.app`)
  с режимами «интеграция в систему» и «portable», встроенным `GUIDE.md`.
- Портативный режим: маркер `.portable` (Linux/Windows) и `CHATHUB_DATA_DIR`
  (macOS) переносят `UserData`, `config`, журнал и кэши внутрь папки.
- Нативные интерфейсы Windows 11 и macOS (`src/ui_desktop.py`).
- Пункт «Вернуться в чат» вынесен отдельно в строку меню Windows/macOS.
- Выбор источника демонстрации экрана через `desktopMediaRequested` на всех
  платформах, включая Wayland/xdg-desktop-portal.
- В сборку Linux включены библиотеки ffmpeg.

## [1.2.3]

### Исправлено

- Wayland: Qt WebEngine отдаёт фиктивные источники демонстрации экрана.
  Chat Hub сначала спрашивает «Весь экран / Отдельное окно», затем выбор
  выполняет системный диалог xdg-desktop-portal.

## [1.2.2]

### Исправлено

- Windows-установщик больше не показывает ложное
  «Setup finished successfully!»: проверяются коды возврата `csc.exe` и
  PowerShell, наличие `ChatHub.exe` и ярлыков. Добавлены проверки TLS 1.2,
  `python312._pth`, `import site`, архитектуры и запущенного ChatHub.

## [1.2.1]

### Исправлено

- Windows portable: `ModuleNotFoundError: No module named 'ui_desktop'` —
  `app.py` сам добавляет каталог скрипта в `sys.path`.

## [1.2.0]

### Добавлено

- Нативные версии для Windows и macOS: `src/ui_desktop.py`, PyInstaller
  `chathub.spec` для macOS `.app`/`.dmg`, portable-установщик Windows со
  скачиванием Python embeddable и PyQt6/QtWebEngine в `runtime\`.

## [1.1.4]

### Исправлено

- MAX: аудиозвонок завершался с «неизвестная ошибка» (`SecurityError:
  Canvas is not origin-clean`) из-за флага `--disable-reading-from-canvas`.
  Флаг убран, чтение canvas разрешено.

### Добавлено

- Логи `ChatHub window.open` / `ChatHub createWindow`, архив диагностики
  (журнал, звук, сеть, портал, состояние страницы).

---

Подробная история решений и текущие задачи — в [PROJECT_STATE.md](PROJECT_STATE.md)
и [AGENTS.md](AGENTS.md).
