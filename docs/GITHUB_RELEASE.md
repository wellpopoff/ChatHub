# Публикация Chat Hub на GitHub

Репозиторий подготовлен для GitHub: в git хранятся только исходники,
документация и скрипты. Тяжёлые бинарные файлы исключены через `.gitignore` и
публикуются в **GitHub Releases** (лимит GitHub — 100 МБ на файл, поэтому
хранить их в обычном git нельзя).

## Текущее состояние

- Репозиторий: <https://github.com/wellpopoff/ChatHub> (`origin`, ветка `main`).
- Сайт проекта: <https://wellpopoff.github.io/ChatHub/>.
- Опубликованные релизы: `v1.3.1`, `v1.3.3`, `v1.3.4`, `v1.3.5`, `v1.3.6`,
  `v1.3.7`, `v1.3.8`, `v1.3.9`, `v1.3.10` (Latest, 30.12.2026).
- В Release `v1.3.10` опубликованы Linux-, Windows- и macOS-артефакты 1.3.10:
  исправление консольного окна после автообновления, новая иконка `icon-26`,
  обновлённые скриншоты и «Открыть папку пользователя»:
  `chathub-1.3.10-linux-installer.run` (+ `.sha256`),
  `chathub-1.3.10-linux-ffmpeg.tar.gz` (+ `.sha256`),
  `chathub-1.3.10-windows-installer.exe` (+ `.sha256`),
  `chathub-1.3.10-windows.zip` (+ `.sha256`),
  `chathub-1.3.10-macos-arm64.dmg` (+ `.sha256`) и legacy-алиас
  `ChatHub-macOS-arm64.dmg` (+ `.sha256`). macOS-сборка собрана и
  опубликована 30.12.2026, Linux-сборка 1.3.10 — 30.12.2026.
- В Release `v1.3.9` опубликованы Windows-артефакты 1.3.9 с новой иконкой
  `icon-26`: `chathub-1.3.9-windows-installer.exe` (+ `.sha256`) и
  `chathub-1.3.9-windows.zip` (+ `.sha256`). Linux- и macOS-сборки 1.3.9
  нужно пересобрать на целевых ОС; Linux 1.3.8 — в `v1.3.8`, macOS 1.3.7 —
  в `v1.3.7`.
- В Release `v1.3.8` опубликованы Linux- и Windows-артефакты 1.3.8:
  `chathub-1.3.8-linux-installer.run` (+ `.sha256`),
  `chathub-1.3.8-linux-ffmpeg.tar.gz` (+ `.sha256`),
  `chathub-1.3.8-windows-installer.exe` (+ `.sha256`) и
  `chathub-1.3.8-windows.zip` (+ `.sha256`). Windows-сборка собрана и
  опубликована 21.12.2026. macOS-сборку 1.3.8 нужно пересобрать на Apple
  Silicon; сборки 1.3.7 — в `v1.3.7`.
- В Release `v1.3.7` опубликованы Linux-, macOS- и Windows-артефакты 1.3.7:
  `chathub-1.3.7-linux-installer.run` (+ `.sha256`),
  `chathub-1.3.7-linux-ffmpeg.tar.gz` (+ `.sha256`),
  `chathub-1.3.7-macos-arm64.dmg` (+ `.sha256`) и legacy-алиас
  `ChatHub-macOS-arm64.dmg` (+ `.sha256`) для старых macOS-апдейтеров,
  `chathub-1.3.7-windows-installer.exe` (+ `.sha256`) и
  `chathub-1.3.7-windows.zip` (+ `.sha256`). Windows-сборка собрана и
  опубликована 21.12.2026 и включает исправления 1.3.6/1.3.7 и обновлённый
  `updater.py`.
- В Release `v1.3.6` опубликованы Linux-, Windows- и macOS-артефакты 1.3.6:
  `chathub-1.3.6-linux-installer.run` (+ `.sha256`),
  `chathub-1.3.6-linux-ffmpeg.tar.gz` (+ `.sha256`),
  `chathub-1.3.6-windows-installer.exe` (+ `.sha256`),
  `chathub-1.3.6-windows.zip` (+ `.sha256`),
  `chathub-1.3.6-macos-arm64.dmg` (+ `.sha256`) и legacy-алиас
  `ChatHub-macOS-arm64.dmg` (+ `.sha256`) для старых macOS-апдейтеров.
  macOS-сборка собрана и опубликована 21.12.2026.
- В Release `v1.3.5` загружены артефакты 1.3.5 для Linux, Windows и macOS
  (включая `chathub-1.3.5-macos-arm64.dmg` и `.sha256`), архив ffmpeg и патчи
  кодеков. Для совместимости со старыми апдейтерами macOS (<= 1.3.5)
  в релизе также оставлены legacy-алиасы `ChatHub-macOS-arm64.dmg` и
  `ChatHub-macOS-arm64.dmg.sha256`.

## Что в git, а что в Releases

| Файл / каталог | В git | Где публиковать |
|---|---|---|
| `src/`, `docs/`, `assets/`, `installers/` (скрипты и README) | да | — |
| `README.md`, `CHANGELOG.md`, `LICENSE`, `CONTRIBUTING.md`, `SECURITY.md` | да | — |
| `dist/` (готовые `.exe`, `.zip`, `.run`, `.dmg`, `.app`, `.sha256`) | нет | Release `v1.3.10` (Linux/Windows/macOS) |
| `build/`, `build_macos.log`, `.venv*`, `__pycache__/` | нет | не публиковать |
| `installers/macos/codecs/qt672-macos-codecs.tar.xz` (120 МБ) | нет | Release `v1.3.5` |
| `installers/windows/codecs/qt672-codecs.zip` (88 МБ) | нет | Release `v1.3.5` |
| `installers/linux/ffmpeg/*.so*` (~87 МБ) | нет | архив `chathub-1.3.10-linux-ffmpeg.tar.gz` в Release `v1.3.10` |

В репозитории остаются README кодеков и исходный код; при чистом клоне
бинарные ассеты нужно скачать из Release и положить на место (см. ниже).

## Публикация репозитория

Репозиторий уже опубликован: <https://github.com/wellpopoff/ChatHub>.
Локальная ветка `main` синхронизируется с `origin/main`:

```bash
cd ChatHub
git status
git fetch origin
git push origin main
```

Команды для пересоздания репозитория с нуля (справочно):

```bash
gh repo create ChatHub --public --source=. --remote=origin --push
# или:
git remote add origin https://github.com/wellpopoff/ChatHub.git
git push -u origin main
```

Не добавляйте в git `dist/`, `build/`, `.venv*`, логи, `UserData` и
бинарные ассеты кодеков. Проверка перед push:

```bash
git status --short
git ls-files -z | xargs -0 du -h | sort -h | tail -20
git ls-files | grep -E '(^dist/|^build/|\.venv|__pycache__|\.log$)' || echo "OK: лишнего нет"
```

## Создание релиза `v1.3.10`

1. Соберите Windows-пакеты:

   ```bat
   installers\windows\build_windows_package.bat
   installers\windows\build_windows_installer.bat
   ```

2. Опубликуйте релиз и загрузите Windows-артефакты:

   ```bash
   gh release create v1.3.10 \
     "dist/chathub-1.3.10-windows-installer.exe" \
     "dist/chathub-1.3.10-windows-installer.exe.sha256" \
     "dist/chathub-1.3.10-windows.zip" \
     "dist/chathub-1.3.10-windows.zip.sha256" \
     --title "Chat Hub 1.3.10" \
     --notes-file docs/releases/1.3.10.md
   ```

3. macOS-сборка 1.3.10 собрана 30.12.2026 и добавлена в релиз:

   ```bash
   cp "dist/chathub-1.3.10-macos-arm64.dmg" "dist/ChatHub-macOS-arm64.dmg"
   (cd dist && shasum -a 256 "ChatHub-macOS-arm64.dmg" > "ChatHub-macOS-arm64.dmg.sha256")
   gh release upload v1.3.10 \
     "dist/chathub-1.3.10-macos-arm64.dmg" \
     "dist/chathub-1.3.10-macos-arm64.dmg.sha256" \
     "dist/ChatHub-macOS-arm64.dmg" \
     "dist/ChatHub-macOS-arm64.dmg.sha256" \
     --clobber
   ```

   Legacy-алиас `ChatHub-macOS-arm64.dmg` нужен старым апдейтерам macOS
   (<= 1.3.5).

4. Linux-сборка 1.3.10 собрана 30.12.2026 и добавлена в релиз:

   ```bash
   bash installers/linux/build_linux_package.sh
   tar -czf "dist/chathub-1.3.10-linux-ffmpeg.tar.gz" -C installers/linux ffmpeg
   (cd dist && for f in *.sha256; do sha256sum -c "$f"; done)
   gh release upload v1.3.10 \
     "dist/chathub-1.3.10-linux-installer.run" \
     "dist/chathub-1.3.10-linux-installer.run.sha256" \
     "dist/chathub-1.3.10-linux-ffmpeg.tar.gz" \
     "dist/chathub-1.3.10-linux-ffmpeg.tar.gz.sha256" \
     --clobber
   ```

## Создание релиза `v1.3.9`

1. Соберите Windows-пакеты:

   ```bat
   installers\windows\build_windows_package.bat
   installers\windows\build_windows_installer.bat
   ```

2. Опубликуйте релиз и загрузите Windows-артефакты:

   ```bash
   gh release create v1.3.9 \
     "dist/chathub-1.3.9-windows-installer.exe" \
     "dist/chathub-1.3.9-windows-installer.exe.sha256" \
     "dist/chathub-1.3.9-windows.zip" \
     "dist/chathub-1.3.9-windows.zip.sha256" \
     --title "Chat Hub 1.3.9" \
     --notes-file docs/releases/1.3.9.md
   ```

   Linux- и macOS-сборки 1.3.9 добавляются после пересборки на целевых ОС.

## Создание релиза `v1.3.8`

1. Соберите Linux-пакет и архив ffmpeg:

   ```bash
   bash installers/linux/build_linux_package.sh
   tar -czf "dist/chathub-1.3.8-linux-ffmpeg.tar.gz" -C installers/linux ffmpeg
   (cd dist && for f in *.sha256; do sha256sum -c "$f"; done)
   ```

2. Опубликуйте релиз с Linux-артефактами:

   ```bash
   gh release create v1.3.8 \
     "dist/chathub-1.3.8-linux-installer.run" \
     "dist/chathub-1.3.8-linux-installer.run.sha256" \
     "dist/chathub-1.3.8-linux-ffmpeg.tar.gz" \
     "dist/chathub-1.3.8-linux-ffmpeg.tar.gz.sha256" \
     --title "Chat Hub 1.3.8" \
     --notes-file docs/releases/1.3.8.md
   ```

3. Windows-сборки 1.3.8 собраны 21.12.2026 и добавлены в релиз:

   ```bat
   installers\windows\build_windows_package.bat
   installers\windows\build_windows_installer.bat
   ```

   ```bash
   gh release upload v1.3.8 \
     "dist/chathub-1.3.8-windows-installer.exe" \
     "dist/chathub-1.3.8-windows-installer.exe.sha256" \
     "dist/chathub-1.3.8-windows.zip" \
     "dist/chathub-1.3.8-windows.zip.sha256" \
     --clobber
   ```

## Создание релиза `v1.3.7`

1. Соберите Linux-пакет и архив ffmpeg:

   ```bash
   bash installers/linux/build_linux_package.sh
   tar -czf "dist/chathub-1.3.7-linux-ffmpeg.tar.gz" -C installers/linux ffmpeg
   (cd dist && for f in *.sha256; do sha256sum -c "$f"; done)
   ```

2. Опубликуйте релиз с Linux-артефактами:

   ```bash
   gh release create v1.3.7 \
     "dist/chathub-1.3.7-linux-installer.run" \
     "dist/chathub-1.3.7-linux-installer.run.sha256" \
     "dist/chathub-1.3.7-linux-ffmpeg.tar.gz" \
     "dist/chathub-1.3.7-linux-ffmpeg.tar.gz.sha256" \
     --title "Chat Hub 1.3.7" \
     --notes-file docs/releases/1.3.7.md
   ```

3. macOS-сборка 1.3.7 собрана 21.12.2026 и добавлена в релиз:

   ```bash
   cp "dist/chathub-1.3.7-macos-arm64.dmg" "dist/ChatHub-macOS-arm64.dmg"
   (cd dist && shasum -a 256 "ChatHub-macOS-arm64.dmg" > "ChatHub-macOS-arm64.dmg.sha256")
   gh release upload v1.3.7 \
     "dist/chathub-1.3.7-macos-arm64.dmg" \
     "dist/chathub-1.3.7-macos-arm64.dmg.sha256" \
     "dist/ChatHub-macOS-arm64.dmg" \
     "dist/ChatHub-macOS-arm64.dmg.sha256" \
     --clobber
   ```

   Legacy-алиас `ChatHub-macOS-arm64.dmg` нужен старым апдейтерам macOS
   (<= 1.3.5).

4. Windows-сборки 1.3.7 собраны 21.12.2026 и добавлены в релиз:

   ```bat
   installers\windows\build_windows_package.bat
   installers\windows\build_windows_installer.bat
   ```

   ```bash
   gh release upload v1.3.7 \
     "dist/chathub-1.3.7-windows-installer.exe" \
     "dist/chathub-1.3.7-windows-installer.exe.sha256" \
     "dist/chathub-1.3.7-windows.zip" \
     "dist/chathub-1.3.7-windows.zip.sha256" \
     --clobber
   ```

## Создание релиза `v1.3.6`

1. Соберите Linux-пакет и архив ffmpeg:

   ```bash
   bash installers/linux/build_linux_package.sh
   tar -czf "dist/chathub-1.3.6-linux-ffmpeg.tar.gz" -C installers/linux ffmpeg
   (cd dist && for f in *.sha256; do sha256sum -c "$f"; done)
   ```

2. Опубликуйте релиз с Linux-артефактами:

   ```bash
   gh release create v1.3.6 \
     "dist/chathub-1.3.6-linux-installer.run" \
     "dist/chathub-1.3.6-linux-installer.run.sha256" \
     "dist/chathub-1.3.6-linux-ffmpeg.tar.gz" \
     "dist/chathub-1.3.6-linux-ffmpeg.tar.gz.sha256" \
     --title "Chat Hub 1.3.6" \
     --notes-file docs/releases/1.3.6.md
   ```

3. Windows-сборки 1.3.6 собраны 21.12.2026 и добавлены в релиз:

   ```bat
   installers\windows\build_windows_package.bat
   installers\windows\build_windows_installer.bat
   ```

   ```bash
   gh release upload v1.3.6 \
     "dist/chathub-1.3.6-windows-installer.exe" \
     "dist/chathub-1.3.6-windows-installer.exe.sha256" \
     "dist/chathub-1.3.6-windows.zip" \
     "dist/chathub-1.3.6-windows.zip.sha256" \
     --clobber
   ```

   macOS-сборка 1.3.6 (Apple Silicon) собрана 21.12.2026 и добавлена в релиз:

   ```bash
   cp "dist/chathub-1.3.6-macos-arm64.dmg" "dist/ChatHub-macOS-arm64.dmg"
   (cd dist && shasum -a 256 "ChatHub-macOS-arm64.dmg" > "ChatHub-macOS-arm64.dmg.sha256")
   gh release upload v1.3.6 \
     "dist/chathub-1.3.6-macos-arm64.dmg" \
     "dist/chathub-1.3.6-macos-arm64.dmg.sha256" \
     "dist/ChatHub-macOS-arm64.dmg" \
     "dist/ChatHub-macOS-arm64.dmg.sha256" \
     --clobber
   ```

   Legacy-алиас `ChatHub-macOS-arm64.dmg` нужен старым апдейтерам macOS
   (<= 1.3.5), которые ещё ищут неверсионированное имя.

## Создание релиза `v1.3.5`

1. Убедитесь, что сборки в `dist/` актуальны и их контрольные суммы совпадают:

   ```bash
   (cd dist && for f in *.sha256; do shasum -a 256 -c "$f"; done)
   ```

   Файлы `dist/chathub-1.3.5-windows-installer.exe.sha256` и
   `dist/chathub-1.3.5-windows.zip.sha256`, созданные на Windows, могут иметь
   перевод строк CRLF — тогда проверяйте хеши вручную или через Git Bash.

2. Соберите архив ffmpeg для сборки Linux-пакета (в git он не входит) и
   legacy-алиас macOS для старых версий апдейтера (<= 1.3.5):

   ```bash
   tar -czf "dist/chathub-1.3.5-linux-ffmpeg.tar.gz" -C installers/linux ffmpeg
   cp "dist/chathub-1.3.5-macos-arm64.dmg" "dist/ChatHub-macOS-arm64.dmg"
   (cd dist && shasum -a 256 "ChatHub-macOS-arm64.dmg" > "ChatHub-macOS-arm64.dmg.sha256")
   ```

3. Создайте релиз со своими заметками и прикрепите файлы:

   ```bash
   gh release create v1.3.5 \
     "dist/chathub-1.3.5-linux-installer.run" \
     "dist/chathub-1.3.5-linux-installer.run.sha256" \
     "dist/chathub-1.3.5-windows-installer.exe" \
     "dist/chathub-1.3.5-windows-installer.exe.sha256" \
     "dist/chathub-1.3.5-windows.zip" \
     "dist/chathub-1.3.5-windows.zip.sha256" \
     "dist/chathub-1.3.5-linux-ffmpeg.tar.gz" \
     "dist/chathub-1.3.5-linux-ffmpeg.tar.gz.sha256" \
     "dist/chathub-1.3.5-macos-arm64.dmg" \
     "dist/chathub-1.3.5-macos-arm64.dmg.sha256" \
     "dist/ChatHub-macOS-arm64.dmg" \
     "dist/ChatHub-macOS-arm64.dmg.sha256" \
     "installers/windows/codecs/qt672-codecs.zip" \
     "installers/macos/codecs/qt672-macos-codecs.tar.xz" \
     --title "Chat Hub 1.3.5" \
     --notes-file docs/releases/1.3.5.md
   ```

   `dist/Chat Hub.app` и `dist/Chat Hub Setup.app` отдельно прикреплять не
   нужно: оба уже внутри `chathub-1.3.5-macos-arm64.dmg`.

4. Проверьте страницу релиза в браузере: все файлы доступны, размеры
   совпадают, описание отображается.

## Сборка из чистого клона

После `git clone` в репозитории нет `dist/`, `ffmpeg/*.so*` и архивов
кодеков. Скачайте ассеты релиза и разместите их:

```bash
gh release download v1.3.5 -R wellpopoff/ChatHub \
  -p "qt672-codecs.zip" \
  -p "qt672-macos-codecs.tar.xz" \
  -p "chathub-1.3.5-linux-ffmpeg.tar.gz" -D /tmp/chathub-assets

cp /tmp/chathub-assets/qt672-codecs.zip installers/windows/codecs/
cp /tmp/chathub-assets/qt672-macos-codecs.tar.xz installers/macos/codecs/
tar -xzf /tmp/chathub-assets/chathub-1.3.5-linux-ffmpeg.tar.gz -C installers/linux
```

Либо скачайте файлы вручную со страницы **Releases** и положите:

- `installers/windows/codecs/qt672-codecs.zip` (SHA-256
  `0e10aa4710145a138f2c1dc48baad874843a47a1eb6909519d32f277cc00bd12`);
- `installers/macos/codecs/qt672-macos-codecs.tar.xz` (SHA-256
  `14671a9cc9e8f168f99fd63b2d54d5bc6c9ec28f2c03adca38103df15b7a7882`);
- `installers/linux/ffmpeg/` — распакованный каталог `ffmpeg` из архива
  `chathub-1.3.5-linux-ffmpeg.tar.gz`.

После этого работают инструкции `docs/BUILD_LINUX.md`,
`docs/BUILD_WINDOWS.md`, `docs/BUILD_MACOS.md`.

Для macOS-сборки в облачной/синхронизируемой папке вынесите окружение:

```bash
CHATHUB_MACOS_VENV="$HOME/Library/Caches/chathub-macos-venv" \
  bash installers/macos/build_macos.command
```

## Рекомендуемые настройки репозитория на GitHub

- **Description:** `Chat Hub — Яндекс Телемост и MAX в одном окне (Linux, Windows, macOS). Код частично написан с помощью ИИ.`.
- **Topics:** `python`, `qt`, `qtwebengine`, `pyside6`, `pyqt6`, `linux`, `windows`, `macos`, `telemost`, `max`, `ai-assisted`.
- Включите **Private vulnerability reporting** (Security → Advisories), чтобы
  работал [SECURITY.md](../SECURITY.md).
- Не включайте GitHub Actions с секретами, если в них нет необходимости;
  в репозитории достаточно базового workflow проверки синтаксиса
  `.github/workflows/ci.yml`.

## SHA-256 артефактов 1.3.10

| Артефакт | SHA-256 |
|---|---|
| `chathub-1.3.10-linux-installer.run` | `90b69e14f80719109cc281c15e006ff3e1c7600176cc206f0a8f299551d824a6` |
| `chathub-1.3.10-linux-ffmpeg.tar.gz` | `b55bef2e8510fa15ad0aa00036bdd510c4c768cb599f473d42b4fdcc913fc5cf` |
| `chathub-1.3.10-windows-installer.exe` | `8d6572b83dc6405c5c024dd60fc795804380acbc6526b7d57bc9b2cd9b2cefdf` |
| `chathub-1.3.10-windows.zip` | `53714e48373fea6b06e2fe579698c3c088608cef9474fb10a6d08e6de5540826` |
| `chathub-1.3.10-macos-arm64.dmg` | `cef6f78745da8c3fbba00cee091b4b0bdfca9d0c58f0319ad1877bd1e730fa1f` |
| `ChatHub-macOS-arm64.dmg` (legacy-алиас) | `cef6f78745da8c3fbba00cee091b4b0bdfca9d0c58f0319ad1877bd1e730fa1f` |

## SHA-256 артефактов 1.3.9

| Артефакт | SHA-256 |
|---|---|
| `chathub-1.3.9-windows-installer.exe` | `55f70f94ca16fa91b934ec202c5759312a3d9d61b0efc17f15a91d9d2fb5c147` |
| `chathub-1.3.9-windows.zip` | `d09a2ccd146951a53e624f4f15e5ced4045f7bb2d25aacb962beb846835faab0` |

## SHA-256 артефактов 1.3.8

| Артефакт | SHA-256 |
|---|---|
| `chathub-1.3.8-linux-installer.run` | `b3c239433b5bc46c7a0d9f68fcde32c36bc7883eba298af3a47fe39c6c2112f4` |
| `chathub-1.3.8-linux-ffmpeg.tar.gz` | `b55bef2e8510fa15ad0aa00036bdd510c4c768cb599f473d42b4fdcc913fc5cf` |
| `chathub-1.3.8-windows-installer.exe` | `a2654af56b6c64fe3ed538c47f601246554a449541cfb5eae3d870905b5bec96` |
| `chathub-1.3.8-windows.zip` | `66d96900211ff04246f42497c43a5b97b291dc674ecfd246d2a9b1741c1e4b83` |

## SHA-256 артефактов 1.3.7

| Артефакт | SHA-256 |
|---|---|
| `chathub-1.3.7-linux-installer.run` | `12e9b8a604cdea5ae290e300c46ac08252674f902eb14a1972d046153c8a93a7` |
| `chathub-1.3.7-linux-ffmpeg.tar.gz` | `b55bef2e8510fa15ad0aa00036bdd510c4c768cb599f473d42b4fdcc913fc5cf` |
| `chathub-1.3.7-macos-arm64.dmg` | `1877791311e32f782f5e6d6a5237c8e6bafdc16a96347318480dd6d24beb2621` |
| `ChatHub-macOS-arm64.dmg` (legacy-алиас) | `1877791311e32f782f5e6d6a5237c8e6bafdc16a96347318480dd6d24beb2621` |
| `chathub-1.3.7-windows-installer.exe` | `5e45e73142c86b2bd8cb27e8734219a7f390022ac817ffa4da259fb954fdbf4b` |
| `chathub-1.3.7-windows.zip` | `032b0de1a6e11d38b6c06f8d86e0c5a6b2604da588d7273b2ed1ab5eba53e0dc` |

## SHA-256 артефактов 1.3.6

| Артефакт | SHA-256 |
|---|---|
| `chathub-1.3.6-linux-installer.run` | `89a1652aec47f9949740114016e84bdb5088af410968b85d065857197cb44e7c` |
| `chathub-1.3.6-linux-ffmpeg.tar.gz` | `840b5522d2b7b3e692648664b999c7df04a9dfad9de0b1ba316c70eb6c639f5e` |
| `chathub-1.3.6-windows-installer.exe` | `ef0b1dbd3c154fd5df560f854bbfd2153c9b3a59deec44ac1461181fe00dc2dc` |
| `chathub-1.3.6-windows.zip` | `9eb0a883f8a875388087f9fd301f9ea1c5529d183b6940a517fc1acc38aac558` |
| `chathub-1.3.6-macos-arm64.dmg` | `8f7fadf37841bc111b0eb2eb0a99f1474d574d0b7af2942ca3507d845e144347` |
| `ChatHub-macOS-arm64.dmg` (legacy-алиас) | `8f7fadf37841bc111b0eb2eb0a99f1474d574d0b7af2942ca3507d845e144347` |

## SHA-256 артефактов 1.3.5

| Артефакт | SHA-256 |
|---|---|
| `chathub-1.3.5-linux-installer.run` | `86a5fdcdd7d8e563e182b0e913cae06497995c1f8364eb8803c6ba8ec5f6c287` |
| `chathub-1.3.5-windows-installer.exe` | `5b01222c1fb86a0c8314354d22136315045c382d28a331c70e5ca0147f64d841` |
| `chathub-1.3.5-windows.zip` | `301caf32a743d1514208cf3bb1e0b74f5435d1021461e8bd808ecab196febf34` |
| `chathub-1.3.5-macos-arm64.dmg` | `50cf4300ea43ea35f81657254a9ce40959ee1840934a45f507d9e2358bcafbb4` |
| `ChatHub-macOS-arm64.dmg` (legacy-алиас) | `50cf4300ea43ea35f81657254a9ce40959ee1840934a45f507d9e2358bcafbb4` |
| `qt672-codecs.zip` | `0e10aa4710145a138f2c1dc48baad874843a47a1eb6909519d32f277cc00bd12` |
| `qt672-macos-codecs.tar.xz` | `14671a9cc9e8f168f99fd63b2d54d5bc6c9ec28f2c03adca38103df15b7a7882` |
| `chathub-1.3.5-linux-ffmpeg.tar.gz` | `6691bb92292b4a7429aacb99c6706cb8fee047da97ebafa6487164eedb5feb59` |

Windows-установщик и ZIP полностью офлайн: внутри `runtime.zip` с Python 3.12,
PyQt6/QtWebEngine 6.7.2 и кодеками H.264/AAC. Новый macOS-апдейтер ищет
версионированный DMG, затем fallback на legacy-имя; старые апдейтеры
macOS (<= 1.3.5) находят legacy-алиас `ChatHub-macOS-arm64.dmg`.
