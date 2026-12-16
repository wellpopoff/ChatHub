# Публикация Chat Hub на GitHub

Репозиторий подготовлен для GitHub: в git хранятся только исходники,
документация и скрипты. Тяжёлые бинарные файлы исключены через `.gitignore` и
публикуются в **GitHub Releases** (лимит GitHub — 100 МБ на файл, поэтому
хранить их в обычном git нельзя).

## Что в git, а что в Releases

| Файл / каталог | В git | Где публиковать |
|---|---|---|
| `src/`, `docs/`, `assets/`, `installers/` (скрипты и README) | да | — |
| `README.md`, `CHANGELOG.md`, `LICENSE`, `CONTRIBUTING.md`, `SECURITY.md` | да | — |
| `dist/` (готовые `.exe`, `.zip`, `.run`, `.dmg`, `.app`, `.sha256`) | нет | Release `v1.3.5` |
| `build/`, `build_macos.log`, `.venv*`, `__pycache__/` | нет | не публиковать |
| `installers/macos/codecs/qt672-macos-codecs.tar.xz` (120 МБ) | нет | Release `v1.3.5` |
| `installers/windows/codecs/qt672-codecs.zip` (88 МБ) | нет | Release `v1.3.5` |
| `installers/linux/ffmpeg/*.so*` (~87 МБ) | нет | архив `chathub-1.3.5-linux-ffmpeg.tar.gz` в Release `v1.3.5` |

В репозитории остаются README кодеков и исходный код; при чистом клоне
бинарные ассеты нужно скачать из Release и положить на место (см. ниже).

## Первая публикация репозитория

Локальный git-репозиторий уже инициализирован, ветка `main`, первый коммит
сделан. Создайте удалённый репозиторий и отправьте ветку:

```bash
cd ChatHub
git status
gh repo create ChatHub --public --source=. --remote=origin --push
```

Если репозиторий уже создан вручную:

```bash
git remote add origin https://github.com/<USER>/ChatHub.git
git push -u origin main
```

Не добавляйте в git `dist/`, `build/`, `.venv*`, логи, `UserData` и
бинарные ассеты кодеков. Проверка перед push:

```bash
git status --short
git ls-files -z | xargs -0 du -h | sort -h | tail -20
git ls-files | grep -E '(^dist/|^build/|\.venv|__pycache__|\.log$)' || echo "OK: лишнего нет"
```

## Создание релиза `v1.3.5`

1. Убедитесь, что сборки в `dist/` актуальны и их контрольные суммы совпадают:

   ```bash
   (cd dist && for f in *.sha256; do shasum -a 256 -c "$f"; done)
   ```

   Файлы `dist/chathub-1.3.5-windows-installer.exe.sha256` и
   `dist/chathub-1.3.5-windows.zip.sha256`, созданные на Windows, могут иметь
   перевод строк CRLF — тогда проверяйте хеши вручную или через Git Bash.

2. Соберите архив ffmpeg для сборки Linux-пакета (в git он не входит):

   ```bash
   tar -czf "dist/chathub-1.3.5-linux-ffmpeg.tar.gz" -C installers/linux ffmpeg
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
     "dist/ChatHub-macOS-arm64.dmg" \
     "dist/ChatHub-macOS-arm64.dmg.sha256" \
     "dist/chathub-1.3.5-linux-ffmpeg.tar.gz" \
     "dist/chathub-1.3.5-linux-ffmpeg.tar.gz.sha256" \
     "installers/windows/codecs/qt672-codecs.zip" \
     "installers/macos/codecs/qt672-macos-codecs.tar.xz" \
     --title "Chat Hub 1.3.5" \
     --notes-file docs/releases/1.3.5.md
   ```

   `dist/Chat Hub.app` и `dist/Chat Hub Setup.app` отдельно прикреплять не
   нужно: оба уже внутри `ChatHub-macOS-arm64.dmg`.

4. Проверьте страницу релиза в браузере: все файлы доступны, размеры
   совпадают, описание отображается.

## Сборка из чистого клона

После `git clone` в репозитории нет `dist/`, `ffmpeg/*.so*` и архивов
кодеков. Скачайте ассеты релиза и разместите их:

```bash
gh release download v1.3.5 -R <USER>/ChatHub \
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

## SHA-256 артефактов 1.3.5

| Артефакт | SHA-256 |
|---|---|
| `chathub-1.3.5-linux-installer.run` | `86a5fdcdd7d8e563e182b0e913cae06497995c1f8364eb8803c6ba8ec5f6c287` |
| `chathub-1.3.5-windows-installer.exe` | `67686ab0ab9850d3482c479d85d03f54339fac0536fb862d952772d590648aec` |
| `chathub-1.3.5-windows.zip` | `17b096ab701f38d7455886375ca37ea0c98f6b4375f24204b08d21485f4556eb` |
| `qt672-codecs.zip` | `0e10aa4710145a138f2c1dc48baad874843a47a1eb6909519d32f277cc00bd12` |
| `qt672-macos-codecs.tar.xz` | `14671a9cc9e8f168f99fd63b2d54d5bc6c9ec28f2c03adca38103df15b7a7882` |
| `chathub-1.3.5-linux-ffmpeg.tar.gz` | `6691bb92292b4a7429aacb99c6706cb8fee047da97ebafa6487164eedb5feb59` |

Windows-установщик и ZIP полностью офлайн: внутри `runtime.zip` с Python 3.12,
PyQt6/QtWebEngine 6.7.2 и кодеками H.264/AAC. Хеш `ChatHub-macOS-arm64.dmg`
заполняется после пересборки на macOS.
