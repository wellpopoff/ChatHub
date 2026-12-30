# ChatHub — инструкция для агента (продолжение работы)

Этот файл читается автоматически при открытии папки в OpenCode. Если история
диалога недоступна — начни с `PROJECT_STATE.md` и этого файла.

История текущего чата не переносится автоматически: весь нужный контекст
собран в этих двух файлах и в коде проекта.

## Если проект открыт на Windows или macOS

- **Windows:** сначала прочитай `docs/agents/AGENT_WINDOWS.md`.
- **macOS:** сначала прочитай `docs/agents/AGENT_MACOS.md`.
- Если пользователь приложил один из этих файлов в чат — выполняй его как
  основное задание: сборка актуальной версии, Qt-установщик, встроенное
  руководство, тесты и отчёт.
- Общие требования: `docs/FEATURE_PARITY.md`, `docs/BUILD_WINDOWS.md`,
  `docs/BUILD_MACOS.md`, `docs/INSTALLER_WINDOWS.md`,
  `docs/INSTALLER_MACOS.md`.

## Что за проект

ChatHub — Linux-приложение (KDE Plasma 6) для работы с веб-версиями
**Яндекс Телемост** и **MAX** в одном окне: профили, вкладки, приватность,
уведомления, обход TUN/VPN, выбор источника демонстрации экрана.

Текущая версия: **1.3.10**.

## Структура и где находятся файлы

- `src/app.py` — вся логика: WebEngine, профили, JS-щиты приватности, VPN, автообновление,
  уведомления, загрузки, single instance, настройки отображения, журнал,
  диагностика, обновление Chromium.
- `src/ui_kde.py` — интерфейс KDE/Breeze и общие платформонезависимые
  элементы (вкладки, справка, выбор источника демонстрации экрана).
- `src/updater.py` — проверка GitHub Releases, сравнение версий, SHA-256, загрузка обновлений.
- `src/ui_desktop.py` — интерфейс Windows 11 / macOS; переиспользует
  общие части `ui_kde.py`, включая `choose_desktop_media`.
- `assets/chathub.png`, `assets/chathub.ico` — иконки.
- `installers/linux/` — `install_linux.sh`, `update_linux.sh`,
  `uninstall_linux.sh`, `start_linux.sh`, `run_linux.sh`, Qt-мастер
  (`installer_linux.py`, `installer_gui.py`, `installer_bootstrap.sh`),
  сборка `build_linux_package.sh` / `build_linux_installer.sh`.
- `installers/windows/` — `setup_windows.bat`, `start_windows.bat`,
  `build_windows_package.bat` (portable ZIP).
- `installers/macos/` — `build_macos.command`, `chathub.spec`,
  `setup.spec`, `installer_macos.py`, `installer_gui.py`,
  `codecs/qt672-macos-codecs.tar.xz` (патч H.264/AAC), `setup_macos.sh`,
  `start_macos.command`.
- `docs/` — `README_INSTALL.md`, `README_WINDOWS.md`, `README_MACOS.md`,
  `FUNCTIONALITY.md`, `USER_GUIDE.md`, `BUILD_LINUX.md`,
  `BUILD_WINDOWS.md`, `BUILD_MACOS.md`, `INSTALLER_WINDOWS.md`,
  `INSTALLER_MACOS.md`, `FEATURE_PARITY.md`.
- `docs/guides/` — `LINUX.md`, `WINDOWS.md`, `MACOS.md`: подробное
  руководство, встроенное в приложение и установщик.
- `docs/agents/` — `AGENT_WINDOWS.md`, `AGENT_MACOS.md`: готовые задания
  для запуска агента на целевой системе.
- `docs/GITHUB_RELEASE.md`, `docs/releases/` — публикация на GitHub и
  заметки релизов.
- `.github/workflows/ci.yml` — проверка синтаксиса Python/shell.
- `README.md`, `CHANGELOG.md`, `CONTRIBUTING.md`, `SECURITY.md`, `LICENSE`
  (MIT) — публичная документация и лицензия.
- `VERSION` — версия пакета.
- `dist/` — локальные готовые пакеты и контрольные суммы (в git не входят).
- `PROJECT_STATE.md` — краткое состояние и открытые задачи.

Репозиторий не содержит `UserData`, `.venv*`, `dist/`, `build/`, логов и
крупных бинарных ассетов кодеков — они исключены через `.gitignore` и
публикуются в GitHub Releases (см. `docs/GITHUB_RELEASE.md`). Репозиторий
опубликован: <https://github.com/wellpopoff/ChatHub>, remote `origin`, ветка
`main`; сайт проекта — <https://wellpopoff.github.io/ChatHub/>. Последний
релиз — `v1.3.10` (Linux, Windows и macOS 1.3.10: консоль после обновления,
иконка `icon-26`, «Открыть папку пользователя», fallback в `updater.py`; для
старых macOS-апдейтеров в `v1.3.10` есть legacy-алиас
`ChatHub-macOS-arm64.dmg`).

## Важные архитектурные решения

- Linux использует **системный PySide6** (не pip-пакет): только он даёт
  нативный Breeze/Plasma. В `app.py` PySide6 динамически подменяет PyQt6
  в `sys.modules`; `ui_kde.py` импортирует имена PyQt6.
- Windows/macOS используют **PyQt6** и нативный интерфейс `ui_desktop.py`
  (Qt-стиль `windows11` на Windows, системный стиль и меню на macOS).
  `ui_desktop.py` переиспользует платформонезависимые части `ui_kde.py`.
- Windows-версия **портативная и офлайн**: `setup_windows.bat` и
  `chathub-<версия>-windows-installer.exe` распаковывают встроенный
  `runtime.zip` (Python 3.12, PyQt6/QtWebEngine, кодеки) в `runtime\` рядом с
  приложением. Системный Python и интернет не требуются.
- Установщики (Linux, Windows, macOS) должны предлагать два режима:
  **с интеграцией в систему** (ярлыки/меню/команда) и **полностью
  портативный** (только папка приложения). На Linux маркер `.portable`
  переключает `UserData`, `config` и журнал внутрь папки; на macOS для этого
  используется `CHATHUB_DATA_DIR`.
- Настройки отображения (ПК/мобильный + масштаб) хранятся **отдельно для
  каждого профиля** в `QSettings` (`profiles/<имя>/desktop_view`, `zoom`).
  При смене режима перезагружаются все вкладки активного профиля.
- Индикатор VPN: на Linux — в правом углу строки меню, на Windows/macOS —
  в нативной строке состояния.
- Установщик Linux сам проверяет/ставит зависимости (Python 3.10+,
  PySide6/QtWebEngine 6.7+, venv, pkexec, KDE portal, PipeWire) и предлагает
  режим интеграции или портативной установки. Qt-мастер:
  `installers/linux/installer_linux.py` + `installer_gui.py`.

## Что уже реализовано

- Нативные интерфейсы: KDE/Breeze, Windows 11 и macOS.
- Общее меню «Система»: справка, диагностика, журнал. Пункт «Проверить
  обновление Chromium…» скрыт на Windows и macOS: QtWebEngine 6.7.2
  зафиксирован с патчем кодеков H.264/AAC.
- Скрытая по умолчанию панель инструментов.
- Встроенная справка (немодальное окно).
- Выбор источника демонстрации экрана через `desktopMediaRequested` на всех
  платформах: общий `choose_desktop_media` из `ui_kde.py`; на Wayland
  учитывается делегирование xdg-desktop-portal.
- «Версия для ПК / Мобильная версия» и масштаб для каждого профиля.
- Автозагрузка: пункт «Система → Запуск вместе с системой» (`src/autostart.py`).
- Индикатор VPN в строке меню / строке состояния.
- Установщик/пакеты Linux с авто-зависимостями.
- Portable-установщик Windows и сборка macOS `.app`/`.dmg`/`Chat Hub Setup.app`.
- Инструкции по сборке и Qt-установщикам: `docs/BUILD_LINUX.md`,
  `docs/BUILD_WINDOWS.md`, `docs/BUILD_MACOS.md`,
  `docs/INSTALLER_WINDOWS.md`, `docs/INSTALLER_MACOS.md`.
- Медиаправа для попапов MAX, обновление медиасостояния для новых документов.
- Журнал `chathub.log`: сообщения JS-щита (`ChatHub ...`), ошибки страниц,
  предупреждения Qt, необработанные исключения Python.
- Меню «Система» и трей: «Собрать диагностику…» (ZIP с журналом,
  звуком, сетью, порталом и состоянием страницы) и «Открыть журнал».
- В 1.1.4 разрешено чтение canvas (иначе звонок MAX падал на
  `toDataURL`/`captureStream`) и добавлен лог `ChatHub window.open` /
  `ChatHub createWindow`. Звонок MAX проверен 20.11.2026 — работает.

## Открытые задачи (на чём остановились)

1. **Ubuntu KDE: «нет источников» при демонстрации экрана.**
   - Установщик теперь ставит `xdg-desktop-portal-kde`/`pipewire` и warns.
   - Проверить после перезахода в сеанс; сравнить Wayland и X11.
   - В диалоге выбора теперь есть диагностическая подсказка при пустом
     списке и динамическое обновление, если источники появились позже.
   - В 1.1.3 архив диагностики содержит `portal.txt` (busctl, systemctl,
     пакеты портала) — его достаточно для разбора.

## История решённых проблем

- **Windows/macOS: нативные версии** — 1.2.0. Добавлен `ui_desktop.py`
  (Windows 11 / macOS), portable-установщик Windows со скачиванием Python
  и PyQt6/QtWebEngine в `runtime\`, `chathub.spec` для `.app`/`.dmg`.
- **Windows portable: `ModuleNotFoundError: No module named 'ui_desktop'`** —
  1.2.1. `python312._pth` включает изолированный режим, поэтому каталог
  скрипта не попадал в `sys.path`. Теперь `app.py` добавляет его сам, а
  `setup_windows.bat` проверяет наличие всех файлов до запуска.
- **Wayland: демонстрация экрана** — 1.2.3. Qt WebEngine на Wayland отдаёт
  по одному фиктивному экрану/окну, реальный выбор делает xdg-desktop-portal
  (QTBUG-140239). ChatHub теперь сначала спрашивает «Весь экран / Отдельное
  окно», затем системный диалог KDE выбирает конкретный источник. Лишние
  системные диалоги на Qt 6.11.2 — QTBUG-151340, исправлен в Qt 6.11.3+/6.13.
  Правка только Linux (`ui_kde.py`), пакеты Windows/macOS 1.2.3 не собраны.
- **Qt-установщик для Linux** — 1.3.0. `installer_linux.py` (ядро и CLI),
  `installer_gui.py` (мастер на PySide6), `installer_bootstrap.sh`
  (подготовка PySide6), self-extracting `*.run`. Мастер: проверка системы,
  установка недостающих пакетов через pkexec, выбор каталога, обновление
  с сохранением `UserData`, ярлыки, первый профиль. CLI: `--check`,
  `--auto`, `--text`. Сборка: `build_linux_installer.sh`.
- **Windows-установщик: ложное «Setup finished successfully!»** — 1.2.2.
  `setup_windows_integration()` теперь возвращает статус: проверяются код
  возврата `csc.exe`, наличие `ChatHub.exe`, код PowerShell и созданные
  ярлыки. `app.py --setup-windows` завершается с кодом 1 при ошибке, и
  `setup_windows.bat` больше не пишет об успехе. Дополнительно: TLS 1.2 и
  `-UseBasicParsing`, проверка `python312._pth` и `import site`, проверка
  удаления/создания `runtime`, 64-битной Windows, запущенного ChatHub,
  запуска от администратора, `pythonw.exe` после установки; пути в
  PowerShell передаются через переменные окружения; `csc` запускается с
  `cwd` приложения; лаунчер показывает MessageBox, если нет `app.py` или
  `runtime\pythonw.exe`; `start_windows.bat` очищает `QT_*`/`PYTHON*`;
  `installers\windows\build_windows_package.bat` падает при отсутствии файлов, кладёт файлы в
  папку `chathub-<версия>-windows` и пишет `.sha256`.
- **Windows/macOS: «Вернуться в чат» отдельным пунктом** — 1.3.0. В `ui_desktop.py` действие вынесено из меню «Вид» в отдельный пункт строки меню: «Профиль | Вернуться в чат | Вид | Безопасность | Система». На macOS нативная строка меню показывает только выпадающие меню, поэтому там это отдельное верхнее меню с одноимённым пунктом.
- **macOS 1.3.1: аудит сборки и установщика** — 15.12.2026. `chathub_running()`
  ищет процесс по точному имени `Chat Hub` и проверяет аргументы (не даёт
  ложных срабатываний на shell-команды и `--codec-check`); проверка
  запущенного Chat Hub не блокирует установку — мастер сам завершает процесс
  перед копированием (`quit_chathub()`, SIGTERM/SIGKILL), в т.ч. если окно
  закрыто крестиком и приложение скрыто в трее; запущенный
  `Chat Hub Setup.app` всегда использует собственный payload; сборка идёт в
  локальном временном каталоге вне проекта, готовые артефакты копируются в
  `dist/` через `ditto` после подписи/упаковки и проверяются `codesign`;
  SHA-256 DMG пишется автоматически. Для папок в облачной синхронизации
  добавлен `CHATHUB_MACOS_VENV` (вынести `.venv-macos` наружу). Yandex Disk
  может портить symlink-раскладку уже распакованных `.app` в `dist/` —
  надёжный артефакт для установки — `dist/chathub-1.3.10-macos-arm64.dmg` и
  `payload.zip` внутри мастера.
- **macOS 1.3.1: кодеки H.264/AAC и проверка в установщике** — 15.12.2026.
  Собран `installers/macos/codecs/qt672-macos-codecs.tar.xz` (SHA-256
  `14671a9cc9e8f168f99fd63b2d54d5bc6c9ec28f2c03adca38103df15b7a7882`) из
  Qt 6.7.2 macOS Universal Fsu0413. `build_macos.command` фиксирует
  PyQt6 6.7.1 / Qt 6.7.2 / WebEngine 6.7.0, применяет патч в `.venv-macos`
  до PyInstaller и проверяет `--codec-check`. Установщик проверяет кодеки
  фоновым запуском `Chat Hub --codec-check` в `--check`, мастере и после
  установки; при отсутствии предупреждает, но не блокирует. Пункт Chromium
  на macOS скрыт. Собраны `.app`, `Chat Hub Setup.app` и DMG 1.3.1; проверены
  кодеки (`.app`, DMG, portable), подпись, `--check`, портативная установка.
- **Версия 1.3.10: консоль после обновления и новые скриншоты** — 30.12.2026. Helper обновления Windows запускает `ChatHub.exe`/`pythonw.exe` напрямую вместо `start_windows.bat` через `start`/`cmd /K`; `start_windows.bat` закрывает окно старого `cmd /K`-запуска. Скриншоты `docs/images/screenshots/` пересняты с иконкой `icon-26` в изолированной песочнице с демо-профилями. Windows-сборка 1.3.10 собрана и опубликована в Release v1.3.10; macOS-сборка 1.3.10 собрана и опубликована 30.12.2026 (DMG + legacy-алиас, иконка `icon-26`, «Открыть папку пользователя», `updater.py` с fallback, 37 тестов); Linux-сборка 1.3.10 собрана и опубликована 30.12.2026 (иконка `icon-26`, «Открыть папку пользователя», fallback в `updater.py`).
- **Версия 1.3.9: новая иконка приложения** — 30.12.2026. Иконка заменена на набор `icon-26` (`assets/chathub.png` 1024×1024, `assets/chathub.ico` 16–256, иконка сайта и `favicon.ico`); `create_chat_icon()` загружает иконку из комплекта и не перерисовывает файлы при запуске. Windows-сборка 1.3.9 собрана и опубликована в Release v1.3.9; Linux/macOS 1.3.9 — пересобрать на целевых ОС.
- **Версия 1.3.8: «Открыть папку пользователя»** — 21.12.2026. В меню «Система» добавлен пункт открытия `UserData` в файловом менеджере (Linux/Windows/macOS), обновлены документация и гайды; Linux-пакеты 1.3.8 собраны и опубликованы в Release v1.3.8. Windows-сборка 1.3.8 собрана и опубликована 21.12.2026 (та же функция, исправления 1.3.6–1.3.8, `updater.py` с fallback); macOS 1.3.8 — пересобрать на Apple Silicon.
- **Версия 1.3.7: Linux с исправлениями других ОС** — 21.12.2026. Синхронизированы общие исправления `src/app.py` (parent страницы `view`, очистка страниц/попапов и истории падений при удалении профиля, `sys.excepthook` без stderr), Linux-helper удаляет временный каталог обновления; docs/сайт/гайды обновлены до 1.3.7; Linux-пакеты 1.3.7 собраны и опубликованы в Release v1.3.7; затем macOS 1.3.7 собрана и опубликована (DMG + legacy-алиас), что также устранило ошибку проверки обновлений на macOS 1.3.6.
- **Версия 1.3.6: исправление зависаний** — 20.12.2026. `VERSION` 1.3.6. Исправлено: автоперезагрузка вкладки после падения renderer-процесса QtWebEngine (до 3 падений за 5 минут), подавление шума `preloaded using link preload`, подсказка про интернет только при сетевой ошибке, проверка автозагрузки Windows. Linux-пакеты 1.3.6 собраны, Release v1.3.6 с Linux asset’ами опубликован. 21.12.2026 Windows- и macOS-сборки 1.3.6 собраны и опубликованы (включая legacy-алиас macOS); исправлены read-only удаление/откат `.app` в установщике и macOS-апдейтере, добавлены тесты `tests/test_installer_macos_cleanup.py` (всего 32).
- **Версия 1.3.5: автозагрузка** — 16.12.2026. `VERSION` 1.3.5; добавлен `src/autostart.py` (Linux `.desktop` в `~/.config/autostart`, Windows `HKCU\...\Run`, macOS `LaunchAgent`), галочка «Система → Запуск вместе с системой» в `ui_kde.py`/`ui_desktop.py`, обработчики в `app.py`, удаление записей при удалении приложения, тесты `tests/test_autostart.py`; пакет/установщики включают `autostart.py`. Linux-пакеты 1.3.5 собраны; Windows 1.3.5 пересобран как офлайн: `chathub-1.3.5-windows-installer.exe` (имя с версией, как у Linux) и `chathub-1.3.5-windows.zip` со встроенным `runtime.zip` (Python 3.12 + PyQt6/QtWebEngine 6.7.2 + кодеки), без скачиваний при установке; `updater.py` выбирает версионированное имя с fallback на `ChatHubSetup.exe`; проверены офлайн-установка, кодеки, автообновление и тесты, артефакты добавлены в Release v1.3.5. macOS 1.3.5 собрана 17.12.2026 на macOS 27.3 / arm64 с `updater`/`autostart` (LaunchAgent), кодеками H.264/AAC и режимами интеграция/portable; DMG `chathub-1.3.5-macos-arm64.dmg` (SHA-256 `50cf4300ea43ea35f81657254a9ce40959ee1840934a45f507d9e2358bcafbb4`) проверен (подпись, `--check`, портативная установка, `--codec-check`) и добавлен в Release v1.3.5; исправлено чтение версии в macOS-бандле
  (`updater.read_version` смотрит `Contents/Resources/VERSION`, иначе
  приложение считало версию `unknown` и предлагало обновиться на 1.3.5);
  тесты `tests/` (21) проходят. Имя DMG версионируется
  (`chathub-<версия>-macos-arm64.dmg`); для совместимости со старыми
  апдейтерами macOS <= 1.3.5 в релиз прикладывается legacy-алиас
  `ChatHub-macOS-arm64.dmg`.
- **Версия 1.3.3 и аудит ошибок** — 16.12.2026. `VERSION` 1.3.3. Исправлены: отсутствующий `Path` в helper’е обновления `app.py`, определение версии в `updater.py` для установленной копии, чтение `updates/repo` в главном потоке, подсказка про интернет при 404; удалены неиспользуемые импорты в установщиках. Ruff/pyflakes — чисто; mock e2e 1.3.4 → 1.3.5 (SHA-256, установка, сохранение `UserData`) — пройден. Linux-пакеты 1.3.3 собраны; локально установленная 1.3.2 не трогалась. Для реального обновления нужен GitHub Release v1.3.5 с asset’ами.
- **Версия 1.3.2 и проверка автообновления** — 16.12.2026. `VERSION` 1.3.2. Linux-пакеты 1.3.2 собраны. Автообновление проверено end-to-end на mock GitHub API: 1.3.1 → v1.3.2 → SHA-256 → загрузка → `.run --auto` → `UserData` сохранён. Репозиторий исправлен на реальный `wellpopoff/ChatHub` (там опубликован Release v1.3.1); сообщение 404 уточнено, добавлена настройка `updates/repo`.
- **Автообновление** — 1.3.1. `src/updater.py` + `docs/UPDATER.md`: GitHub Releases `wellpopoff/ChatHub`, стабильные релизы, asset’ы `.run`/`ChatHubSetup.exe`/`.dmg`, SHA-256, пункт «Система → Проверить обновления…», автопроверка через 12 сек и раз в 24 часа, подтверждение пользователя, helper-обновление.
- **Версия 1.3.1** — 15.12.2026. Единая «Справка» вместо двух пунктов,
  вшитые кодеки ffmpeg в Linux (включая `libx264`), обновлены инструкции
  сборки Windows/macOS; Linux-, Windows- и macOS-пакеты (с кодеками
  H.264/AAC) собраны.
- **macOS 1.3.0: сборка и Qt-мастер** — 05.12.2026. Собраны `Chat Hub.app`,
  `Chat Hub Setup.app`, DMG на Apple Silicon. Мастер:
  `installer_macos.py` + `installer_gui.py` + `setup.spec`, режимы
  интеграция/portable, встроенный `GUIDE.md`, CLI `--check/--auto/--uninstall`.
  Исправлены: `ui_desktop` не экспортировал `reset_tabs`/`add_tab`
  (падение 1.3.0 при запуске) и битая раскладка
  `QtWebEngineCore.framework` из-за пустого `Versions/Resources` в PyQt6
  6.14 (PyInstaller выбирал его вместо `A`).
- **MAX, аудиозвонок: «неизвестная ошибка»** — решено в 1.1.4.
  Причина: флаг `--disable-reading-from-canvas` ломал `toDataURL()` и
  `captureStream()`; MAX завершал звонок с `HangupReason: SecurityError ...
  Canvas is not origin-clean`. Флаг убран. В логе 1.1.4 после проверки нет
  ошибок canvas; остаются безвредные `WebGL is not supported` и
  `WakeLock Error`. Откреплённое окно MAX не запрашивал (нет
  `ChatHub window.open`), поэтому оно не реализовывалось.

## Как проверить Windows

Сборка ZIP и Qt-установщика (на Windows 10/11 x64, для установщика нужен
Python 3.12 на сборочной машине):

```bat
installers\windows\build_windows_package.bat
installers\windows\build_windows_installer.bat
```

Результат: `dist\chathub-<версия>-windows-installer.exe` и
`dist\chathub-<версия>-windows.zip` (+ `.sha256`). В 1.3.10 это
`chathub-1.3.10-windows-installer.exe` и `chathub-1.3.10-windows.zip`. На
целевом ПК: распаковать ZIP и запустить `setup_windows.bat` (распакует
встроенный `runtime.zip` в `runtime\`, интернет не нужен) либо запустить
`chathub-1.3.10-windows-installer.exe` (офлайн-режимы «интеграция»/«portable»,
встроенная «Справка»). Системный Python на целевом ПК не нужен.

В 1.3.10 Windows-сборки собраны с кодек-патчем H.264/AAC
(`installers/windows/codecs/qt672-codecs.zip`, Qt 6.7.2 Fsu0413;
PyQt6 зафиксирован на 6.7.1/Qt 6.7.2), иконкой `icon-26`
(`assets/chathub.png` 1024×1024, `assets/chathub.ico` 16–256) и исправлением
консольного окна после обновления (helper запускает `ChatHub.exe`/`pythonw.exe`
напрямую, `start_windows.bat` закрывает окно старого `cmd /K`-запуска).
Опубликованы в Release `v1.3.10`. Проверено: установка через
`chathub-1.3.10-windows-installer.exe` и `setup_windows.bat`, офлайн-установка
без сети, `--codec-check` → 0, иконки в установленной копии; `updater.py` ищет
ближайший релиз с asset для текущей ОС, если в Latest его нет.
  На Windows GPU-ускорение и hardware video decode включены (disable-gpu —
  только Linux), чтобы видео в чатах не тормозило.

## Как проверить macOS

Сборка только на Mac (Apple Silicon):

```bash
bash installers/macos/build_macos.command
```

Если папка проекта синхронизируется облаком (Yandex Disk, Dropbox, iCloud),
вынесите окружение сборки наружу, иначе синхронизация может повредить
symlink-раскладку фреймворков:

```bash
CHATHUB_MACOS_VENV="$HOME/Library/Caches/chathub-macos-venv" \
  bash installers/macos/build_macos.command
```

В такой папке после сборки надёжный артефакт для установки —
`dist/chathub-1.3.10-macos-arm64.dmg` (внутри `.app` и `Chat Hub Setup.app`);
распакованные `.app` в `dist/` синхронизация может со временем повредить
(появляются `* (2)`, падает `codesign --verify`).

Для стабильных TCC-разрешений один раз создайте сертификат:

```bash
bash installers/macos/create_signing_cert.command
```

Результат: `dist/Chat Hub.app`, `dist/Chat Hub Setup.app`,
`dist/chathub-1.3.10-macos-arm64.dmg` (приложение + мастер внутри DMG).

Кодеки проверяются так:

```bash
"dist/Chat Hub.app/Contents/MacOS/Chat Hub" --codec-check
# ожидается CODECS {... "h264_aac":"probably" ...}, код 0
```

Мастер проверяется так (проверка кодеков входит в `--check`):

```bash
"dist/Chat Hub Setup.app/Contents/MacOS/Chat Hub Setup" --check
"dist/Chat Hub Setup.app/Contents/MacOS/Chat Hub Setup" --auto --portable \
  --dir ~/ChatHub --profile Main --services both --no-run
```

Сборка 1.3.10 проверена 30.12.2026 на macOS 27.3.1 / arm64: кодек-патч
`installers/macos/codecs/qt672-macos-codecs.tar.xz` (SHA-256
`14671a9cc9e8f168f99fd63b2d54d5bc6c9ec28f2c03adca38103df15b7a7882`),
`--codec-check` → все `probably` (код 0), подпись «ChatHub Local Signing»
валидна, `--check` показывает кодеки «Готово», иконка `icon-26` в ресурсах,
портативная установка/переустановка/удаление и 37 тестов пройдены;
`chathub-1.3.10-macos-arm64.dmg` (~341 МБ, SHA-256
`cef6f78745da8c3fbba00cee091b4b0bdfca9d0c58f0319ad1877bd1e730fa1f`)
опубликован в Release v1.3.10 (плюс legacy-алиас `ChatHub-macOS-arm64.dmg`).
`updater.py --check` для 1.3.7 находит 1.3.10 и верный SHA-256, для 1.3.10 —
актуальную версию. Сборка 1.3.7 проверена 21.12.2026 (SHA-256 DMG
`1877791311…2621`), 1.3.6 — 21.12.2026 (`8f7fadf3…e144347`), 1.3.5 —
17.12.2026 (`50cf4300…8bcafbb4`). Ручные проверки TCC/звонков/экрана,
реального MP4 и UI-обновления 1.3.7 → 1.3.10 ещё нужны.

## Как проверить Linux

```bash
cd ChatHub
bash installers/linux/build_linux_package.sh
```

Установка/обновление:

```bash
tar -xzf dist/chathub-1.3.5-linux.tar.gz -C /tmp
cd /tmp/chathub-1.3.5-linux
bash install_linux.sh
```

Лог установленного приложения:

```
~/.local/share/ChatHub/chathub.log
```

Собрать архив диагностики (журнал + звук, сеть, портал, состояние страницы):

```
меню «Система» → «Собрать диагностику…» (Ctrl+Shift+D)
```

Данные профилей:

```
~/.local/share/ChatHub/UserData/
```

Для запуска без установки (из исходников) нужен системный PySide6:

```bash
python3 -c "from PySide6.QtWebEngineCore import QWebEngineDesktopMediaRequest"
bash installers/linux/start_linux.sh
```

## Правила работы

- Не удалять/не затирать `UserData` и настройки профилей.
- Не ломать Windows/macOS-ветку без явной задачи.
- Сначала обсуждать план при Plan mode, затем реализовывать.
- Отвечать пользователю по-русски.
- Проверять `python3 -m py_compile src/app.py src/ui_kde.py src/ui_desktop.py
  installers/linux/installer_linux.py installers/linux/installer_gui.py`
  и сборку пакета.
- Не коммитить личные данные и `.venv` в облачную папку. Для macOS-сборки в
  синхронизируемой папке использовать `CHATHUB_MACOS_VENV` вне неё.

## Стартовый промпт для новой сессии

Скопировать в новый чат:

> Продолжаем проект ChatHub. Прочитай `AGENTS.md` и `PROJECT_STATE.md`
> в папке проекта. Текущая версия 1.3.10. Сначала кратко перескажи
> состояние проекта и предложи следующий шаг. Не меняй `UserData`.

## Как открыть на другом ПК

1. Клонировать репозиторий или синхронизировать папку `ChatHub`.
2. Открыть эту папку как рабочую папку в OpenCode.
3. Убедиться, что `AGENTS.md` и `PROJECT_STATE.md` на месте.
4. При необходимости скачать крупные бинарные ассеты из GitHub Releases
   (`docs/GITHUB_RELEASE.md`).
5. Отправить стартовый промпт выше.
