# Кодеки H.264/AAC для Qt WebEngine (macOS)

Официальные колёса `PyQt6-WebEngine` собираются без проприетарных codecs
(`-DFEATURE_webengine_proprietary_codecs` выключен), поэтому видео MP4
(H.264 + AAC) в них не воспроизводится. В Linux-сборке эта проблема решена
вшитыми библиотеками ffmpeg (`installers/linux/ffmpeg/`).

Для macOS используется патч из сборки Qt 6.7.2 macOS Universal от Fsu0413,
собранной с `-DFEATURE_webengine_proprietary_codecs=ON`:

- Источник:
  `https://sourceforge.net/projects/fsu0413-qtbuilds/files/Qt6.7/macOS-Universal/Qt6.7.2-macOS-Universal-AppleClang15.0.0-20240621.tar.xz/download`
- Размер архива: 201 521 460 байт (~192 МБ)
- MD5 исходного архива: `4d6808a59c68c7c6b3b983a9858a4f2a`
- Конфигурация сборки: `q6_7mal` (`Fs-scripts`),
  `-DFEATURE_webengine_proprietary_codecs=ON`.

> Архив `qt672-macos-codecs.tar.xz` (120 МБ) не хранится в git из-за лимита
> GitHub 100 МБ на файл. Скачайте его из GitHub Releases (ассет
> `qt672-macos-codecs.tar.xz`) и положите в этот каталог — см.
> [docs/GITHUB_RELEASE.md](../../../docs/GITHUB_RELEASE.md).

## Что в архиве `qt672-macos-codecs.tar.xz`

Файлы кладутся поверх `PyQt6/Qt6/lib/` в `.venv-macos` до запуска PyInstaller:

- `qt6/lib/QtWebEngineCore.framework`
  (включая `Versions/A/Helpers/QtWebEngineProcess.app`, `Resources`,
  `Headers` и симлинки `Versions/Current`, `Helpers`, `Resources`);
- `qt6/lib/QtWebEngineWidgets.framework`;
- `qt6/lib/QtWebEngineQuick.framework`;
- `qt6/lib/QtWebEngineQuickDelegatesQml.framework`.

Остальные Qt/framework остаются из официальных колёс той же версии 6.7.2.

SHA-256 архива:
`14671a9cc9e8f168f99fd63b2d54d5bc6c9ec28f2c03adca38103df15b7a7882`

## Совместимые версии PyQt6

Патч рассчитан строго на:

- `PyQt6==6.7.1`
- `PyQt6-Qt6==6.7.2`
- `PyQt6-WebEngine==6.7.0`
- `PyQt6-WebEngine-Qt6==6.7.2`

`build_macos.command` фиксирует эти версии, проверяет SHA-256 архива,
заменяет фреймворки в `.venv-macos` и выполняет раннюю проверку
`src/app.py --codec-check`. Без H.264/AAC сборка останавливается.

## Лицензирование

H.264/AAC являются проприетарными кодеками: при распространении сборки
необходимо учитывать лицензионные требования/патентные отчисления
(MPEG LA / Access Advance и др.). Файлы взяты из сторонней сборки Qt
«как есть» (см. дисклеймер на сайте Fsu0413).
