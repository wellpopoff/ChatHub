# Пересборка Chat Hub для macOS 1.3.5 с кодеками H.264/AAC

> **Стартовый промпт (скопируйте в чат вместе с этим файлом):**
>
> Ты — агент на macOS (Apple Silicon). Прочитай этот файл целиком и выполни
> задание: пересобери Chat Hub 1.3.5 под macOS с кодеками H.264/AAC по
> инструкции из `docs/agents/AGENT_MACOS_REBUILD_CODECS.md`, проверь
> `--codec-check`, собери `.app`, `Chat Hub Setup.app` и DMG, отчитайся.
> Не трогай `UserData`, Linux- и Windows-артефакты.

Дата инструкции: 15.12.2026. Версия: **1.3.5**.

---

## 1. Зачем это нужно

Официальные колёса `PyQt6-WebEngine` на PyPI не содержат проприетарных
кодеков H.264/AAC: `canPlayType('video/mp4; codecs="avc1..., mp4a..."')`
возвращает пустую строку, и видео MP4 в MAX/Телемосте не играет.

На Windows задача уже решена: в `installers/windows/codecs/` лежит патч
`qt672-codecs.zip` — файлы QtWebEngine из сборки **Qt 6.7.2 Fsu0413**,
собранной с `-DFEATURE_webengine_proprietary_codecs=ON`. На Windows
зафиксированы версии `PyQt6==6.7.1`, `PyQt6-Qt6==6.7.2`,
`PyQt6-WebEngine==6.7.0`, `PyQt6-WebEngine-Qt6==6.7.2`.

Для macOS делаем то же самое:

- берём **Qt 6.7.2 для macOS Universal** от Fsu0413 (в конфигурации
  `q6_7mal` из `Fs-scripts` включён `-DFEATURE_webengine_proprietary_codecs=ON`);
- подменяем в `.venv-macos` файлы `QtWebEngine*.framework` на версию с
  кодеками (остальные Qt 6.7.2 остаются из официальных колёс — версия и ABI
  совпадают);
- собираем `.app` / `Chat Hub Setup.app` / DMG штатным
  `installers/macos/build_macos.command`.

Внешний `ffmpeg` на macOS не поможет: Chromium/QtWebEngine встраивает ffmpeg
статически, подменить его dylib-кой нельзя.

> **Лицензирование.** H.264/AAC — проприетарные кодеки. При распространении
> сборки нужны лицензии/отчисления правообладателям (MPEG LA / Access
> Advance и др.). Это ответственность распространителя.

---

## 2. Требования

- Mac с Apple Silicon (`uname -m` → `arm64`), macOS 12+.
- Xcode Command Line Tools (`xcode-select -p`).
- Интернет, свободное место ~5–6 ГБ (архив Qt ~192 МБ + распаковка + venv +
  сборка + DMG).
- Запускать **не от sudo** и **не от root**.
- Закрыть запущенный Chat Hub (трей → «Выход»).
- Терминал в обычном GUI-сеансе (для проверки `--codec-check` нужен
  QApplication/QtWebEngine).

Прочитай перед началом:

- `AGENTS.md`, `PROJECT_STATE.md`
- `docs/BUILD_MACOS.md`, `docs/INSTALLER_MACOS.md`
- `docs/FEATURE_PARITY.md`, `docs/CODECS.md`
- `docs/agents/AGENT_MACOS.md`

---

## 3. Шаг 0. Проверка окружения и исходников

```bash
cd ~/ChatHub            # папка проекта
sw_vers
uname -m                # должно быть arm64
xcode-select -p
df -h .
cat VERSION             # 1.3.5
ls src installers/macos
pgrep -fl "Chat Hub.app" || true
```

Проверь, что в `src/app.py` есть `run_codec_check()` и обработка
`--codec-check`:

```bash
grep -n "codec-check" src/app.py
```

Должны найтись определение `run_codec_check` и ветка `if "--codec-check" in sys.argv`.

---

## 4. Шаг 1. Скачать Qt 6.7.2 для macOS от Fsu0413

Нужен **вариант с framework** (не `noFramework`), т.к. колёса PyQt6
используют раскладку `.framework`.

```bash
mkdir -p ~/chathub-qt672 && cd ~/chathub-qt672

curl -L --retry 3 -o qt672-macos.tar.xz \
  "https://sourceforge.net/projects/fsu0413-qtbuilds/files/Qt6.7/macOS-Universal/Qt6.7.2-macOS-Universal-AppleClang15.0.0-20240621.tar.xz/download"

# Контрольная сумма с SourceForge:
# size = 192.2 MB, md5 = 4d6808a59c68c7c6b3b983a9858a4f2a
md5 qt672-macos.tar.xz
ls -lh qt672-macos.tar.xz
```

Ожидается `MD5 (qt672-macos.tar.xz) = 4d6808a59c68c7c6b3b983a9858a4f2a`.
Если MD5 другой — файл скачан не полностью/подменён, повтори загрузку.

Распакуй и найди нужные framework:

```bash
mkdir -p extract
tar -xf qt672-macos.tar.xz -C extract
find extract -maxdepth 6 \( \
  -name "QtWebEngineCore.framework" -o \
  -name "QtWebEngineWidgets.framework" -o \
  -name "QtWebEngineQuick.framework" -o \
  -name "QtWebEngineQuickDelegatesQml.framework" \
\) -print
```

Ориентир: путь будет вида
`extract/Qt6.7.2-macOS-Universal-AppleClang15.0.0/lib/QtWebEngineCore.framework`.
Проверь, что внутри `QtWebEngineCore.framework` есть процесс
`QtWebEngineProcess.app`:

```bash
CORE_FW="$(find extract -type d -name QtWebEngineCore.framework -print -quit)"
find "$CORE_FW" -maxdepth 6 -name "QtWebEngineProcess*" -print
ls -la "$CORE_FW" "$CORE_FW/Versions"
```

---

## 5. Шаг 2. Собрать кодек-патч в проекте

Создаём в репозитории `installers/macos/codecs/qt672-macos-codecs.tar.xz` —
минимальный набор WebEngine-фреймворков (аналог
`installers/windows/codecs/qt672-codecs.zip`). При сборке он будет
распаковываться и копироваться в `.venv-macos`.

```bash
cd ~/ChatHub
mkdir -p installers/macos/codecs build/qt672-codec-stage/qt6/lib

LIBPARENT="$(dirname "$(find ~/chathub-qt672/extract -type d -path '*/lib/QtWebEngineCore.framework' -print -quit)")"
echo "LIBPARENT=$LIBPARENT"
ls -la "$LIBPARENT" | grep -i WebEngine

for fw in QtWebEngineCore QtWebEngineWidgets QtWebEngineQuick QtWebEngineQuickDelegatesQml; do
  if [ -d "$LIBPARENT/$fw.framework" ]; then
    ditto "$LIBPARENT/$fw.framework" \
      "build/qt672-codec-stage/qt6/lib/$fw.framework"
  fi
done

# На всякий случай снимаем quarantine с распакованных файлов
xattr -cr build/qt672-codec-stage 2>/dev/null || true

cd build/qt672-codec-stage
tar -cJf "$OLDPWD/installers/macos/codecs/qt672-macos-codecs.tar.xz" qt6/lib
cd "$OLDPWD"

shasum -a 256 installers/macos/codecs/qt672-macos-codecs.tar.xz
ls -lh installers/macos/codecs/
```

Запомни SHA-256 архива — он понадобится для отчёта и (по желанию) для
проверки в `build_macos.command`:

```bash
CODEC_SHA="$(shasum -a 256 installers/macos/codecs/qt672-macos-codecs.tar.xz | awk '{print $1}')"
echo "$CODEC_SHA"
```

---

## 6. Шаг 3. Поправить `installers/macos/build_macos.command`

Нужно сделать два изменения.

### 6.1. Зафиксировать версии PyQt6/Qt 6.7.2

Найди в `build_macos.command` два места установки зависимостей (ветка `uv` и
ветка `pip`, около строк 195–204) и замени `PyQt6 PyQt6-WebEngine` на
фиксированный набор:

```bash
PYQT_PACKAGES=(
  "PyQt6==6.7.1"
  "PyQt6-Qt6==6.7.2"
  "PyQt6-WebEngine==6.7.0"
  "PyQt6-WebEngine-Qt6==6.7.2"
  "pyinstaller>=6"
)
```

Для `uv`:

```bash
uv pip install --python "$VENV/bin/python3" "${PYQT_PACKAGES[@]}" \
    || fail "не удалось установить PyQt6/PyInstaller."
```

Для `pip`:

```bash
"$VENV/bin/python3" -m pip install "${PYQT_PACKAGES[@]}" \
    || fail "не удалось установить PyQt6/PyInstaller."
```

> Если `.venv-macos` уже существовал со старыми версиями 6.12/6.140 —
> **удали его** перед сборкой: `rm -rf .venv-macos`. Иначе можно получить
> смесь DLL/framework от разных версий Qt (как это было на Windows).

Добавь проверку версий после импорта:

```bash
"$VENV/bin/python3" -c 'import PyQt6.QtWebEngineWidgets, PyInstaller; from PyQt6.QtCore import qVersion, PYQT_VERSION_STR; print("Qt", qVersion(), "PyQt", PYQT_VERSION_STR); raise SystemExit(0 if qVersion() == "6.7.2" and PYQT_VERSION_STR == "6.7.1" else 3)' \
    || fail "нужен PyQt6 6.7.1 / Qt 6.7.2 (удалите .venv-macos и повторите)."
```

### 6.2. Применять кодек-патч перед PyInstaller

Вставь блок **после** установки зависимостей (после проверки PyInstaller) и
**до** запуска `"$VENV/bin/pyinstaller" --clean ... chathub.spec` (можно перед
блоком про `Versions/Resources`). Например, сразу после блока генерации
`chathub.icns`/подготовки `build/GUIDE.md`:

```bash
echo "Применение патча кодеков H.264/AAC (Qt 6.7.2)..."
CODEC_ARCHIVE="$SCRIPT_DIR/codecs/qt672-macos-codecs.tar.xz"
CODEC_SHA="$(shasum -a 256 "$CODEC_ARCHIVE" | awk '{print $1}')"
# Сюда подставь SHA-256 из шага 2 (или проверяй только наличие файла):
# [ "$CODEC_SHA" = "<ВСТАВИТЬ_SHA256>" ] || fail "контрольная сумма кодек-патча не совпала."

PYQT_QT6="$("$VENV/bin/python3" -c 'import PyQt6, pathlib; print(pathlib.Path(PyQt6.__file__).resolve().parent / "Qt6")')"
[ -d "$PYQT_QT6/lib" ] || fail "не найден $PYQT_QT6/lib"

CODEC_TMP="$ROOT/build/qt672-codecs"
remove_tree "$CODEC_TMP"
mkdir -p "$CODEC_TMP"
tar -xf "$CODEC_ARCHIVE" -C "$CODEC_TMP" \
    || fail "не удалось распаковать кодек-патч."

for fw in QtWebEngineCore QtWebEngineWidgets QtWebEngineQuick QtWebEngineQuickDelegatesQml; do
    fw_src="$CODEC_TMP/qt6/lib/$fw.framework"
    [ -d "$fw_src" ] || continue
    fw_dst="$PYQT_QT6/lib/$fw.framework"
    remove_tree "$fw_dst"
    ditto "$fw_src" "$fw_dst" \
        || fail "не удалось заменить $fw.framework."
    echo "Кодек-патч: заменён $fw.framework"
done
xattr -cr "$PYQT_QT6/lib/QtWebEngineCore.framework" 2>/dev/null || true

# Ранняя проверка кодеков в окружении сборки
"$VENV/bin/python3" "$ROOT/src/app.py" --codec-check \
    > "$ROOT/build/codec-check-pre.txt" || true
cat "$ROOT/build/codec-check-pre.txt"
grep -q '"h264_aac":"probably"' "$ROOT/build/codec-check-pre.txt" \
    || fail "кодеки H.264/AAC не работают в .venv-macos (см. build/codec-check-pre.txt)."
```

Важно: `tar -xf` должен сохранить симлинки внутри `.framework`. Если после
сборки проверка не находит Helpers — см. раздел «Частые проблемы».

### 6.3. (Рекомендуется) скрыть пункт обновления Chromium и на macOS

В `src/ui_desktop.py` пункт «Проверить обновление Chromium…» сейчас добавляется
только при `sys.platform == "darwin"`. В `.app` он безопасен (frozen-ветка
`check_chromium_update` не запускает pip, а предлагает новую версию Chat Hub),
но из-за фиксированного Qt 6.7.2 всегда будет показывать «доступно
обновление». Лучше скрыть его и на macOS: удалить блок
`if sys.platform == "darwin": ... window.action_check_chromium ...` из
`ui_desktop.py` (оставив на месте пункты справки/диагностики/журнала).
Заодно обнови `docs/guides/MACOS.md`, `docs/README_MACOS.md` и
`docs/FUNCTIONALITY.md` (упоминания обновления Chromium на macOS).

---

## 7. Шаг 4. Сборка

```bash
cd ~/ChatHub
rm -rf .venv-macos build dist/Chat\ Hub.app dist/Chat\ Hub\ Setup.app dist/chathub-1.3.5-macos-arm64.dmg
chmod +x installers/macos/build_macos.command
bash installers/macos/build_macos.command 2>&1 | tee build_macos_run.log
```

Скрипт должен:

1. Создать `.venv-macos` и поставить зафиксированные PyQt6 6.7.1 / Qt 6.7.2 /
   WebEngine 6.7.0;
2. Заменить WebEngine-фреймворки на патч с кодеками и пройти раннюю проверку
   `--codec-check`;
3. Собрать `dist/Chat Hub.app`, подписать его, сделать `Versions` read-only;
4. Собрать `dist/Chat Hub Setup.app` (внутри `Contents/Resources/payload.zip` —
   уже пропатченный `Chat Hub.app`);
5. Собрать `dist/chathub-1.3.5-macos-arm64.dmg`.

Лог: `build_macos.log` и `build_macos_run.log` (пришли их при ошибке).

---

## 8. Шаг 5. Проверка кодеков и артефактов

### 8.1. Кодеки в собранном приложении

```bash
"dist/Chat Hub.app/Contents/MacOS/Chat Hub" --codec-check
echo "exit=$?"
```

Ожидается (`exit=0`):

```
CODECS {"h264_aac":"probably","h264":"probably",...,"vp9_opus":"probably","av1":"probably"}
```

Если `exit=2` или `h264_aac` пустой — кодек-патч не попал в `.app`.

### 8.2. Реальное воспроизведение

В MAX/Телемосте открой видео в сообщении (MP4/H.264/AAC). Оно должно играть
со звуком, без ошибок в `~/Library/Logs/ChatHub/chathub.log`.

### 8.3. Подпись/архитектура/установщик

```bash
codesign --verify --deep --strict "dist/Chat Hub.app"
file "dist/Chat Hub.app/Contents/MacOS/Chat Hub"
lipo -archs "dist/Chat Hub.app/Contents/Frameworks/PyQt6/Qt6/lib/QtWebEngineCore.framework/Versions/A/QtWebEngineCore" 2>/dev/null || true

"dist/Chat Hub Setup.app/Contents/MacOS/Chat Hub Setup" --check
```

Проверка портативной установки через мастер (пример):

```bash
rm -rf /tmp/chathub-mac-test
"dist/Chat Hub Setup.app/Contents/MacOS/Chat Hub Setup" --auto --portable \
  --dir /tmp/chathub-mac-test --profile Main --services both --no-run
"/tmp/chathub-mac-test/Chat Hub.app/Contents/MacOS/Chat Hub" --codec-check
echo "portable codec exit=$?"
rm -rf /tmp/chathub-mac-test
```

Проверка интеграционной установки — вручную через мастер или `--auto` в
отдельный каталог; `UserData` пользователя не трогать.

### 8.4. Хэши артефактов

```bash
shasum -a 256 "dist/chathub-1.3.5-macos-arm64.dmg" \
  "dist/Chat Hub Setup.app/Contents/Resources/payload.zip" \
  installers/macos/codecs/qt672-macos-codecs.tar.xz
```

---

## 9. Шаг 6. Что обновить в документации

- `docs/CODECS.md` — статус macOS «собрано с кодек-патчем Qt 6.7.2»;
- `docs/FEATURE_PARITY.md` — строка «Кодеки H.264/AAC» для macOS → «да»;
- `docs/BUILD_MACOS.md` — фактическая процедура/пути/версии;
- `docs/README_MACOS.md`, `docs/guides/MACOS.md` — если скрыт пункт
  обновления Chromium;
- `PROJECT_STATE.md`, `AGENTS.md` — статус сборки macOS 1.3.5 с кодеками.

---

## 10. Частые проблемы

### `PyQt6 установлен, но не импортируется` / `ImportError` после замены

- Скорее всего в `.venv-macos` остались файлы от старой версии Qt (6.12/6.140).
  Удали `.venv-macos` и пересобери с нуля.
- Проверь версии:
  ```bash
  .venv-macos/bin/python3 -m pip list | grep -Ei 'PyQt6|Qt6'
  ```
  Должно быть: `PyQt6 6.7.1`, `PyQt6-Qt6 6.7.2`, `PyQt6-WebEngine 6.7.0`,
  `PyQt6-WebEngine-Qt6 6.7.2`, `PyQt6-WebEngineSubwheel-Qt6 6.7.2`.

### `битая раскладка QtWebEngineCore.framework: нет Helpers/QtWebEngineProcess`

- Сравни структуру официального и fsu-фреймворка:
  ```bash
  find .venv-macos -path '*PyQt6/Qt6/lib/QtWebEngineCore.framework*' -maxdepth 8 -ls
  ```
- В официальном колесе `PyQt6-Qt6 6.7.2` верхний уровень
  `QtWebEngineCore.framework` обычно содержит симлинки `Versions/Current -> A`,
  `Helpers`, `Resources`, `QtWebEngineCore`. В fsu-архиве убедись, что
  `tar -xf` сохранил симлинки (распаковывай именно `tar -xf`, не через
  Finder/`unzip`). Если симлинков нет — пересоздай их по образцу
  оригинального фреймворка из бэкапа.
- Убедись, что в патч попал и `QtWebEngineCore.framework/Helpers/QtWebEngineProcess.app`.

### `--codec-check` возвращает 2

- Проверь, что патч применяется **до** PyInstaller, и что `src/app.py` в
  `.venv-macos` берёт PyQt6 из `.venv-macos` (а не системный).
- Проверь, что в `PyQt6/Qt6/lib/QtWebEngineCore.framework/Versions/A/QtWebEngineCore`
  лежит бинарник из fsu-сборки (другой размер, чем в официальном колесе).
- Очисти `build/pyinstaller` и `dist/Chat Hub.app`, пересобери заново.

### `codesign --verify` не проходит

- `xattr -cr "dist/Chat Hub.app"` перед подписью;
- сборка должна подписывать **после** замены фреймворков (в `build_macos.command`
  подпись идёт после PyInstaller — не переноси её выше);
- для локального сертификата: `bash installers/macos/create_signing_cert.command`,
  затем пересборка; `Versions` после подписи должен быть `chmod 555` (это уже
  делает скрипт);
- для Developer ID: подпись с `--options runtime --timestamp`, затем
  notarization/stapler по `docs/BUILD_MACOS.md`.

### Приложение не запускается после подписи/патча

- Запусти из Terminal и посмотри вывод:
  ```bash
  "dist/Chat Hub.app/Contents/MacOS/Chat Hub"
  ```
- Смотри `~/Library/Logs/ChatHub/chathub.log`;
- проверь `codesign --verify --deep --strict`.

### TCC-разрешения сбрасываются после пересборки

- Используй локальный сертификат «ChatHub Local Signing»
  (`installers/macos/create_signing_cert.command`), а не ad-hoc;
- после смены подписи выдай разрешения заново в System Settings → Privacy &
  Security (Microphone/Camera/Screen Recording) и перезапусти приложение.

### Приложению не хватает места / долго собирается

- Нужно 5–6 ГБ свободного места; при нехватке удали старые `build/`,
  `dist/`, `.venv-macos` и повтори.

---

## 11. Критерии готовности и формат отчёта

- `dist/Chat Hub.app`, `dist/Chat Hub Setup.app`, `dist/chathub-1.3.5-macos-arm64.dmg`
  собраны из версии 1.3.5;
- `"dist/Chat Hub.app/Contents/MacOS/Chat Hub" --codec-check` → `h264_aac` =
  `probably`, код 0;
- реальное MP4/H.264/AAC видео в MAX/Телемосте играет;
- `codesign --verify --deep --strict` проходит;
- установщик `--check` ок, портативный тест `--codec-check` возвращает 0;
- TCC, звонки, демонстрация экрана проверены на целевом Mac.

Формат отчёта:

```
## Результат
- Версия: 1.3.5
- .app: dist/Chat Hub.app
- Установщик: dist/Chat Hub Setup.app
- DMG: dist/chathub-1.3.5-macos-arm64.dmg
- Кодек-патч: installers/macos/codecs/qt672-macos-codecs.tar.xz
  SHA-256: ...

## Проверено
- [ ] --codec-check: CODECS ... (exit 0)
- [ ] реальное видео MP4 H.264/AAC
- [ ] подпись/notarization
- [ ] --check установщика
- [ ] portable установка + --codec-check
- [ ] TCC: микрофон/камера/экран
- [ ] звонки MAX/Телемост
- [ ] демонстрация экрана

## SHA-256 артефактов
- DMG: ...
- payload.zip: ...

## Проблемы
- ...
```
