# Chat Hub — Qt-установщик для macOS

Цель: повторить Linux-мастер (`installers/linux/installer_linux.py` +
`installer_gui.py`) на macOS: проверка системы, установка/обновление,
выбор каталога и режима, зависимости, первый профиль и запуск в одном
окне на PyQt6/Qt.

## 1. Архитектура

```
installers/macos/
├── installer_macos.py       # ядро: проверки, установка, обновление
├── installer_gui.py         # QWizard
├── chathub.spec             # PyInstaller для Chat Hub.app
├── setup.spec               # PyInstaller для Chat Hub Setup.app
├── build_macos.command      # сборка Chat Hub.app / Setup.app / .dmg
├── codecs/
│   └── qt672-macos-codecs.tar.xz  # патч QtWebEngine 6.7.2 с H.264/AAC
├── setup_macos.sh
└── start_macos.command
```

Установщик можно сделать двумя способами:

- **Отдельное приложение `Chat Hub Setup.app`** с QWizard, собранное
  PyInstaller и подписанное Developer ID. Внутри — payload `Chat Hub.app`.
- **DMG с `Chat Hub.app` + ярлыком Applications** (как сейчас) плюс
  опциональный `Setup.app`, если нужен выбор каталога/режима.

Для полного паритета с Linux нужен именно мастер, а не только drag-and-drop
DMG.

**Статус 1.3.10:** мастер пересобран 30.12.2026 с `VERSION` 1.3.10, стеком
Qt 6.7.2 с кодек-патчем H.264/AAC и проверкой кодеков. `installers/macos/installer_macos.py`
(ядро и CLI), `installers/macos/installer_gui.py` (QWizard на PyQt6),
`installers/macos/setup.spec`. `build_macos.command` собирает
`dist/Chat Hub Setup.app`, встраивает `Chat Hub.app` в
`Contents/Resources/payload.zip` и кладёт оба приложения в DMG (SHA-256 DMG
`cef6f78745da8c3fbba00cee091b4b0bdfca9d0c58f0319ad1877bd1e730fa1f`).
Проверено на macOS 27.3 / Apple Silicon: `--check`, кодеки, портативная
установка/переустановка/удаление (включая read-only `Versions`), подпись,
авто-закрытие запущенного Chat Hub; ручные проверки TCC и звонков — по
чек-листу. Статус и SHA-256 сборки 1.3.7 — в истории ниже.

## 2. Режимы установки

### С интеграцией в систему

- Копирование `Chat Hub.app` в `/Applications` (нужна авторизация) или
  `~/Applications` (без администратора).
- Регистрация в Launchpad/Spotlight (система делает это сама).
- Ярлык в Dock — по желанию пользователя.
- Данные: `~/Library/Application Support/ChatHub/UserData`.

### Портативная версия

- Выбранная папка, например `~/ChatHub/`:
  ```
  Chat Hub.app
  Portable.command
  data/UserData
  data/config
  ```
- `Portable.command` запускает:
  ```bash
  CHATHUB_DATA_DIR="$DIR/data" "$DIR/Chat Hub.app/Contents/MacOS/Chat Hub"
  ```
- Никаких копий в `/Applications`, записей LaunchServices и файлов вне папки.
- `app.py` поддерживает `CHATHUB_DATA_DIR` и маркер `.portable`:
  профили, журнал и QSettings пишутся в `data/`.
- Для изоляции кэшей Qt/Chromium лаунчер может дополнительно выставлять
  `HOME="$DIR/home"` (тогда `~/Library/Caches` и `~/Library/Preferences`
  будут внутри папки); это опционально, так как некоторые системные
  сервисы macOS ожидают настоящий HOME.
- Папку можно перенести целиком.

## 3. Что проверять

| Компонент | Как проверить | Что делать |
|---|---|---|
| macOS 12+ | `platform.mac_ver()` | ниже — предупредить/отказ |
| Apple Silicon arm64 | `platform.machine() == "arm64"` | Intel — отдельная сборка |
| Свободное место ≥ 1,5 ГБ | `shutil.disk_usage` | предупредить |
| Каталог назначения | запись пробного файла | выбрать другой |
| Запущенный Chat Hub | `pgrep -x "Chat Hub"` + проверка аргументов | закрыть автоматически перед установкой (SIGTERM, при необходимости SIGKILL) |
| Gatekeeper/quarantine | `xattr` | снять quarantine после копирования |
| Подпись `.app` | `codesign --verify --deep --strict` | пересобрать/подписать |
| Архитектура бинарника | `lipo -archs` | arm64 |
| Кодеки H.264/AAC | `Chat Hub.app/Contents/MacOS/Chat Hub --codec-check` | предупредить, если `h264_aac` не `probably` |
| Права TCC | `tccutil`/ручная проверка | объяснить пользователю |

Зависимости Python/PyQt6 **не системные**: они уже внутри `Chat Hub.app`.
Мастер не должен требовать Homebrew, Xcode или Python на машине пользователя.

## 4. Страницы мастера

1. **Приветствие** — версия, macOS, архитектура, место.
2. **Проверка системы** — таблица, кнопки «Проверить снова».
3. **Режим и каталог** — интеграция в `/Applications` / `~/Applications`
   или портативная папка; проверка записи; определение обновления.
4. **Первый профиль** — имя и мессенджеры (Телемост/MAX/оба).
5. **Установка** — прогресс, журнал, повтор.
6. **Готово** — запуск, открыть папку, результат проверки кодеков
   H.264/AAC, памятка о разрешениях (микрофон/камера/запись экрана).
7. **Справка** — кнопка на всех страницах; открывает
   `docs/guides/MACOS.md`, встроенный в установщик как `GUIDE.md`.

Проверка кодеков выполняется в фоновом потоке: установщик запускает
`Chat Hub.app/Contents/MacOS/Chat Hub --codec-check` с временным
`CHATHUB_DATA_DIR` и разбирает строку `CODECS {...}`. Если `h264_aac` не
равен `probably`, в таблице проверок и на финальной странице появляется
предупреждение, что видео MP4 может не воспроизводиться; установка при этом
не блокируется. После копирования приложения проверка повторяется для
установленной копии и результат пишется в журнал установки.

## 5. Установка и обновление

Интеграция:

1. Если Chat Hub запущен (в том числе скрыт в трее после закрытия окна) —
   установщик сам завершает его: предупреждение в проверках не блокирует
   установку, перед копированием процесс закрывается (`SIGTERM`, при
   необходимости `SIGKILL`).
2. Скопировать `Chat Hub.app` через `ditto` в выбранный каталог:
   ```bash
   ditto "/tmp/payload/Chat Hub.app" "/Applications/Chat Hub.app"
   ```
3. `xattr -dr com.apple.quarantine "/Applications/Chat Hub.app"`.
4. `codesign --verify --deep --strict` (для подписанной сборки).
5. Запустить через `open -a`.

Портативно:

1. Создать папку.
2. `ditto` туда `Chat Hub.app`.
3. Создать `Portable.command` с `CHATHUB_DATA_DIR="$DIR/data"`.
4. `chmod +x Portable.command`.
5. Не копировать в `/Applications` и не регистрировать в LaunchServices.

Обновление:

- Сохранить `~/Library/Application Support/ChatHub` (интеграция) или
  `<папка>/data` (портативно).
- Заменить `.app` целиком, не патчить внутренности.
- Проверить `VERSION` внутри `Contents/Resources` или рядом.

## 6. Подпись и notarization

1. Сертификат **Developer ID Application**.
2. Подписать `.app`:
   ```bash
   codesign --force --deep --options runtime --timestamp \
     --sign "Developer ID Application: ..." "dist/Chat Hub.app"
   ```
3. Подписать установщик/DMG тем же сертификатом.
4. Notarization:
   ```bash
   xcrun notarytool submit "dist/chathub-1.3.10-macos-arm64.dmg" \
     --apple-id ... --team-id ... --password ... --wait
   xcrun stapler staple "dist/chathub-1.3.10-macos-arm64.dmg"
   xcrun stapler staple "dist/Chat Hub.app"
   ```
5. Проверить:
   ```bash
   spctl --assess --type execute --verbose "dist/Chat Hub.app"
   ```

Без notarization пользователь увидит предупреждение Gatekeeper.

## 7. Права TCC

`Info.plist` уже содержит:

- `NSMicrophoneUsageDescription`;
- `NSCameraUsageDescription`;
- `NSScreenCaptureUsageDescription`.

При первом звонке macOS спросит разрешения. Если пользователь отказал:
**System Settings → Privacy & Security → Microphone / Camera /
Screen Recording** → включить Chat Hub → перезапустить.

Мастер должен показать эту памятку на финальной странице.

## 8. Чек-лист тестирования

Код и сборка проверены 05.12.2026 на macOS 27.2.1 / Apple Silicon (1.3.0),
сборка 1.3.1 с кодеками H.264/AAC проверена 15.12.2026, сборка 1.3.5 с
автозагрузкой/автообновлением и кодеками проверена 17.12.2026 на macOS 27.3:

- [x] `.app` и `Chat Hub Setup.app` собираются, DMG создаётся.
- [x] `--check` проходит, payload находится внутри мастера.
- [x] Портативная установка: `Chat Hub.app`, `Portable.command`, `data/`,
      профиль и `services.txt`.
- [x] Запуск портативной версии: журнал и данные внутри `data/`.
- [x] Интеграционная установка (каталог `~/Applications`).
- [x] `codesign --verify --deep --strict` для `.app`, мастера и payload.
- [x] Обновление поверх 1.2.0 не трогает
      `~/Library/Application Support/ChatHub`.
- [x] 1.3.1: `Chat Hub --codec-check` → `h264_aac: probably`, код 0.
- [x] 1.3.1: `Chat Hub Setup --check` показывает кодеки H.264/AAC «Готово».
- [ ] 1.3.1: установка через GUI-мастер проверяет кодеки и пишет результат в журнал (проверено в `--auto --portable` и юнит-тестах; GUI вручную — по чек-листу).
- [x] 1.3.1: портативная установка и `--codec-check` установленной копии.
- [x] 1.3.1: обновление при запущенном Chat Hub (`--auto`) — установщик сам закрывает процесс (`Chat Hub закрыт`) и продолжает установку; GUI-мастер вручную — по чек-листу.
- [x] 1.3.5: `Chat Hub --codec-check` и `Chat Hub Setup --check` (версия 1.3.5), подпись, портативная установка `--auto --portable` с профилем `Main`, 21 юнит-тест; DMG смонтирован и проверен.
- [x] 1.3.6: `Chat Hub --codec-check` и `Chat Hub Setup --check` (версия 1.3.6), подпись, портативная установка/переустановка/удаление с read-only `Versions`, 32 юнит-теста; DMG смонтирован и проверен, SHA-256 `8f7fadf37841bc111b0eb2eb0a99f1474d574d0b7af2942ca3507d845e144347`.
- [x] 1.3.7: `Chat Hub --codec-check` и `Chat Hub Setup --check` (версия 1.3.7), подпись, DMG смонтирован и проверен, SHA-256 `1877791311e32f782f5e6d6a5237c8e6bafdc16a96347318480dd6d24beb2621`; `updater.py --check` для 1.3.6 находит 1.3.7 и верный SHA-256.
- [x] 1.3.10: `Chat Hub --codec-check` и `Chat Hub Setup --check` (версия 1.3.10), подпись, иконка `icon-26` в ресурсах, портативная установка/переустановка/удаление, 37 юнит-тестов; DMG смонтирован и проверен, SHA-256 `cef6f78745da8c3fbba00cee091b4b0bdfca9d0c58f0319ad1877bd1e730fa1f`; `updater.py --check` для 1.3.7 находит 1.3.10 и верный SHA-256.

Требуют ручной проверки на целевой машине:

- [ ] Чистый Mac с Apple Silicon, без Python/Homebrew.
- [ ] macOS 12, 13, 14, 15.
- [ ] Интеграция в `/Applications` (с паролем) и `~/Applications`.
- [ ] Перенос портативной папки на другой Mac.
- [ ] Запущенный Chat Hub: установщик сам закрывает его и продолжает установку.
- [ ] Демонстрация экрана: диалог выбора источника (общий `ui_kde`).
- [ ] Звонок MAX, микрофон/камера.
- [ ] Уведомления, трей/меню, диагностика.
- [ ] Gatekeeper: подпись и notarization.
- [ ] Удаление: `.app` и данные (по выбору).
- [ ] «Справка» открывается из установщика и из приложения.

## 9. Отличия от Linux

- Нет `pkexec`/portal/PipeWire: права — через Authorization Services или
  запуск с правами администратора; захват экрана — через системные API.
- Python/PyQt6 внутри `.app`; системный Python не нужен.
- Подпись/notarization обязательны для распространения.
- Портативный режим использует `CHATHUB_DATA_DIR`, чтобы не писать внутрь
  подписанного `.app`.

## 10. Реализация 1.3.0–1.3.1

### Файлы

| Файл | Назначение |
|---|---|
| `installer_macos.py` | ядро, проверки, установка, CLI |
| `installer_gui.py` | QWizard: приветствие, проверка, режим, профиль, установка, готово |
| `setup.spec` | PyInstaller для `Chat Hub Setup.app` |
| `build_macos.command` | сборка `.app`, мастера и DMG |

Payload лежит в `Chat Hub Setup.app/Contents/Resources/payload.zip` и
распаковывается во временный каталог при проверке/установке (так подпись
мастера не зависит от тысяч файлов внутри `Chat Hub.app`), руководство — в
`Contents/Resources/GUIDE.md`. При запуске из исходников мастер берёт
`dist/Chat Hub.app`.

### Проверки

macOS 12+, `arm64`, наличие payload, `lipo -archs`, подпись
(`codesign --verify --deep --strict`), карантин, запущенный Chat Hub,
свободное место (≥ 1,5 ГБ), доступность каталога, кодеки видео H.264/AAC
(`--codec-check`; предупреждение, не блокирует установку).

### CLI

```bash
# только проверки
"dist/Chat Hub Setup.app/Contents/MacOS/Chat Hub Setup" --check

# портативная установка без GUI
"dist/Chat Hub Setup.app/Contents/MacOS/Chat Hub Setup" --auto --portable \
  --dir ~/ChatHub --profile Main --services both --no-run

# интеграция в ~/Applications
"dist/Chat Hub Setup.app/Contents/MacOS/Chat Hub Setup" --auto \
  --dir ~/Applications --profile Main

# удаление (данные — только с --remove-data)
"dist/Chat Hub Setup.app/Contents/MacOS/Chat Hub Setup" --uninstall \
  --dir ~/Applications --yes
```

Из исходников то же самое: `python3 installers/macos/installer_macos.py ...`.

### Особенности сборки

- Сборка идёт в локальном временном каталоге вне проекта, в `dist/` готовые
  артефакты копируются целиком после подписи и упаковки; в облачной папке
  окружение сборки лучше выносить через `CHATHUB_MACOS_VENV`.
- Запущенный `Chat Hub Setup.app` всегда использует собственный payload
  (`payload.zip` или распакованный `Resources/payload`), а не `dist/Chat Hub.app`
  рядом; из исходников (`python installer_macos.py`) берётся `dist/Chat Hub.app`.
- `Chat Hub.app` подписывается локальным сертификатом или ad-hoc, проверяется
  `codesign --verify --deep --strict`.
- В колесе PyQt6 6.14 `QtWebEngineCore.framework` содержит пустой
  `Versions/Resources`; `build_macos.command` удаляет его перед PyInstaller,
  иначе Helpers/Resources попадают не туда и WebEngine не работает.
- Мастер подписывается без `--deep`, чтобы не переподписывать payload.
- Кодеки видео проверяются через `Chat Hub --codec-check` в фоновом потоке
  мастера, в `--check` и после установки; при отсутствии H.264/AAC мастер
  предупреждает, но установку не прерывает.

### Известная особенность Qt 6.14

При запуске QtWebEngine пытается создать внутри
`QtWebEngineCore.framework/Versions/` пустой каталог `Resources`. Если это
происходит, `codesign --verify` для копии `.app` сообщает «embedded
framework contains modified or invalid version», а TCC может перестать
принимать разрешения. Поэтому `build_macos.command` после подписи делает
каталог `Versions` доступным только для чтения (`chmod 555`) — Qt не может
его изменить, подпись остаётся валидной, WebEngine работает.
