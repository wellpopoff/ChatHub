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

Чтобы H.264/AAC реально были в установщике Windows/macOS, нужен один из
вариантов:

1. **QtWebEngine, собранный с `-webengine-proprietary-codecs`** (рекомендуется
   для сохранения текущей архитектуры на Qt).
   - Собрать QtWebEngine той же версии (6.12/6.140), что и PyQt6/PySide6,
     с флагом `-webengine-proprietary-codecs`.
   - Заменить в пакете `Qt6WebEngineCore.dll` (Windows) или
     `QtWebEngineCore.framework` (macOS) на собранные с кодеками.
   - На macOS пересобрать/подписать `.app` после замены.
   - Проверить `--codec-check`; должно быть `"h264_aac":"probably"`.
2. **Системный webview с кодеками**: WebView2 (Windows) и WKWebView
   (macOS) содержат H.264/AAC. Это отдельная миграция с QtWebEngine,
   а не правка установщика.

### Проверка в собранном приложении

```bat
REM Windows
Chat Hub.exe --codec-check
```

```bash
# macOS
"Chat Hub.app/Contents/MacOS/Chat Hub" --codec-check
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

Статус: на Linux кодеки вшиты и проверены (`installers/linux/ffmpeg/`).
Начиная с 1.3.1 сборка Windows собирается с кодек-патчем `installers/windows/codecs/`
(`qt672-codecs.zip`, Qt 6.7.2 Fsu0413, `-DFEATURE_webengine_proprietary_codecs=ON`;
стек PyQt6 6.7.1 / Qt 6.7.2 зафиксирован, пункт обновления Chromium скрыт).

Начиная с 1.3.1 сборка macOS собирается с кодек-патчем
`installers/macos/codecs/qt672-macos-codecs.tar.xz` (120 МБ, SHA-256
`14671a9cc9e8f168f99fd63b2d54d5bc6c9ec28f2c03adca38103df15b7a7882`;
Qt 6.7.2 macOS Universal Fsu0413, `q6_7mal` с
`-DFEATURE_webengine_proprietary_codecs=ON`, исходный архив с MD5
`4d6808a59c68c7c6b3b983a9858a4f2a`):
`build_macos.command` фиксирует стек PyQt6 6.7.1 / Qt 6.7.2 / WebEngine 6.7.0,
подменяет `QtWebEngine*.framework` в `.venv-macos` до PyInstaller и проверяет
кодеки до и после сборки. Пункт обновления Chromium на macOS скрыт.

Установщик `Chat Hub Setup.app` проверяет кодеки автоматически: запускает
`Chat Hub.app/Contents/MacOS/Chat Hub --codec-check` (в т.ч. после установки)
и показывает предупреждение, если H.264/AAC не поддерживаются; установка при
этом не блокируется. Проверка доступна в `--check` и в таблице проверок
мастера. Подробная пошаговая инструкция по сборке патча —
`docs/agents/AGENT_MACOS_REBUILD_CODECS.md`.
