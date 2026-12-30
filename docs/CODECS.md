# Кодеки видео: Linux, Windows, macOS

## Почему видео не играет

Веб-версии MAX и Телемоста отдают видео в сообщениях как **MP4/H.264/AAC**.
Если в QtWebEngine нет проприетарных декодеров H.264/AAC, `<video>` не
воспроизводится: `canPlayType('video/mp4; codecs="avc1..., mp4a..."')`
возвращает пустую строку.

## Linux

QtWebEngine из Fedora линкуется с системным `libavcodec.so.63`, а
`ffmpeg-free` отключает H.264/HEVC. Поэтому в пакет вшиты библиотеки
ffmpeg (`installers/linux/ffmpeg/`), а `run_linux.sh`/`start_linux.sh`
подключают их через `LD_LIBRARY_PATH`.

Проверка:

```bash
LD_LIBRARY_PATH=/home/$USER/.local/share/ChatHub/ffmpeg \
  python3 app.py --codec-check
```

Ожидается `"h264_aac":"probably"` и код возврата 0.

## Windows и macOS

Официальные колёса `PyQt6-WebEngine` и `PySide6-WebEngine` собраны **без
проприетарных кодеков** (проверено: H.264/AAC возвращают пустую строку).
FFmpeg в `Qt6WebEngineCore.dll` / `QtWebEngineCore.framework` встроен
статически, поэтому положить рядом `avcodec-*.dll` или `.dylib` и
подменить его нельзя.

**Решение:** QtWebEngine 6.7.2 из сборки Fsu0413 с
`-DFEATURE_webengine_proprietary_codecs=ON` — файлы `Qt6WebEngineCore.dll`
(Windows) и `QtWebEngine*.framework` (macOS) подменяются в зафиксированном
стеке PyQt6 6.7.1 / Qt 6.7.2 / WebEngine 6.7.0. Для сборки из исходников
нужны кодек-архивы из GitHub Releases:
`installers/windows/codecs/qt672-codecs.zip` и
`installers/macos/codecs/qt672-macos-codecs.tar.xz`. На Windows готовый
`runtime.zip` с уже применённым патчем встраивается в установщик и portable
ZIP (офлайн-установка). На macOS патч применяется в `build_macos.command`
до PyInstaller, после замены `.app` пересобирается и подписывается.

### Проверка в собранном приложении

```bat
REM Windows — из папки установки/portable-пакета
runtime\python.exe app.py --codec-check
```

```bash
# macOS
"Chat Hub.app/Contents/MacOS/Chat Hub" --codec-check
# Linux (из папки приложения, с LD_LIBRARY_PATH на ffmpeg/)
python3 app.py --codec-check
```

Вывод:

```
CODECS {"h264_aac":"probably","h264":"probably","hevc":"probably","vp9_opus":"probably","av1":"probably"}
```

Код возврата 0 — H.264/AAC есть; 2 — кодеков нет.

### Что должно попасть в установщик Windows/macOS

- `Chat Hub.app` / `Chat Hub.exe` с codec-enabled QtWebEngine;
- `GUIDE.md` и встроенная «Справка»;
- проверка `--codec-check` в мастере/после установки;
- если проверка не прошла — предупреждение пользователю, а не молчаливое
  «видео не играет».

Статус:

- **Linux:** кодеки вшиты и проверены (`installers/linux/ffmpeg/`), архив
  `chathub-1.3.10-linux-ffmpeg.tar.gz` приложен к Release v1.3.10.
- **Windows:** начиная с 1.3.1 сборка использует кодек-патч
  (`installers/windows/codecs/qt672-codecs.zip`, Qt 6.7.2 Fsu0413,
  `-DFEATURE_webengine_proprietary_codecs=ON`; стек PyQt6 6.7.1 / Qt 6.7.2
  зафиксирован, пункт обновления Chromium скрыт). В 1.3.10 готовый
  `runtime.zip` с патчем встроен в `chathub-1.3.10-windows-installer.exe` и
  `chathub-1.3.10-windows.zip` — установка офлайн, `--codec-check` → 0.
- **macOS:** начиная с 1.3.1 сборка собирается с кодек-патчем
  `installers/macos/codecs/qt672-macos-codecs.tar.xz` (120 МБ, SHA-256
  `14671a9cc9e8f168f99fd63b2d54d5bc6c9ec28f2c03adca38103df15b7a7882`;
  Qt 6.7.2 macOS Universal Fsu0413, `q6_7mal` с
  `-DFEATURE_webengine_proprietary_codecs=ON`, исходный архив с MD5
  `4d6808a59c68c7c6b3b983a9858a4f2a`):
  `build_macos.command` фиксирует стек PyQt6 6.7.1 / Qt 6.7.2 / WebEngine 6.7.0,
  подменяет `QtWebEngine*.framework` в `.venv-macos` до PyInstaller и проверяет
  кодеки до и после сборки. Пункт обновления Chromium на macOS скрыт.
  Пакет macOS 1.3.5 собран 17.12.2026 на Apple Silicon с этим патчем:
  `chathub-1.3.5-macos-arm64.dmg` (SHA-256
  `50cf4300ea43ea35f81657254a9ce40959ee1840934a45f507d9e2358bcafbb4`),
  `--codec-check` → 0 (`h264_aac: probably`), установщик проверяет кодеки;
  DMG опубликован в Release v1.3.5. Пакет macOS 1.3.6 собран 21.12.2026 с
  тем же патчем: `chathub-1.3.6-macos-arm64.dmg` (SHA-256
  `8f7fadf37841bc111b0eb2eb0a99f1474d574d0b7af2942ca3507d845e144347`),
  `--codec-check` → все `probably` (код 0), DMG и legacy-алиас
  опубликованы в Release v1.3.6. Пакет macOS 1.3.7 собран 21.12.2026 с тем
  же патчем: `chathub-1.3.7-macos-arm64.dmg` (SHA-256
  `1877791311e32f782f5e6d6a5237c8e6bafdc16a96347318480dd6d24beb2621`),
  `--codec-check` → все `probably` (код 0), DMG и legacy-алиас
  опубликованы в Release v1.3.7. Пакет macOS 1.3.10 собран 30.12.2026 с тем
  же патчем: `chathub-1.3.10-macos-arm64.dmg` (SHA-256
  `cef6f78745da8c3fbba00cee091b4b0bdfca9d0c58f0319ad1877bd1e730fa1f`),
  `--codec-check` → все `probably` (код 0), DMG и legacy-алиас
  опубликованы в Release v1.3.10.

Установщик `Chat Hub Setup.app` проверяет кодеки автоматически: запускает
`Chat Hub.app/Contents/MacOS/Chat Hub --codec-check` (в т.ч. после установки)
и показывает предупреждение, если H.264/AAC не поддерживаются; установка при
этом не блокируется. Проверка доступна в `--check` и в таблице проверок
мастера. Подробная пошаговая инструкция по сборке патча —
`docs/agents/AGENT_MACOS_REBUILD_CODECS.md`.
