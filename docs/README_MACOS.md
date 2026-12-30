# Chat Hub для macOS

Версия: **1.3.10**. Требуется macOS 12+ и Apple Silicon (arm64).

## Режимы установки

- **Интеграция в систему**: `Chat Hub.app` в `/Applications` или
  `~/Applications`, данные в `~/Library/Application Support/ChatHub`.
- **Портативная версия**: папка с `Chat Hub.app`, `Portable.command` и
  `data/`; данные и настройки внутри папки, без копирования в `/Applications`.

Подробности: `docs/INSTALLER_MACOS.md`.

## Графический установщик

В DMG есть **Chat Hub Setup** — мастер на Qt:

1. проверка macOS/Apple Silicon, файлов приложения, подписи и места;
2. режим: интеграция (Applications) или портативная папка;
3. первый профиль (имя и мессенджеры);
4. установка и кнопка **«Справка»**.

Без графического интерфейса:

```bash
"Chat Hub Setup.app/Contents/MacOS/Chat Hub Setup" --check
"Chat Hub Setup.app/Contents/MacOS/Chat Hub Setup" --auto --portable \
  --dir ~/ChatHub --profile Main --services both --no-run
```

## Установка

1. Откройте `chathub-1.3.10-macos-arm64.dmg`.
2. Перетащите **Chat Hub** в папку **Applications** — или запустите
   **Chat Hub Setup**, чтобы выбрать режим (интеграция/портативный) и
   создать первый профиль.
3. Запустите **Chat Hub** из Launchpad или Applications.

При обновлении, если Chat Hub ещё запущен (закрытие окна на macOS скрывает
его в трей/строку меню, процесс остаётся), мастер сам закроет приложение
перед копированием новой версии.

Если macOS пишет, что разработчик не может быть проверен:

- нажмите на приложение правой кнопкой → **«Открыть»** → **«Открыть»**;
- или выполните в Terminal:

```bash
xattr -dr com.apple.quarantine "/Applications/Chat Hub.app"
```

## Разрешения

При первом звонке разрешите:

- **Микрофон**;
- **Камера**;
- **Запись экрана** (для демонстрации).

Если запретили случайно:

**System Settings** → **Privacy & Security** → **Microphone / Camera /
Screen Recording** → включите **Chat Hub** → перезапустите приложение.

В самом Chat Hub должен быть включён переключатель
**«Безопасность» → «Камера и микрофон»**.

## Где хранятся данные

```
~/Library/Application Support/ChatHub/UserData/
```

Журнал:

```
~/Library/Logs/ChatHub/chathub.log
```

## Диагностика

Меню **«Система»**:

- **«Собрать диагностику…»** (`Cmd+Shift+D`) — ZIP с журналом, звуком,
  сетью, порталом и состоянием страницы;
- **«Открыть журнал»** — `chathub.log`.

## Кодеки видео

В сборку 1.3.10 встроен QtWebEngine 6.7.2 с патчем кодеков H.264/AAC
(`installers/macos/codecs/qt672-macos-codecs.tar.xz`), поэтому видео MP4
в MAX/Телемосте воспроизводится. Официальные колёса PyQt6-WebEngine таких
кодеков не содержат.

Проверить кодеки в установленном приложении:

```bash
"/Applications/Chat Hub.app/Contents/MacOS/Chat Hub" --codec-check
```

Ожидается строка `CODECS {... "h264_aac":"probably" ...}` и код возврата 0.
Установщик **Chat Hub Setup** проверяет кодеки автоматически и предупреждает,
если сборка без H.264/AAC.

Пункт «Проверить обновление Chromium…» на macOS скрыт: QtWebEngine 6.7.2
зафиксирован вместе с патчем кодеков, обновления Chromium выходят вместе
с новой версией Chat Hub.

## Удаление

1. Выйдите через меню Chat Hub → **«Выход»** (или трей).
2. Удалите `/Applications/Chat Hub.app`.
3. При необходимости удалите данные:

```bash
rm -rf ~/Library/Application\ Support/ChatHub
rm -rf ~/Library/Logs/ChatHub
```
