# Задание для агента: сборка Chat Hub на Windows

> **Стартовый промпт (скопируйте в чат вместе с этим файлом):**
>
> Ты — агент на Windows. Прочитай этот файл целиком и выполни задание.
> Проект Chat Hub лежит в открытой папке. Собери актуальную версию,
> проверь паритет функций с Linux, собери Qt-установщик с режимами
> «интеграция / portable» и встроенным руководством по программе,
> протестируй на чистой системе и отчитайся. Не трогай `UserData`,
> Linux-ветку и не коммить секреты.

## 1. Контекст

Chat Hub — приложение для Яндекс Телемоста и MAX в одном окне.
Версия — в файле `VERSION` (в этом релизе 1.3.6).

Структура проекта:

```
src/                 app.py, ui_kde.py, ui_desktop.py
assets/              chathub.png, chathub.ico
installers/windows/  setup_windows.bat, start_windows.bat,
                     installer_windows.py, installer_gui.py,
                     build_windows_package.bat, build_windows_installer.bat,
                     uninstall_windows.bat, uninstall_windows.ps1
docs/                BUILD_WINDOWS.md, INSTALLER_WINDOWS.md,
                     FEATURE_PARITY.md, guides/WINDOWS.md
dist/                готовые артефакты
```

Обязательно прочитай:

- `docs/BUILD_WINDOWS.md`
- `docs/INSTALLER_WINDOWS.md`
- `docs/FEATURE_PARITY.md`
- `docs/CODECS.md`
- `docs/guides/WINDOWS.md`

## 2. Цель

1. Собрать `dist\chathub-<версия>-windows.zip` и проверить его.
2. Пересобрать Qt-установщик `chathub-<версия>-windows-installer.exe` (офлайн, с `runtime.zip`; см. `docs/INSTALLER_WINDOWS.md`).
3. Встроить руководство `docs/guides/WINDOWS.md`:
   - в установщик (кнопка «Справка»);
   - в установленное приложение (`GUIDE.md` рядом с `app.py`).
4. Проверить паритет функций с Linux.
5. **Проверить кодеки видео**: `runtime\python.exe app.py --codec-check` должен вернуть
   `"h264_aac":"probably"` (код 0). Официальные колёса PyQt6-WebEngine не
   содержат H.264/AAC — при коде 2 нужно собрать/подставить QtWebEngine с
   `-webengine-proprietary-codecs` по `docs/CODECS.md`.
6. Обновить документацию и отчитаться.

## 3. Жёсткие правила

- Не удалять и не перезаписывать `UserData` пользователя.
- Не менять Linux- и macOS-ветку без необходимости.
- Не коммитить сертификаты, пароли, токены.
- Не запускать сборку от администратора без необходимости.
- Перед установкой системных компонентов и подписью — сообщить
  пользователю, что потребуется.
- Если что-то не сходится с документацией — остановиться и описать
  проблему, а не «подгонять» результат.

## 4. Шаг 0. Проверка окружения

Проверь:

- Windows 10/11 x64;
- PowerShell 5.1;
- свободное место ≥ 1,5 ГБ;
- интернет (для Python/PyQt6);
- наличие `VERSION`, `src\app.py`, `src\ui_kde.py`, `src\ui_desktop.py`;
- нет ли уже запущенного `ChatHub.exe`.

Команды:

```bat
ver
powershell -NoProfile -Command "$PSVersionTable.PSVersion"
dir src
type VERSION
tasklist | findstr /i chathub
```

## 5. Шаг 1. Сборка portable ZIP

```bat
installers\windows\build_windows_package.bat
```

Ожидаемый результат:

```
dist\chathub-<версия>-windows.zip
dist\chathub-<версия>-windows.zip.sha256
```

Проверь содержимое ZIP: `app.py`, `ui_kde.py`, `ui_desktop.py`,
`chathub.png`, `chathub.ico`, `VERSION`, `setup_windows.bat`,
`start_windows.bat`, `GUIDE.md`, документация.

## 6. Шаг 2. Тест portable-пакета

На чистой Windows (без Python):

1. Распакуй ZIP в папку с пробелами и кириллицей.
2. Запусти `setup_windows.bat`.
3. Дождись `Setup finished successfully!`.
4. Проверь `ChatHub.exe`, `start_windows.bat`, ярлыки.
5. Запусти и проверь функции из раздела 8.

## 7. Шаг 3. Qt-установщик

Установщик реализован в 1.3.0 и пересобран в 1.3.6 как офлайн-версия
(`installer_windows.py`, `installer_gui.py`, `build_windows_runtime.py`,
`runtime.zip`; см. `docs/INSTALLER_WINDOWS.md`). Минимальный состав:

- `installers\windows\installer_windows.py` — ядро:
  - `run_checks()`;
  - `install_dependencies()`;
  - `perform_install()`;
  - `create_profile()`;
  - `launch_app()`.
- `installers\windows\installer_gui.py` — QWizard:
  - приветствие;
  - проверка системы;
  - выбор каталога;
  - режим «интеграция / portable»;
  - ярлыки и первый профиль;
  - прогресс установки;
  - финиш.
- Зависимости: Python embeddable 3.12, PyQt6/PyQt6-WebEngine в `runtime\`.
- Режимы:
  - интеграция — ярлыки, меню Пуск, запись удаления;
  - portable — только папка, без реестра и ярлыков.
- Установщик должен:
  - определять обновление и сохранять `UserData`;
  - просить закрыть запущенный Chat Hub;
  - собирать `chathub-<версия>-windows-installer.exe` через PyInstaller
    (офлайн: `runtime.zip` с Python/PyQt6/кодеками внутри);
  - **включать руководство** `docs/guides/WINDOWS.md` как `GUIDE.md`.
- Кнопка **«Справка»** должна открывать руководство
  на любом шаге.

Сборка:

```bat
installers\windows\build_windows_installer.bat
```

Скрипт сам готовит офлайн-`build\windows-runtime\runtime.zip`, создаёт
временное venv (`%TEMP%\chathub-build-venv`), ставит PyQt6/PyInstaller и
собирает `dist\chathub-<версия>-windows-installer.exe` с payload `src`,
`assets`, `docs`, скриптами установки, `VERSION` и `runtime\runtime.zip`.
Ручная команда должна использовать реальный файл
`installers\windows\installer_gui.py`.

## 7.1. Автообновление

В 1.3.1 добавлено автообновление (`src/updater.py`): пункт «Система → Проверить обновления…», автопроверка GitHub Releases `wellpopoff/ChatHub`, подтверждение пользователя, SHA-256, helper в `app.py`. Убедитесь, что `updater.py` попал в payload/установленное приложение, и проверьте пункт меню и `--codec-check` после сборки. В 1.3.5 проверьте обновление 1.3.4 → 1.3.5 через GitHub Release. Подробно — `docs/UPDATER.md`.

В 1.3.5 добавлена автозагрузка (`src/autostart.py`): пункт «Система → Запуск вместе с системой», запись `ChatHub` в `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`. Убедитесь, что `autostart.py` попал в payload установщика и portable-пакет, а `uninstall_windows.ps1` удаляет запись при удалении.

## 8. Шаг 4. Проверка функций

Проверь на установленной версии:

- профили: создание, переключение, удаление, изоляция;
- вкладки Телемост/MAX, непрочитанные;
- **«Вернуться в чат» — отдельный пункт строки меню** (не внутри «Вид»);
- уведомления, трей, single instance;
- камера и микрофон;
- **демонстрация экрана с выбором источника** (общий
  `choose_desktop_media`);
- версия для ПК/мобильная и масштаб на профиль;
- обход VPN (UAC);
- справка (подробное руководство, один пункт «Система → Справка»);
- диагностика и журнал;
- обновление Chromium;
- portable и integrated режимы;
- удаление приложения.

Результаты фиксируй: пункт — OK/FAIL — что именно.

## 9. Шаг 5. Подпись (если есть сертификат)

Подпиши `ChatHub.exe` и итоговый установщик:

```bat
signtool sign /fd SHA256 /tr http://timestamp.digicert.com /td SHA256 ^
  /a "dist\chathub-1.3.6-windows-installer.exe"
signtool verify /pa /v "dist\chathub-1.3.6-windows-installer.exe"
```

Если сертификата нет — отметь это в отчёте, не подменяй подпись.

## 10. Шаг 6. Документация

Обнови:

- `docs/BUILD_WINDOWS.md` — если команды/пути изменились;
- `docs/INSTALLER_WINDOWS.md` — фактическая реализация;
- `PROJECT_STATE.md` — статус Windows-сборки;
- `docs/guides/WINDOWS.md` — если появились новые шаги/особенности.

## 11. Формат отчёта

```
## Результат
- Версия:
- ZIP:
- Установщик:
- SHA-256:

## Проверено
- [ ] сборка ZIP
- [ ] setup на чистой Windows
- [ ] установщик
- [ ] режим интеграции
- [ ] режим portable
- [ ] справка в установщике
- [ ] руководство в приложении
- [ ] паритет функций

## Проблемы
- ...

## Файлы
- ...
```

## 12. Частые проблемы

- **`ModuleNotFoundError`** — распакован неполный ZIP или файлы лежат
  в разных папках.
- **Ошибка встроенного runtime (`runtime.zip`)** — проверьте свободное место,
  целостность архива/установщика и SHA-256; интернет не требуется.
- **Не собирается `ChatHub.exe`** — нет `csc.exe`; используй
  `start_windows.bat` как fallback.
- **SmartScreen** — нужна подпись/репутация.
- **Справка пустая** — `GUIDE.md` не попал в пакет/установщик; проверь
  `docs/guides/WINDOWS.md` и шаг копирования.

## 13. Критерии готовности

- На чистой Windows ZIP и установщик работают без системного Python.
- Оба режима установки работают.
- `UserData` сохраняется при обновлении.
- Справка открывается и в установщике, и в приложении.
- Функции соответствуют Linux по `docs/FEATURE_PARITY.md`.
