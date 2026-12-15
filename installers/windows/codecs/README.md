# Кодеки H.264/AAC для Qt WebEngine (Windows)

Официальные колёса `PyQt6-WebEngine` собираются без проприетарных кодеков
(`-DFEATURE_webengine_proprietary_codecs` выключен), поэтому видео MP4
(H.264 + AAC) в них не воспроизводится. В Linux-сборке эта проблема решена
вшитыми библиотеками ffmpeg (`installers/linux/ffmpeg/`).

Для Windows используется патч из сборки Qt 6.7.2 от Fsu0413, собранной с
`-DFEATURE_webengine_proprietary_codecs=ON`:

- Источник:
  `https://build-qt.fsu0413.me/6.7-series/6.7.0-for-windows/`
- Архив:
  `Qt6.7.2-Windows-x86_64-VS2019-16.11.37-20240621.7z`
  (SourceForge: `fsu0413-qtbuilds/Qt6.7/Windows-x86_64/MSVC/`)
- Конфигурация сборки: `Compile/lib/qtCompile/conf.lua`, `conf.q6_7wx6v9`
  (`-DFEATURE_webengine_proprietary_codecs=ON`).

> Архив `qt672-codecs.zip` (88 МБ) не хранится в git. Скачайте его из
> GitHub Releases (ассет `qt672-codecs.zip`) и положите в этот каталог — см.
> [docs/GITHUB_RELEASE.md](../../../docs/GITHUB_RELEASE.md).

## Что в архиве `qt672-codecs.zip`

Файлы кладутся поверх `runtime\Lib\site-packages\PyQt6\Qt6\`:

- `bin/Qt6WebEngineCore.dll`
- `bin/Qt6WebEngineQuick.dll`
- `bin/Qt6WebEngineQuickDelegatesQml.dll`
- `bin/Qt6WebEngineWidgets.dll`
- `bin/QtWebEngineProcess.exe`
- `resources/icudtl.dat`, `resources/qtwebengine_*.pak`,
  `resources/v8_context_snapshot.bin`
- `translations/qtwebengine_locales/*.pak`

Остальные DLL Qt остаются из официальных колёс той же версии 6.7.2.

## Совместимые версии PyQt6

Патч рассчитан строго на:

- `PyQt6==6.7.1`
- `PyQt6-Qt6==6.7.2`
- `PyQt6-WebEngine==6.7.0`
- `PyQt6-WebEngine-Qt6==6.7.2` (тянет `PyQt6-WebEngineSubwheel-Qt6==6.7.2`)

`setup_windows.bat` и `installer_windows.py` ставят именно эти версии и
распаковывают патч после `pip install`.

SHA-256 архива:
`0e10aa4710145a138f2c1dc48baad874843a47a1eb6909519d32f277cc00bd12`

## Лицензирование

Кодеки H.264/AAC являются проприетарными: при распространении сборки
необходимо учитывать лицензионные требования/патентные отчисления. Файлы
взяты из сторонней сборки Qt «как есть» (см. дисклеймер на сайте Fsu0413).
