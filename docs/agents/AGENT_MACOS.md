# Задание для агента: сборка Chat Hub на macOS

> **Стартовый промпт (скопируйте в чат вместе с этим файлом):**
>
> Ты — агент на macOS. Прочитай этот файл целиком и выполни задание.
> Проект Chat Hub лежит в открытой папке. Собери актуальную версию
> `.app`/`.dmg`, проверь паритет функций с Linux, собери Qt-установщик
> с режимами «интеграция / portable» и встроенным руководством,
> протестируй и отчитайся. Не трогай `UserData`, Linux-ветку и не коммить
> сертификаты.

## 1. Контекст

Chat Hub — приложение для Яндекс Телемоста и MAX в одном окне.
Версия — в файле `VERSION` (в этом релизе 1.3.6).

Структура:

```
src/                 app.py, ui_kde.py, ui_desktop.py
assets/              chathub.png
installers/macos/    build_macos.command, chathub.spec, setup.spec,
                     installer_macos.py, installer_gui.py,
                     create_signing_cert.command, setup_macos.sh,
                     start_macos.command
docs/                BUILD_MACOS.md, INSTALLER_MACOS.md,
                     FEATURE_PARITY.md, guides/MACOS.md
dist/                готовые артефакты
```

Обязательно прочитай:

- `docs/BUILD_MACOS.md`
- `docs/INSTALLER_MACOS.md`
- `docs/FEATURE_PARITY.md`
- `docs/CODECS.md`
- `docs/guides/MACOS.md`

## 2. Цель

1. Собрать `dist/Chat Hub.app` и `dist/chathub-1.3.6-macos-arm64.dmg`.
2. Реализовать/собрать `Chat Hub Setup.app` (Qt-мастер).
3. Встроить `docs/guides/MACOS.md`:
   - в установщик (кнопка «Справка»);
   - в приложение (`Contents/Resources/GUIDE.md`).
4. Проверить TCC-разрешения и паритет функций.
5. **Проверить кодеки видео**: `Chat Hub.app/Contents/MacOS/Chat Hub --codec-check`
   должен вернуть `"h264_aac":"probably"` (код 0). Официальные колёса
   PyQt6-WebEngine не содержат H.264/AAC — при коде 2 нужно собрать/подставить
   `QtWebEngineCore.framework` с `-webengine-proprietary-codecs` по
   `docs/CODECS.md`. Пошаговая инструкция с готовым решением — в
   `docs/agents/AGENT_MACOS_REBUILD_CODECS.md`.
6. Подписать/нотаризовать, если есть сертификат.
7. Отчитаться.

## 3. Жёсткие правила

- Не удалять данные `~/Library/Application Support/ChatHub`.
- Не менять Linux/Windows без необходимости.
- Не коммитить сертификаты, Apple ID, пароли приложений.
- Не запускать сборку через `sudo`.
- Перед notarization/подписью сообщить, что нужны Developer ID
  и учётные данные.
- Если архитектура не arm64 — остановиться и объяснить.

## 4. Шаг 0. Проверка окружения

```bash
sw_vers
uname -m
xcode-select -p
df -h .
cat VERSION
ls src
pgrep -fl "Chat Hub.app" || true
```

Требуется macOS 12+, Apple Silicon (arm64), Xcode CLT, интернет.

## 5. Шаг 1. Сборка .app/.dmg

```bash
bash installers/macos/build_macos.command
```

Ожидаемый результат:

```
dist/Chat Hub.app
dist/chathub-1.3.6-macos-arm64.dmg
```

Скрипт сам ставит Python/PyQt6/PyInstaller в `.venv-macos`, генерирует
`chathub.icns`, собирает `.app`, подписывает ad-hoc и делает DMG.

## 6. Шаг 2. Тест приложения

1. Запусти `dist/Chat Hub.app`.
2. Разреши микрофон, камеру, запись экрана.
3. Проверь профили, вкладки, звонки, демонстрацию экрана.
4. Проверь `GUIDE.md` в `Contents/Resources` и меню
   **Система → Справка**.

## 7. Шаг 3. Qt-установщик

В 1.3.0 мастер реализован по `docs/INSTALLER_MACOS.md`
(`installer_macos.py` + `installer_gui.py` + `setup.spec`), в 1.3.1
пересобран с проверкой кодеков H.264/AAC (15.12.2026). В 1.3.6 нужно
пересобрать и проверить обновление 1.3.5 → 1.3.6. При повторной сборке
проверьте:

- `installers/macos/installer_macos.py` — ядро;
- `installers/macos/installer_gui.py` — QWizard;
- проверки macOS/arm64/места/запущенного приложения;
- режимы:
  - интеграция — `Chat Hub.app` в `/Applications` или `~/Applications`;
  - portable — папка с `Chat Hub.app`, `Portable.command`, `data/`;
- копирование через `ditto`;
- снятие quarantine, `codesign --verify`;
- первый профиль;
- **встроенное руководство** `docs/guides/MACOS.md`;
- кнопка **«Справка»**.

Портативный запуск:

```bash
#!/bin/bash
DIR="$(cd "$(dirname "$0")" && pwd)"
CHATHUB_DATA_DIR="$DIR/data" \
  "$DIR/Chat Hub.app/Contents/MacOS/Chat Hub"
```

Сборка мастера выполняется автоматически в `build_macos.command`
(`installers/macos/setup.spec`), payload `Chat Hub.app` встраивается в
`Contents/Resources/payload.zip`. Отдельная ручная сборка не нужна.

Проверка:

```bash
"dist/Chat Hub Setup.app/Contents/MacOS/Chat Hub Setup" --check
```

## 7.1. Автообновление

В 1.3.1 добавлено автообновление (`src/updater.py`): пункт «Система → Проверить обновления…», автопроверка GitHub Releases `wellpopoff/ChatHub`, подтверждение пользователя, SHA-256, helper в `app.py`. Убедитесь, что `updater` включён в `.app` (PyInstaller hidden import/анализ), и проверьте пункт меню. В 1.3.6 проверьте обновление 1.3.5 → 1.3.6 через GitHub Release. Подробно — `docs/UPDATER.md`.

В 1.3.5 добавлена автозагрузка (`src/autostart.py`): пункт «Система → Запуск вместе с системой», `LaunchAgent` `ru.chathub.desktop.autostart.plist` в `~/Library/LaunchAgents`. Убедитесь, что `autostart` включён в hidden imports PyInstaller, и проверьте удаление plist при `--uninstall`.

## 8. Шаг 4. Подпись и notarization

Если есть Developer ID Application:

```bash
codesign --force --deep --options runtime --timestamp \
  --sign "Developer ID Application: ..." "dist/Chat Hub.app"

xcrun notarytool submit "dist/chathub-1.3.6-macos-arm64.dmg" \
  --apple-id ... --team-id ... --password ... --wait
xcrun stapler staple "dist/chathub-1.3.6-macos-arm64.dmg"
xcrun stapler staple "dist/Chat Hub.app"
spctl --assess --type execute --verbose "dist/Chat Hub.app"
```

Если сертификата нет — сделать ad-hoc подпись и отметить в отчёте.

## 9. Шаг 5. Проверка функций и TCC

Проверь:

- профили и изоляция;
- вкладки, непрочитанные;
- **«Вернуться в чат» — отдельный пункт строки меню** (не внутри «Вид»);
- уведомления, трей, single instance;
- микрофон/камера;
- **демонстрация экрана с выбором источника**;
- ПК/мобильная версия и масштаб;
- обход VPN (пароль администратора);
- справка (подробное руководство, один пункт «Система → Справка»);
- диагностика/журнал;
- обновление Chromium (пункт скрыт: QtWebEngine 6.7.2 с кодеками зафиксирован);
- интеграция и portable;
- удаление .app и данных (по выбору).

TCC:

- System Settings → Privacy & Security → Microphone / Camera /
  Screen Recording → Chat Hub;
- после изменения разрешений перезапустить приложение.

## 10. Шаг 6. Документация

Обнови:

- `docs/BUILD_MACOS.md` — если пути/команды изменились;
- `docs/INSTALLER_MACOS.md` — фактическая реализация;
- `PROJECT_STATE.md` — статус macOS-сборки;
- `docs/guides/MACOS.md` — новые особенности.

## 11. Формат отчёта

```
## Результат
- Версия:
- .app:
- DMG:
- Установщик:
- SHA-256:

## Проверено
- [ ] сборка .app
- [ ] DMG
- [ ] TCC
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

- **Gatekeeper** — подпись/notarization или `xattr -dr`.
- **Нет доступа к экрану** — TCC Screen Recording + перезапуск.
- **`chathub.icns` не создаётся** — проверь `sips`/`iconutil`.
- **PyInstaller 5** — нужен 6+; удали `.venv-macos` и повтори.
- **Не arm64** — сборка только на Apple Silicon.

## 13. Критерии готовности

- `.app` и DMG запускаются на чистом Mac.
- TCC-разрешения выдаются и объяснены.
- Установщик работает в обоих режимах.
- Справка открывается в установщике и в приложении.
- Функции соответствуют Linux по `docs/FEATURE_PARITY.md`.
