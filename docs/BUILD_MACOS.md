# Chat Hub — сборка macOS (Apple Silicon)

Подробная инструкция: как собрать `Chat Hub.app`, `Chat Hub Setup.app` и
`chathub-1.3.10-macos-arm64.dmg` из исходников. Версия: **1.3.10**.

Сборка выполняется **только на Mac с Apple Silicon (arm64)**. На Intel Mac и
на Linux получить рабочий `.app` этим скриптом нельзя.

Сборка 1.3.10 с исправлениями 1.3.6–1.3.10, иконкой `icon-26` и кодеками
H.264/AAC собрана и проверена 30.12.2026 на macOS 27.3.1 / arm64:
`Chat Hub --codec-check` → 0, подпись «ChatHub Local Signing»,
`Chat Hub Setup.app --check`, портативная установка/переустановка/удаление
(включая read-only `Versions`) и 37 юнит-тестов пройдены; DMG (SHA-256
`cef6f78745da8c3fbba00cee091b4b0bdfca9d0c58f0319ad1877bd1e730fa1f`)
опубликован в Release v1.3.10. Сборка 1.3.7 проверена 21.12.2026, 1.3.6 и
1.3.5 — 21.12.2026 и 17.12.2026 соответственно. Инструкция ниже описывает
повторную сборку с нуля.

---

## 1. Что нужно

- Mac на Apple Silicon (M1/M2/M3/M4/M5/M6).
- macOS 12 Monterey или новее.
- Интернет.
- Свободное место: желательно **5–6 ГБ** (архив Qt 6.7.2 Fsu0413 ~192 МБ,
  его распаковка, Python, PyQt6/QtWebEngine с патчем кодеков, PyInstaller,
  сборка и DMG).
- Xcode Command Line Tools — скрипт поставит их сам, если их нет.
- Python заранее устанавливать не обязательно: скрипт найдёт arm64 Python
  3.10+, а при отсутствии поставит Python 3.12 через `uv`, Homebrew или
  официальный `.pkg` с python.org.

Проверить архитектуру:

```bash
uname -m
```

Должно быть `arm64`.

---

## 2. Какие файлы нужны

Все файлы лежат в папке проекта `ChatHub`. Для сборки нужны:

| Файл | Назначение |
|---|---|
| `src/app.py` | приложение |
| `src/ui_kde.py` | общий слой вкладок/справки (используется и на macOS) |
| `src/ui_desktop.py` | нативный интерфейс macOS |
| `src/updater.py` | автообновление через GitHub Releases |
| `src/autostart.py` | автозагрузка при входе в систему |
| `installers/macos/chathub.spec` | спецификация PyInstaller |
| `installers/macos/setup.spec` | спецификация `Chat Hub Setup.app` |
| `installers/macos/installer_macos.py` | ядро/CLI установщика |
| `installers/macos/installer_gui.py` | Qt-мастер установки |
| `installers/macos/build_macos.command` | скрипт сборки |
| `installers/macos/codecs/qt672-macos-codecs.tar.xz` | патч QtWebEngine 6.7.2 с кодеками H.264/AAC (обязателен для 1.3.1+) |
| `assets/chathub.png` | исходник иконки |
| `VERSION` | версия (`1.3.10`) |
| `docs/FUNCTIONALITY.md`, `docs/USER_GUIDE.md` | документация (не обязательна для сборки) |

Если папка ещё не синхронизирована на Mac, перенесите её архивом
(без `.venv-macos`, `build`, `dist`):

```bash
cd ..
tar -czf ChatHub-src.tar.gz \
  --exclude='ChatHub/.venv-macos' --exclude='ChatHub/build' \
  --exclude='ChatHub/dist' ChatHub
shasum -a 256 ChatHub-src.tar.gz > ChatHub-src.tar.gz.sha256
```

На Mac распакуйте архив в удобную папку, например `~/ChatHub`.

---

## 3. Быстрая сборка

Откройте **Terminal** и выполните:

```bash
cd ~/ChatHub            # папка, куда распакованы файлы
chmod +x installers/macos/build_macos.command
./installers/macos/build_macos.command
```

Или, если `chmod` не сработал:

```bash
bash installers/macos/build_macos.command
```

Скрипт сам скачает/установит всё необходимое. Первая сборка может занять
**10–30 минут** в зависимости от скорости интернета.

В конце появится:

```
ГОТОВО
Приложение: /Users/<вы>/ChatHub/dist/Chat Hub.app
Установщик: /Users/<вы>/ChatHub/dist/Chat Hub Setup.app
DMG:        /Users/<вы>/ChatHub/dist/chathub-1.3.10-macos-arm64.dmg
```

Лог сборки пишется в:

```
build_macos.log
```

Если что-то пошло не так — пришлите этот файл.

---

## 4. Что делает скрипт

1. Проверяет, что это macOS и Apple Silicon (`arm64`), и что запуск не от
   `root`/`sudo`.
2. Проверяет наличие `src/app.py`, `src/ui_kde.py`, `src/ui_desktop.py`, `VERSION`,
   `installers/macos/chathub.spec`, `assets/chathub.png`.
3. Проверяет Xcode Command Line Tools; при отсутствии запускает
   `xcode-select --install` и ждёт установки.
4. Ищет arm64 Python 3.10+. Если нет — ставит Python 3.12 через `uv`,
   Homebrew или официальный `.pkg` с python.org.
5. Создаёт отдельное окружение `.venv-macos` (внутри папки проекта; путь
   можно переопределить через `CHATHUB_MACOS_VENV`). Если в старом окружении
   другой Python/архитектура или стек PyQt6 не 6.7.1/Qt 6.7.2, окружение
   пересоздаётся автоматически. **Если папка проекта синхронизируется
   облаком** (Yandex Disk, Dropbox, iCloud и т.п.), облачная синхронизация
   может портить symlink-раскладку `.framework` — вынесите окружение
   наружу, например:
   `CHATHUB_MACOS_VENV="$HOME/Library/Caches/chathub-macos-venv" bash installers/macos/build_macos.command`.
   Промежуточная сборка и так идёт во временном каталоге вне проекта, а в
   `dist/` готовые артефакты копируются целиком уже после упаковки и подписи.
6. Ставит зафиксированный стек: `PyQt6==6.7.1`, `PyQt6-Qt6==6.7.2`,
   `PyQt6-WebEngine==6.7.0`, `PyQt6-WebEngine-Qt6==6.7.2`,
   `PyInstaller >= 6`, и проверяет импорт и версии Qt/PyQt6.
7. Генерирует `chathub.icns` из `assets/chathub.png` через `sips` и `iconutil`.
8. Кладёт `docs/guides/MACOS.md` в `build/GUIDE.md` (потом — в `Resources`).
9. Проверяет SHA-256 `installers/macos/codecs/qt672-macos-codecs.tar.xz`,
   заменяет в `.venv-macos` фреймворки `QtWebEngineCore/Widgets/Quick/
   QuickDelegatesQml` на версию из Qt 6.7.2 Fsu0413 с H.264/AAC и выполняет
   раннюю проверку `src/app.py --codec-check`. Без H.264/AAC сборка
   останавливается.
10. Собирает `.app` по `installers/macos/chathub.spec` (arm64, без консольного окна,
    с `Info.plist` и правами микрофона/камеры/экрана).
11. Подписывает приложение локальным сертификатом «ChatHub Local Signing»
    (если он есть; иначе ad-hoc) и снимает quarantine. Каталог
    `Versions` фреймворка QtWebEngine делается read-only, чтобы Qt не ломал
    подпись при запуске.
12. Собирает `Chat Hub Setup.app` (Qt-мастер) и упаковывает
    `Chat Hub.app` в него как `payload.zip`.
13. Создаёт DMG с ярлыком **Applications**, приложением и установщиком.

---

## 5. Результат сборки

```
dist/Chat Hub.app
dist/Chat Hub Setup.app
dist/chathub-1.3.10-macos-arm64.dmg
```

- `.app` можно запускать сразу.
- `.dmg` — для переноса на другой Mac: откройте DMG, перетащите
  **Chat Hub** в **Applications** или запустите **Chat Hub Setup**.

---

## 5.1. Кодеки видео (обязательно)

> Архив кодек-патча `qt672-macos-codecs.tar.xz` не входит в git из-за
> ограничения GitHub 100 МБ на файл — скачайте его из GitHub Releases
> (`docs/GITHUB_RELEASE.md`) и положите в `installers/macos/codecs/`.

Официальные колёса `PyQt6-WebEngine` не содержат проприетарных H.264/AAC,
поэтому сборка 1.3.x использует кодек-патч
`installers/macos/codecs/qt672-macos-codecs.tar.xz` (120 МБ, SHA-256
`14671a9cc9e8f168f99fd63b2d54d5bc6c9ec28f2c03adca38103df15b7a7882`) —
четыре WebEngine-фреймворка из Qt 6.7.2 macOS Universal Fsu0413 (`q6_7mal`,
`-DFEATURE_webengine_proprietary_codecs=ON`). Остальные Qt/framework остаются
из официальных колёс той же версии 6.7.2. Подробности —
`installers/macos/codecs/README.md`.

`build_macos.command` сам распаковывает патч, подменяет фреймворки в
`.venv-macos`, проверяет наличие `Helpers/QtWebEngineProcess` и запускает
раннюю проверку кодеков. Как собрать сам архив, пошагово описано в
`docs/agents/AGENT_MACOS_REBUILD_CODECS.md` и `docs/CODECS.md`.

Проверка собранного приложения:

```bash
"dist/Chat Hub.app/Contents/MacOS/Chat Hub" --codec-check
echo "exit=$?"
```

Должно быть `CODECS {... "h264_aac":"probably" ...}` и код возврата 0.
Если код 2 — кодек-патч не попал в `.app`; установщик `Chat Hub Setup.app`
покажет предупреждение в проверке кодеков, но установку не заблокирует.

## 6. Первый запуск

Из Terminal:

```bash
open "dist/Chat Hub.app"
```

Или в Finder: дважды щёлкните `Chat Hub.app`.

Если macOS пишет
**«Не удаётся открыть, так как разработчик не может быть проверен»**:

1. Нажмите на приложение правой кнопкой → **«Открыть»** → **«Открыть»**.
2. Или выполните:

```bash
xattr -dr com.apple.quarantine "dist/Chat Hub.app"
```

Если macOS пишет **«приложение повреждено»**:

```bash
xattr -cr "dist/Chat Hub.app"
```

Это нормально для ad-hoc подписи без Apple Developer ID.

---

## 7. Разрешения macOS

При первом звонке macOS может запросить доступ. Разрешите:

- **Микрофон**;
- **Камера**;
- **Запись экрана** (для демонстрации экрана).

Если случайно запретили:

1. **System Settings** → **Privacy & Security**.
2. **Microphone** → включите **Chat Hub**.
3. **Camera** → включите **Chat Hub**.
4. **Screen Recording** → включите **Chat Hub**.
5. Перезапустите приложение.

Внутри Chat Hub также должен быть включён переключатель
**«Безопасность» → «Камера и микрофон»**.

---

## 8. Что проверить после сборки

1. Приложение запускается, окно открывается.
2. В строке меню macOS есть меню **Chat Hub**, а в окне — **Профиль**,
   **Вернуться в чат**, **Вид**, **Безопасность**, **Система**.
3. Создаётся профиль, открываются вкладки Яндекс Телемост и MAX.
4. Вход в оба сервиса сохраняется между запусками.
5. Звонок MAX: микрофон и камера работают.
6. Демонстрация экрана: macOS спрашивает разрешение, после разрешения
   список источников не пустой.
7. **«Система» → «Собрать диагностику…»** создаёт ZIP.
8. **«Система» → «Открыть журнал»** открывает `chathub.log`.
9. Уведомления приходят в Центр уведомлений.
10. Видео MP4 (H.264/AAC) в MAX/Телемосте воспроизводится со звуком:
    `"dist/Chat Hub.app/Contents/MacOS/Chat Hub" --codec-check` возвращает
    код 0 и `"h264_aac":"probably"`.
11. В меню **«Система»** нет пункта обновления Chromium (стек зафиксирован).

Данные приложения:

```
~/Library/Application Support/ChatHub/UserData/
```

Журнал:

```
~/Library/Logs/ChatHub/chathub.log
```

---

## 9. Пересборка после изменений

```bash
cd ~/ChatHub
bash installers/macos/build_macos.command
```

Скрипт переиспользует `.venv-macos` (или каталог из `CHATHUB_MACOS_VENV`),
если в нём правильный стек PyQt6 6.7.1 / Qt 6.7.2; старый стек (6.12/6.140)
он пересоздаёт. Кодек-патч применяется заново при каждой сборке.

Если сборка ведёт себя странно, очистите артефакты (не удаляя `dist/`
целиком, если там лежат Linux/Windows-пакеты):

```bash
rm -rf .venv-macos build
rm -rf "dist/Chat Hub.app" "dist/Chat Hub Setup.app" "dist/chathub-1.3.10-macos-arm64.dmg"
bash installers/macos/build_macos.command
```

Скрипт собирает `.app`/установщик/DMG в локальном временном каталоге
(`${TMPDIR:-/private/tmp}/chathub-macos-build.*`), копирует в `dist/` только
готовые артефакты, проверяет их подпись после копирования и записывает
`dist/chathub-1.3.10-macos-arm64.dmg.sha256`.

Если проект лежит в облачной папке (Yandex Disk, Dropbox, iCloud и т.п.),
синхронизация может портить symlink-раскладку `.framework`:
- во время сборки — вынесите окружение через `CHATHUB_MACOS_VENV` (см. п. 4);
- уже после сборки синхронизация может подменить symlink-каталоги в
  распакованных `dist/Chat Hub.app` / `dist/Chat Hub Setup.app` на пустые
  папки и `* (2)` — тогда `codesign --verify` для них падает с
  «unsealed contents… embedded framework». Архивы `payload.zip` и
  `dist/chathub-1.3.10-macos-arm64.dmg` при этом остаются чистыми; для установки
  используйте DMG (внутри `.app` и `Chat Hub Setup.app`) или копию вне
  синхронизируемой папки. После сборки в такой папке проверяйте
  `codesign --verify --deep --strict` и отсутствие файлов `* (2)`.

---

## 10. Подпись и распространение

### Локальный сертификат (рекомендуется)

Один раз создайте самоподписанный сертификат:

```bash
bash installers/macos/create_signing_cert.command
```

Скрипт создаёт «ChatHub Local Signing» в `login.keychain-db`, делает его
доверенным и проверяет, что identity видна `codesign`. После этого
`build_macos.command` подписывает им `Chat Hub.app` и `Chat Hub Setup.app`.

Зачем: macOS привязывает разрешения TCC (микрофон, камера, запись экрана)
к code identity. У ad-hoc подписи identity меняется при каждой пересборке —
разрешения приходится выдавать заново. С сертификатом они сохраняются.

Другое имя: `CHATHUB_SIGN_IDENTITY="Моё имя" bash installers/macos/build_macos.command`.
Если сертификата нет, сборка откатывается на ad-hoc.

### Ad-hoc и Developer ID

По умолчанию без сертификата используется **ad-hoc** подпись
(`codesign --sign -`). Она подходит для запуска на этом же Mac и для
передачи с инструкцией про «Открыть» / `xattr`.

Для распространения без предупреждений нужен **Apple Developer ID**:

1. Сертификат **Developer ID Application** в Keychain.
2. Подпись:

```bash
codesign --force --deep --options runtime \
  --sign "Developer ID Application: Ваше Имя (TEAMID)" \
  "dist/Chat Hub.app"
```

3. Нотаризация:

```bash
ditto -c -k --keepParent "dist/Chat Hub.app" ChatHub.zip
xcrun notarytool submit ChatHub.zip \
  --apple-id "you@example.com" \
  --team-id "TEAMID" \
  --password "app-specific-password" \
  --wait
xcrun stapler staple "dist/Chat Hub.app"
```

4. Пересоберите DMG после нотаризации.

Без Developer ID приложение работает, но Gatekeeper будет предупреждать.

---

## 11. Обновление встроенного Chromium

Встроенный Chromium — часть QtWebEngine. В macOS-сборке 1.3.x он
зафиксирован на Qt 6.7.2 вместе с кодек-патчем H.264/AAC, поэтому пункт
**«Система» → «Проверить обновление Chromium…»** скрыт: pip-обновление
заменило бы QtWebEngine на официальное колесо без проприетарных кодеков.

Обновления Chromium выходят только вместе с новой версией Chat Hub:

1. Обновите версию Chat Hub и кодек-патч (новый Qt Fsu0413 с
   `-DFEATURE_webengine_proprietary_codecs=ON`).
2. Пересоберите `.app`:

```bash
bash installers/macos/build_macos.command
```

---

## 12. Частые проблемы

### `нужна сборка на Apple Silicon (arm64)`

Скрипт рассчитан на arm64. На Intel Mac используйте Rosetta/другой Mac или
соберите вручную с `target_arch="x86_64"` в `installers/macos/chathub.spec` (не тестировалось).

### `Xcode Command Line Tools не установлены`

```bash
xcode-select --install
```

Дождитесь окончания установки и повторите сборку.

### Не удалось установить Python

Установите Python 3.12 вручную с python.org:

```
https://www.python.org/downloads/macos/
```

Затем повторите `bash installers/macos/build_macos.command`.

### `PyQt6/PyInstaller установлены, но не импортируются`

Удалите окружение и повторите:

```bash
rm -rf .venv-macos
bash installers/macos/build_macos.command
```

### `нужен PyInstaller 6 или новее`

```bash
rm -rf .venv-macos
bash installers/macos/build_macos.command
```

### `sips` или `iconutil` не найдены

Установите Xcode Command Line Tools:

```bash
xcode-select --install
```

### `не удалось создать DMG`

- Проверьте свободное место (`df -h`).
- Закройте старый смонтированный образ **Chat Hub** в Finder.
- Удалите `dist/chathub-1.3.10-macos-arm64.dmg` и повторите сборку.

### Приложение не запускается

1. Запустите из Terminal, чтобы увидеть ошибку:

```bash
"dist/Chat Hub.app/Contents/MacOS/Chat Hub"
```

2. Посмотрите лог:

```bash
tail -100 ~/Library/Logs/ChatHub/chathub.log
```

3. Пришлите `build_macos.log` и `chathub.log`.

### `--codec-check` возвращает 2 или `h264_aac` пустой

- Проверьте, что `installers/macos/codecs/qt672-macos-codecs.tar.xz` на месте
  и SHA-256 в `build_macos.command` совпадает с архивом.
- Удалите `.venv-macos` и `build/pyinstaller`, пересоберите:
  `bash installers/macos/build_macos.command`.
- Посмотрите `build/codec-check-pre.txt` и `build_macos.log`.

### Пустой список при демонстрации экрана

1. **System Settings** → **Privacy & Security** → **Screen Recording** →
   включите **Chat Hub**.
2. Полностью закройте и снова откройте приложение.
3. В окне выбора источника нажмите **«Обновить»** (если доступно) или
   закройте/откройте диалог.

### Микрофон/камера не работают

1. Проверьте **Privacy & Security** → **Microphone** / **Camera**.
2. Включите **«Безопасность» → «Камера и микрофон»** в Chat Hub.
3. Перезапустите приложение.

---

## 13. Проверка исходников перед сборкой

```bash
test -f src/app.py && test -f src/ui_kde.py && test -f src/ui_desktop.py
test -f assets/chathub.png && test -f installers/macos/chathub.spec
cat VERSION
```

Если планируется передать исходники на другой Mac, соберите архив сами:

```bash
cd ..
tar -czf ChatHub-src.tar.gz \
  --exclude='ChatHub/.venv-macos' --exclude='ChatHub/build' \
  --exclude='ChatHub/dist' ChatHub
shasum -a 256 ChatHub-src.tar.gz > ChatHub-src.tar.gz.sha256
```

---

## 14. Кратко

```bash
cd ~/ChatHub
chmod +x installers/macos/build_macos.command
./installers/macos/build_macos.command
open "dist/Chat Hub.app"
```

Результат:

```
dist/Chat Hub.app
dist/Chat Hub Setup.app
dist/chathub-1.3.10-macos-arm64.dmg
```

---

## 15. Режимы установки и Qt-установщик

Кроме `.dmg` с drag-and-drop, собирается мастер **Chat Hub Setup.app**:

- **С интеграцией в систему** — `Chat Hub.app` в `/Applications` или
  `~/Applications`, данные в `~/Library/Application Support/ChatHub`.
- **Портативная версия** — папка с `Chat Hub.app`, `Portable.command` и
  `data/`; запуск через `CHATHUB_DATA_DIR`, без копирования в `/Applications`
  и записей LaunchServices.

Мастер собирается тем же `build_macos.command`:
`installers/macos/installer_macos.py` (ядро/CLI) +
`installers/macos/installer_gui.py` (QWizard) + `setup.spec`; `Chat Hub.app`
упаковывается в `Contents/Resources/payload.zip` и распаковывается мастером
во временный каталог при установке.

Проверка без графического интерфейса:

```bash
"dist/Chat Hub Setup.app/Contents/MacOS/Chat Hub Setup" --check
"dist/Chat Hub Setup.app/Contents/MacOS/Chat Hub Setup" --auto --portable \
  --dir ~/ChatHub --profile Main --services both --no-run
```

Подробная инструкция по мастеру: `docs/INSTALLER_MACOS.md`.


Для запуска агента на целевой системе используйте `docs/agents/AGENT_MACOS.md`.
