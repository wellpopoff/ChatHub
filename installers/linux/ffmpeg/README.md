# Вшитые кодеки ffmpeg

> Бинарные файлы `*.so*` не хранятся в git. Для сборки из чистого клона
> скачайте архив `chathub-1.3.1-linux-ffmpeg.tar.gz` из GitHub Releases и
> распакуйте его в `installers/linux` (появится каталог `ffmpeg/`); см.
> [docs/GITHUB_RELEASE.md](../../../docs/GITHUB_RELEASE.md).

Эти библиотеки поставляются вместе с Chat Hub, чтобы воспроизведение
видео (H.264/HEVC/AAC/VP9/AV1 и др.) не зависело от урезанных системных
кодеков Fedora/Ubuntu.

Источник: RPM Fusion / Fedora ffmpeg 9.0.3:

- `libavcodec-freeworld` (полные декодеры/кодеры, включая H.264/HEVC);
- `libavutil-free`, `libswresample-free`;
- кодеки и зависимости: `libx264`, `libx265`, `libvvenc`, `libaom`,
  `libdav1d`, `libSvtAv1Enc`, `librav1e`, `libvpx`, `libopus`, `libvorbis`,
  `libfdk-aac`, `libmp3lame`, `libopenh264`, `libjxl`, `libwebp`,
  `libtheora`, `libxvidcore`, `libzvbi`, `libcodec2`, `libsrt`, `librist`,
  `libsoxr`, `libvmaf` и др.

Запуск приложения (`run_linux.sh` / `start_linux.sh`) добавляет этот
каталог в `LD_LIBRARY_PATH`, поэтому QtWebEngine использует именно эти
библиотеки. Каталог копируется установщиком в `<папка>/ffmpeg/`.

Проверка на чистой системе: `ldd` не должен показывать `not found`,
MP4/H.264 воспроизводится без системных пакетов кодеков.

Лицензии: GPL/LGPL и соответствующие лицензии компонентов. Распространение
патентованных кодеков может регулироваться локальным законодательством.
