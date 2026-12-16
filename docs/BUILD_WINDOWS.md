# Chat Hub — сборка для Windows

Актуальная версия: **1.3.5** (см. `VERSION`).
Сборка выполняется на Windows 10/11 x64.

В 1.3.1 оба артефакта были пересобраны 15.12.2026: `chathub-1.3.1-windows.zip` и
`ChatHubSetup.exe` (Qt-установщик из `installers\windows\installer_windows.py`
+ `installer_gui.py`), с патчем кодеков H.264/AAC. Для 1.3.5 их нужно
пересобрать с новым `VERSION`.

## Что получится

```
dist\chathub-<версия>-windows.zip
dist\chathub-<версия>-windows.zip.sha256
dist\ChatHubSetup.exe
dist\ChatHubSetup.exe.sha256
```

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
└── codecs\
    └── qt672-codecs.zip        # патч QtWebEngine с H.264/AAC
```

Пользователь распаковывает ZIP и запускает `setup_windows.bat`.

## Кодеки H.264/AAC

> Архив `qt672-codecs.zip` не входит в git — скачайте его из GitHub Releases
> (`docs/GITHUB_RELEASE.md`) и положите в `installers\windows\codecs\`.

Официальные колёса `PyQt6-WebEngine` собраны без проприетарных кодеков, поэтому
видео MP4 (H.264 + AAC) в них не воспроизводится. В Windows-пакет входит патч
`installers\windows\codecs\qt672-codecs.zip` — файлы QtWebEngine из сборки
Qt 6.7.2 с `-DFEATURE_webengine_proprietary_codecs=ON` (подробности и источник —
`installers\windows\codecs\README.md`).

Скрипты установки фиксируют версии `PyQt6==6.7.1`, `PyQt6-Qt6==6.7.2`,
`PyQt6-WebEngine==6.7.0`, `PyQt6-WebEngine-Qt6==6.7.2` и после `pip install`
распаковывают патч в `runtime\Lib\site-packages\PyQt6\Qt6`, ставя маркер
`runtime\.chathub-codecs`. Проверка кодеков:

```
runtime\python.exe -c "..."  # video.canPlayType('video/mp4; codecs=\"avc1.42E01E, mp4a.40.2\"') == 'probably'
```

## Требования к сборочной машине

- Windows 10/11 x64.
- PowerShell 5.1 (входит в Windows).
- Интернет для проверки/подписи (сама сборка ZIP офлайн).
- Для подписи: Windows SDK (`signtool.exe`) и сертификат Authenticode.

Системный Python на сборочной машине **не нужен** для portable ZIP:
`setup_windows.bat` скачивает Python 3.12 embeddable и PyQt6/PyQt6-WebEngine
в `runtime\`. Для сборки Qt-установщика `ChatHubSetup.exe` нужен Python 3.12
(например, `winget install --id Python.Python.3.12 --scope user`).

## Сборка portable ZIP

Из корня проекта:

```bat
installers\windows\build_windows_package.bat
```

Скрипт:

1. Определяет корень проекта (`..\..` от `installers\windows`).
2. Читает `VERSION`.
3. Проверяет наличие `src\app.py`, `src\ui_kde.py`, `src\ui_desktop.py`,
   `assets\chathub.png`, `assets\chathub.ico`, скриптов установки и docs.
4. Собирает плоский каталог `dist\chathub-<версия>-windows\`.
5. Упаковывает его в ZIP с верхней папкой и пишет `.sha256`.

## Сборка Qt-установщика

```bat
installers\windows\build_windows_installer.bat
```

Скрипт:

1. Находит Python 3.12 (winget-установка или `python` в PATH).
2. Создаёт временное окружение `%TEMP%\chathub-build-venv` и ставит
   PyQt6 + PyInstaller (в папку проекта ничего не пишется).
3. Собирает `dist\ChatHubSetup.exe` (PyInstaller onefile, windowed).
   Внутрь попадают `src`, `assets`, `docs`, `installers\windows`,
   `VERSION`, поэтому установщик работает без исходников рядом.
4. Пишет `dist\ChatHubSetup.exe.sha256`.

Результат: один файл ~35 МБ. Системный Python на целевой машине не нужен.
Проверка CLI без графического интерфейса:

```bat
dist\ChatHubSetup.exe --check --dir "%LOCALAPPDATA%\ChatHub"
dist\ChatHubSetup.exe --auto --install-deps --dir "%TEMP%\chathub-test" --no-run
```

`--check` возвращает 0, если обязательные компоненты готовы, и 2, если
не хватает runtime/Python/PyQt6.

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
- `ChatHub.exe`, `chathub-<версия>-windows.zip` (или установщик `.exe`).

Пример:

```bat
signtool sign /fd SHA256 /tr http://timestamp.digicert.com /td SHA256 ^
  /a "dist\chathub-<версия>-windows-installer.exe"
```

Без подписи SmartScreen будет показывать предупреждение.

## Режимы установки

`ChatHubSetup.exe` предлагает:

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
  зависимостей, ярлыки, реестр, профили, CLI.
- `installers/windows/installer_gui.py` — мастер PyQt6 (QWizard).
- `installers/windows/uninstall_windows.ps1` и `.bat` — удаление.
- `installers/windows/build_windows_installer.bat` — сборка
  `ChatHubSetup.exe`.

Подробности — `docs/INSTALLER_WINDOWS.md`.

Для запуска агента на целевой системе используйте `docs/agents/AGENT_WINDOWS.md`.
