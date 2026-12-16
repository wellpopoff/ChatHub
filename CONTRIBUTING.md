# Участие в разработке Chat Hub

Спасибо за интерес к проекту! Ниже — минимальные правила, чтобы изменения
было легко проверить и принять.

## Перед началом

- Прочитайте [README.md](README.md) и документацию по своей платформе в
  [docs/](docs/).
- Для крупных изменений сначала создайте issue с описанием задачи и
  предлагаемого подхода.
- Не прикладывайте в issue/PR файлы `UserData`, `cookies`, `chathub.log`,
  архивы диагностики без предварительной очистки от личных данных, токены,
  пароли, сертификаты и ключи.

## Что не коммитить

В репозиторий **не входят** (и исключены в `.gitignore`):

- `dist/`, `build/`, `*.log`, `__pycache__/`, `.venv*/`, `.DS_Store`;
- крупные бинарные ассеты: архивы кодеков
  `installers/macos/codecs/*.tar.xz`, `installers/windows/codecs/*.zip`
  и библиотеки `installers/linux/ffmpeg/*.so*`;
- данные профилей и настроек пользователя.

Готовые сборки и крупные ассеты публикуются в GitHub Releases — см.
[docs/GITHUB_RELEASE.md](docs/GITHUB_RELEASE.md).

## Локальные проверки

Перед PR достаточно быстрых проверок синтаксиса:

```bash
python3 -m py_compile src/app.py src/ui_kde.py src/ui_desktop.py \
    installers/linux/installer_linux.py installers/linux/installer_gui.py \
    installers/windows/installer_windows.py installers/windows/installer_gui.py \
    installers/macos/installer_macos.py installers/macos/installer_gui.py

bash -n installers/macos/build_macos.command \
    installers/macos/setup_macos.sh \
    installers/macos/start_macos.command \
    installers/macos/create_signing_cert.command \
    installers/linux/*.sh
```

Если меняется поведение приложения или установщика:

- соберите и проверьте затронутую платформу по `docs/BUILD_*.md`
  (проверка `--codec-check` должна возвращать `h264_aac: probably`, код 0;
  на Windows — `runtime\python.exe app.py --codec-check`);
- для изменений macOS-сборки проверьте `codesign --verify --deep --strict`;
- опишите ручные проверки в PR (ОС, версия, что именно проверяли).

## Стиль кода и документации

- Сохраняйте структуру и стиль соседнего кода; UI-строки и комментарии — на
  русском языке.
- Не ломайте ветки Windows/macOS/Linux без явной необходимости.
- Пользовательские изменения отражайте в `CHANGELOG.md` и, если нужно, в
  документации `docs/` и встроенных руководствах `docs/guides/`.
- Изменения версии — через `VERSION` и `CHANGELOG.md`.

## Pull Request

1. Сделайте ветку от `main` и небольшой осмысленный коммит (или несколько).
2. Убедитесь, что в `git status` нет случайных артефактов, логов и больших
   файлов; проверьте `git diff --cached --stat`.
3. Опишите суть изменения, влияние на платформы и способ проверки.
4. Для UI-изменений приложите скриншот или короткое описание, если возможно.

## Лицензия

Отправляя вклад, вы соглашаетесь, что он распространяется под лицензией
проекта [MIT](LICENSE). Сторонние компоненты и кодеки сохраняют собственные
лицензии.
