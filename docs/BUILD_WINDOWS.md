# Chat Hub — сборка для Windows

Актуальная версия: **1.3.10** (см. `VERSION`).
Сборка выполняется на Windows 10/11 x64.

В 1.3.10 оба артефакта собраны 30.12.2026: `chathub-1.3.10-windows.zip` и
`chathub-1.3.10-windows-installer.exe` (Qt-установщик из
`installers\windows\installer_windows.py` + `installer_gui.py`). Оба
полностью офлайн: внутри уже лежат Python 3.12, PyQt6/QtWebEngine 6.7.2 и
кодеки H.264/AAC, при установке ничего не скачивается.

## Что получится

```
dist\chathub-<версия>-windows.zip
dist\chathub-<версия>-windows.zip.sha256
dist\chathub-<версия>-windows-installer.exe
dist\chathub-<версия>-windows-installer.exe.sha256
```

Имя установщика версионируется так же, как у Linux
(`chathub-<версия>-linux-installer.run`).

ZIP содержит плоский набор файлов:

```
chathub-<версия>-windows\
├── app.py
├── ui_kde.py
├── ui_desktop.py
├── updater.py
├── autostart.py
├── chathub.png
├── chathub.ico
├── VERSION
├── setup_windows.bat
├── start_windows.bat
├── GUIDE.md
├── README_WINDOWS.md
├── FUNCTIONALITY.md
├── USER_GUIDE.md
└── runtime.zip                 # Python 3.12 + PyQt6 6.7.1/Qt 6.7.2 + кодеки
```

Пользователь распаковывает ZIP и запускает `setup_windows.bat`: bat
распаковывает `runtime.zip` в `runtime\` без интернета.

## Кодеки H.264/AAC

> Архив `qt672-codecs.zip` не входит в git — скачайте его из GitHub Releases
> (`docs/GITHUB_RELEASE.md`) и положите в `installers\windows\codecs\`.

Официальные колёса `PyQt6-WebEngine` собраны без проприетарных кодеков, поэтому
видео MP4 (H.264 + AAC) в них не воспроизводится. В Windows-пакет входит патч
`installers\windows\codecs\qt672-codecs.zip` — файлы QtWebEngine из сборки
Qt 6.7.2 с `-DFEATURE_webengine_proprietary_codecs=ON` (подробности и источник —
`installers\windows\codecs\README.md`).

Сборочный скрипт `installers\windows\build_windows_runtime.py` (обёртка
`build_windows_runtime.bat`) собирает готовый `build\windows-runtime\runtime.zip`:
Python 3.12 embeddable, зафиксированные `PyQt6==6.7.1`, `PyQt6-Qt6==6.7.2`,
`PyQt6-WebEngine==6.7.0`, `PyQt6-WebEngine-Qt6==6.7.2`, затем применяет патч
кодеков в `runtime\Lib\site-packages\PyQt6\Qt6` и ставит маркер
`runtime\.chathub-codecs`. Этот архив встраивается в установщик и portable ZIP.
Скрипты `build_windows_package.bat` и `build_windows_installer.bat` вызывают
сборку runtime автоматически (кэш пересобирается с `set CHATHUB_REBUILD_RUNTIME=1`).

Проверка кодеков:

```
runtime\python.exe -c "..."  # video.canPlayType('video/mp4; codecs=\"avc1.42E01E, mp4a.40.2\"') == 'probably'
```

## Требования к сборочной машине

- Windows 10/11 x64.
- PowerShell 5.1 (входит в Windows).
- Python 3.10+ на сборочной машине (например,
  `winget install --id Python.Python.3.12 --scope user`).
- Интернет на сборочной машине: сборка `runtime.zip` скачивает Python
  embeddable и колёса PyQt6 (на целевом ПК интернет не нужен).
- Для подписи: Windows SDK (`signtool.exe`) и сертификат Authenticode.

Системный Python на целевом ПК не нужен — всё окружение встроено в `runtime.zip`.

## Сборка portable ZIP

Из корня проекта:

```bat
installers\windows\build_windows_package.bat
```

Скрипт:

1. Определяет корень проекта (`..\..` от `installers\windows`).
2. Читает `VERSION`.
3. Собирает (или переиспользует) офлайн-`build\windows-runtime\runtime.zip`.
4. Проверяет наличие `src\app.py`, `src\ui_kde.py`, `src\ui_desktop.py`,
   `src\updater.py`, `src\autostart.py`, `assets\*`, скриптов установки и docs.
5. Собирает плоский каталог `dist\chathub-<версия>-windows\` (включая `runtime.zip`).
6. Упаковывает его в ZIP с верхней папкой и пишет `.sha256`.

## Сборка Qt-установщика

```bat
installers\windows\build_windows_installer.bat
```

Скрипт:

1. Находит Python 3.12+ (winget-установка или `python` в PATH).
2. Готовит офлайн-`build\windows-runtime\runtime.zip` (если ещё нет).
3. Создаёт временное окружение `%TEMP%\chathub-build-venv` и ставит
   PyQt6 + PyInstaller (в папку проекта ничего не пишется).
4. Собирает `dist\chathub-<версия>-windows-installer.exe` (PyInstaller
   onefile, windowed). Внутрь попадают `src`, `assets`, `docs`, скрипты
   установки, `VERSION` и `runtime\runtime.zip` (~177 МБ).
5. Пишет `dist\chathub-<версия>-windows-installer.exe.sha256`.

Результат 1.3.10: ~221 МБ, полностью офлайн. Системный Python на целевом ПК не
нужен, интернет при установке не используется.
Проверка CLI без графического интерфейса:

```bat
dist\chathub-1.3.10-windows-installer.exe --check --dir "%LOCALAPPDATA%\ChatHub"
dist\chathub-1.3.10-windows-installer.exe --auto --dir "%TEMP%\chathub-test" --portable --no-run
```

`--check` возвращает 0, если обязательные компоненты готовы, и 2, если
не хватает runtime. При наличии встроенного `runtime.zip` `--auto` сам
распаковывает окружение (без `--install-deps` и без сети).

## Кодеки видео (обязательно)

Официальные колёса `PyQt6-WebEngine` не содержат проприетарных H.264/AAC,
поэтому установщик ставит зафиксированные `PyQt6==6.7.1`, `PyQt6-Qt6==6.7.2`,
`PyQt6-WebEngine==6.7.0`, `PyQt6-WebEngine-Qt6==6.7.2` и применяет патч
`installers\windows\codecs\qt672-codecs.zip` (QtWebEngine 6.7.2 Fsu0413 с
`-DFEATURE_webengine_proprietary_codecs=ON`; подробности —
`installers\windows\codecs\README.md`, обзор — `docs/CODECS.md`).

Пункт меню «Проверить обновление Chromium…» в Windows-версии скрыт:
`pip install --upgrade` заменил бы стек на официальные колёса без кодеков.
Обновление Chromium выполняется только выпуском новой версии Chat Hub.

После установки проверьте:

```bat
runtime\python.exe app.py --codec-check
```

Должно быть `"h264_aac":"probably"` и код возврата 0. Если код 2 —
видео в сообщениях MAX/Телемоста не будет работать.

## Проверка пакета

1. Возьмите чистую Windows 10/11 x64 (без Python и PyQt6).
2. Распакуйте ZIP в папку без пробелов и с Unicode-путём
   (например, `C:\Users\Иван\ChatHub`).
3. Запустите `setup_windows.bat`.
4. Дождитесь `Setup finished successfully!`.
5. Проверьте `ChatHub.exe`, ярлыки и `start_windows.bat`.
6. Проверьте функционал (см. ниже) и откройте «Система → Справка».

## Паритет функционала с Linux

Версия для Windows должна повторять Linux-версию:

- профили и изоляция cookies/localStorage/IndexedDB;
- вкладки Телемост/MAX, счётчики непрочитанных, возврат в чат;
- уведомления, трей, single instance, загрузка файлов;
- переключатели «Камера и микрофон», «Уведомления», «Обход VPN»;
- выбор источника демонстрации экрана — общий диалог из `ui_kde`
  (`choose_desktop_media`), подключённый в `app.py` для всех платформ;
- «Версия для ПК / Мобильная версия» и масштаб на профиль;
- справка (один пункт «Система → Справка»), диагностика, журнал
  (пункт обновления Chromium на Windows скрыт — стек зафиксирован под кодеки);
- MAX: звонки, медиаправа для попапов.

Перед выпуском пройдитесь по этому списку на чистой машине.

## Подпись

Рекомендуется подписывать:

- `setup_windows.bat` не подписывается;
- `ChatHub.exe`, `chathub-<версия>-windows.zip` и
  `chathub-<версия>-windows-installer.exe`.

Пример:

```bat
signtool sign /fd SHA256 /tr http://timestamp.digicert.com /td SHA256 ^
  /a "dist\chathub-<версия>-windows-installer.exe"
```

Без подписи SmartScreen будет показывать предупреждение.

## Режимы установки

`chathub-<версия>-windows-installer.exe` предлагает:

- **С интеграцией в систему** — ярлыки на Рабочем столе и в меню Пуск,
  запись удаления в `HKCU\...\Uninstall\ChatHub`, каталог по умолчанию
  `%LOCALAPPDATA%\ChatHub`.
- **Портативная версия** — только папка с `runtime\`, без ярлыков и
  реестра; данные и `config` внутри папки.

`setup_windows.bat` из ZIP по-прежнему ставит portable-версию и создаёт
ярлыки. Удаление: «Параметры → Приложения → Chat Hub → Удалить» для
интеграции или `uninstall_windows.bat` в папке (ключ `--remove-data`
удаляет и профили).

## Qt-установщик: фактическая реализация

- `installers/windows/installer_windows.py` — ядро, проверки, установка
  зависимостей из `runtime.zip` (fallback — онлайн для сборки из исходников),
  ярлыки, реестр, профили, CLI.
- `installers/windows/installer_gui.py` — мастер PyQt6 (QWizard).
- `installers/windows/build_windows_runtime.py` + `.bat` — сборка
  офлайн-архива `build/windows-runtime/runtime.zip`.
- `installers/windows/uninstall_windows.ps1` и `.bat` — удаление.
- `installers/windows/build_windows_installer.bat` — сборка
  `chathub-<версия>-windows-installer.exe`.

Подробности — `docs/INSTALLER_WINDOWS.md`.

Для запуска агента на целевой системе используйте `docs/agents/AGENT_WINDOWS.md`.
