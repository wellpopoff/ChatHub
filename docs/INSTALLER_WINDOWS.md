# Chat Hub — Qt-установщик для Windows

Цель: повторить Linux-мастер (`installers/linux/installer_linux.py` +
`installer_gui.py`) на Windows: проверка системы, установка/обновление,
выбор каталога, установка зависимостей, первый профиль и запуск — всё в
одном окне на PyQt6/Qt.

## 1. Архитектура

Рекомендуемая схема:

```
installers/windows/
├── installer_windows.py     # ядро: проверки, установка, обновление
├── installer_gui.py         # QWizard: страницы мастера (можно общий с Linux)
├── payload/                 # app.py, ui_kde.py, ui_desktop.py, иконки, docs
├── setup_windows.bat        # существующая portable-установка
├── start_windows.bat
└── build_windows_installer.bat
```

Ядро `installer_windows.py` повторяет API Linux-версии:

- `run_checks() -> list[Dependency]`
- `install_dependencies(deps, log)`
- `perform_install(source, options, log, progress)`
- `create_profile(target, name, services)`
- `launch_app(target)`

`installer_gui.py` можно сделать общим: страницы (Welcome, Check, Location,
Options, Install, Finish) не зависят от ОС. Различаются только проверки и
действия установки.

## 2. Что проверять

| Компонент | Как проверить | Что делать |
|---|---|---|
| Windows 10/11 x64 | `platform.version()`, `platform.machine()` | ниже — отказ |
| Свободное место ≥ 1,5 ГБ | `shutil.disk_usage` | предупредить/отказ |
| Интернет | HEAD-запрос к python.org/pypi.org | нужен для первой установки |
| TLS 1.2 | `[Net.ServicePointManager]`/WinHTTP | включить |
| PowerShell 5.1 | `powershell -Command "$PSVersionTable"` | нужен для ярлыков |
| MSVC runtime | наличие `vcruntime140.dll`/`msvcp140.dll` | поставить VC++ Redist |
| Python embeddable | `runtime\pythonw.exe` | скачать/распаковать |
| PyQt6 + WebEngine | `runtime\python.exe -c "import PyQt6.QtWebEngineWidgets"` | pip install |
| ChatHub.exe | `csc.exe`/PowerShell | собрать лаунчер |
| Запущенный Chat Hub | `tasklist`/`psutil` | попросить закрыть |
| Каталог установки | запись пробным файлом | выбрать другой |
| Права администратора | `ctypes.windll.shell32.IsUserAnAdmin()` | только для Program Files |

Каталог по умолчанию: `%LOCALAPPDATA%\ChatHub` — установка без администратора,
`UserData` рядом и доступна на запись. Для `C:\Program Files\ChatHub`
потребуется UAC; тогда данные профилей лучше вынести в
`%LOCALAPPDATA%\ChatHub\UserData` (потребуется доработка `app.py`, иначе
приложение не сможет писать рядом с собой).

## 3. Режимы установки

Мастер должен предлагать два режима, как Linux-версия:

### С интеграцией в систему

- Каталог по умолчанию: `%LOCALAPPDATA%\ChatHub`.
- Ярлыки на Рабочем столе и в меню Пуск.
- Запись в `HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\ChatHub`.
- `ChatHub.exe` в меню «Программы и компоненты».
- Данные профилей — в `<каталог>\UserData`.

Для `C:\Program Files\ChatHub` нужен UAC; тогда данные лучше вынести в
`%LOCALAPPDATA%\ChatHub\UserData` через `CHATHUB_DATA_DIR`
(поддержано в `app.py`).

### Портативная версия

- Только выбранная папка: `app.py`, `runtime\`, `start_windows.bat`.
- Никаких ярлыков, записей в реестре и файлов вне папки.
- `UserData` и `config` — внутри папки (в `app.py` для Windows уже
  используется INI-конфиг в `config`).
- Для полной изоляции кэшей Qt/Chromium портативный лаунчер может
  выставлять `LOCALAPPDATA=%папка%\home\AppData\Local`,
  `APPDATA=%папка%\home\AppData\Roaming` и `TEMP=%папка%\home\Temp`
  перед запуском `ChatHub.exe`.
- Папку можно перенести на другой ПК целиком.

В мастере это радиокнопки на странице «Режим, ярлыки и первый профиль»;
в CLI — флаг `--portable`.

## 4. Установка зависимостей

Повторить логику `setup_windows.bat`, но с прогрессом в мастере:

1. Скачать `python-3.12.10-embed-amd64.zip` с python.org.
2. Проверить SHA-256 (зафиксировать ожидаемый хэш в коде).
3. Распаковать в `<target>\runtime`.
4. В `python312._pth` раскомментировать `import site`.
5. Скачать `get-pip.py`, выполнить `runtime\python.exe get-pip.py`.
6. `runtime\python.exe -m pip install --upgrade pip`.
7. `pip install PyQt6 PyQt6-WebEngine`.
8. Проверить `import PyQt6.QtWebEngineWidgets`.
9. Собрать `ChatHub.exe` через `csc.exe` (как в `setup_windows.bat`) или
   использовать `start_windows.bat` как fallback.
10. Создать ярлыки (Рабочий стол, меню Пуск) с AppUserModelID.

Если интернета нет — предложить установку из заранее скачанного
offline-пакета (`runtime.zip` рядом с установщиком) и показать инструкцию.

## 5. Страницы мастера

1. **Приветствие** — версия, Windows, архитектура, место на диске.
2. **Проверка системы** — таблица компонентов, кнопки «Проверить снова»,
   «Установить недостающее». Установка зависимостей — в фоновом потоке,
   вывод в журнал.
3. **Каталог установки** — `%LOCALAPPDATA%\ChatHub` по умолчанию, обзор,
   проверка записи, определение обновления, предупреждение о запущенном
   приложении.
4. **Ярлыки и профиль** — Рабочий стол/меню Пуск, автозапуск (опционально),
   имя профиля и мессенджеры.
5. **Установка** — прогресс, журнал, повтор при ошибке.
6. **Готово** — запуск, открытие папки, удаление/обновление.
7. **Справка** — кнопка на всех страницах; открывает
   `docs/guides/WINDOWS.md`, встроенный в установщик как `GUIDE.md`.

## 6. Обновление

- Прочитать `<target>\VERSION`; если версия отличается — режим обновления.
- Проверить, не запущен ли `ChatHub.exe`; предложить закрыть.
- Не удалять `UserData`, `config`, `chathub.log`.
- Заменить `app.py`, `ui_kde.py`, `ui_desktop.py`, иконки, скрипты.
- `runtime\` переиспользовать; при смене версии PyQt6 обновить пакеты.
- После установки проверить `VERSION`.

## 7. Ярлыки и удаление

- Ярлыки: PowerShell + `WScript.Shell`/`IShellLink`, AppUserModelID
  `ChatHub.Unified.Desktop.1.0`.
- Удаление: `uninstaller.exe` или запись в
  `HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\ChatHub`
  с `DisplayName`, `DisplayVersion`, `UninstallString`, `DisplayIcon`.
- Опционально «удалить профили» отдельным пунктом.

## 8. Сборка установщика

Вариант A (реализован): PyQt6-мастер + PyInstaller.

```bat
installers\windows\build_windows_installer.bat
```

Скрипт создаёт временное venv, ставит PyQt6/PyInstaller, готовит
офлайн-`build\windows-runtime\runtime.zip` и внутри `--onefile` кладёт `src`,
`assets`, `docs`, скрипты установки, `VERSION` и `runtime\runtime.zip`
(абсолютные пути `--add-data`). Результат —
`dist\chathub-<версия>-windows-installer.exe` и `.sha256`.

## 9. Подпись и SmartScreen

1. Получите сертификат Authenticode (OV/EV).
2. Подпишите `ChatHub.exe`, `chathub-<версия>-windows-installer.exe`:
   ```bat
   signtool sign /fd SHA256 /tr http://timestamp.digicert.com /td SHA256 ^
     /a "dist\chathub-1.3.10-windows-installer.exe"
   ```
3. Проверьте подпись: `signtool verify /pa /v`.
4. EV-сертификат даёт репутацию SmartScreen быстрее; OV — со временем.

## 10. Чек-лист тестирования

- [ ] Чистая Windows 10 x64 без Python.
- [ ] Чистая Windows 11 x64 без Python.
- [ ] Путь с пробелами и кириллицей.
- [ ] Нет интернета: установка проходит полностью офлайн (runtime.zip внутри).
- [ ] Обновление поверх 1.2.x: `UserData` сохранён.
- [ ] Запущенный Chat Hub: установщик просит закрыть.
- [ ] Ярлыки Рабочий стол/Пуск, закрепление на панели задач.
- [ ] Демонстрация экрана: диалог выбора источника (общий `ui_kde`).
- [ ] Звонок MAX, микрофон/камера, уведомления.
- [ ] Диагностика и журнал.
- [ ] Удаление через «Программы и компоненты».
- [ ] Подпись и отсутствие предупреждений SmartScreen (после репутации).
- [ ] «Справка» открывается из установщика и из приложения.

## 11. Отличия от Linux

- Нет `pkexec`: права администратора — UAC.
- Нет portal/PipeWire: демонстрация экрана идёт через Chromium/Windows API.
- Python/PyQt6 не системные, а портативные в `runtime\`.
- Ярлыки и uninstall — через PowerShell/реестр.
- Подпись обязательна для распространения.

## 12. Фактическая реализация (1.3.0–1.3.10)

Реализовано в 1.3.0 и проверено на Windows 11 x64; в 1.3.10 установщик
пересобран 30.12.2026 с офлайн-`runtime.zip`, версионированным именем
`chathub-1.3.10-windows-installer.exe` и обновлёнными исходниками:

- `installer_windows.py` — ядро и CLI:
  - `run_checks()`, `install_dependencies()`, `perform_install()`,
    `create_profile()`, `launch_app()`;
  - проверки Windows x64, PowerShell 5.1, интернета, места, каталога,
    запущенного ChatHub, `runtime`, MSVC runtime, `csc.exe`, UAC;
  - Python 3.12.10 embeddable проверяется по официальному MD5
    `fe8ef205f2e9c3ba44d0cf9954e1abd3` и закреплённому SHA-256;
  - PyQt6/QtWebEngine ставятся в `runtime\`, `import site` включается в
    `python312._pth`;
  - `ChatHub.exe` собирается `csc.exe`; при его отсутствии ярлык запускает
    `runtime\pythonw.exe` с `app.py`.
  - `validate_target()` требует абсолютный путь, отклоняет корень диска,
    домашний и системный каталоги Windows, а непустую папку принимает только
    как установку Chat Hub (или папку с его данными `UserData`/`config`/логами).
  - `check_runtime()` учитывает маркер кодеков `.chathub-codecs`; runtime без
    патча переустанавливается из встроенного `runtime.zip` (офлайн).
  - проверка запущенных процессов и удаление ярлыков сравнивают пути с
    учётом разделителя каталога (`target + "\"`), чтобы не задевать соседние
    папки вроде `ChatHub-old`.
- `installer_gui.py` — QWizard на PyQt6. Порядок страниц:
  «Приветствие → Каталог → Проверка системы → Режим/ярлыки/профиль →
  Установка → Готово». Каталог выбран до проверки, чтобы проверять и
  готовить именно выбранную папку. Кнопка «Справка» и F1
  открывают встроенный `GUIDE.md` на любом шаге.
- Режимы:
  - интеграция — ярлыки Рабочий стол/меню Пуск, запись
    `HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\ChatHub`;
  - portable — маркер `.portable`, без ярлыков и реестра; при переходе из
    интеграции старые ярлыки этого каталога удаляются.
- Обновление читает `VERSION`, сохраняет `UserData`, `config`,
  `chathub.log`; профиль с существующим именем не перезаписывается.
- `uninstall_windows.ps1` (UTF-8 с BOM — иначе PowerShell 5.1 ломает
  кириллицу) закрывает процессы из своего каталога, удаляет ярлыки и
  запись реестра. Без `-RemoveData` сохраняет `UserData`/`config`/журнал;
  с `-RemoveData` удаляет всё. Скрипт отказывается работать с корнем диска,
  домашним/системным каталогом и папкой без признаков установки Chat Hub.
  `uninstall_windows.bat --remove-data` — обёртка для пользователя.
- Автообновление Windows: helper `apply_update.bat` остаётся ASCII, а пути
  (установщик, каталог, журнал, `start_windows.bat`) передаются через
  переменные окружения — это работает и при кириллице в пути пользователя.
- CLI: `--check`, `--auto`, `--dir`, `--install-deps`, `--portable`,
  `--no-desktop`, `--no-start-menu`, `--no-run`, `--profile`, `--services`.

Сборка:

```bat
installers\windows\build_windows_installer.bat
```

Скрипт использует временное окружение `%TEMP%\chathub-build-venv`,
абсолютные пути `--add-data`, встраивает `runtime\runtime.zip`, собирает
`dist\chathub-<версия>-windows-installer.exe` (onefile, windowed) и пишет
`.sha256`. Собранный установщик поддерживает те же CLI-флаги, что и
`installer_windows.py`.

Проверено:

- `--check` (код 0/2);
- `--auto --portable --dir <чистый каталог> --no-run` **без интернета и без
  `--install-deps`**: runtime распаковывается из встроенного `runtime.zip`,
  кодеки работают (`--codec-check` → 0), `updater.py`/`autostart.py` на месте;
- офлайн-распаковка portable ZIP через `setup_windows.bat`;
- удаление с сохранением `UserData` и с `--remove-data`.

Ограничения этой сборки:

- артефакты не подписаны (нет сертификата Authenticode и `signtool`);
- проверка на чистой VM без Python не выполнялась — тест шёл на Windows 11
  x64 без системного Python, но с установленным Python для сборки;
- звонки, вход в аккаунты и демонстрация экрана требуют ручного прогона.
