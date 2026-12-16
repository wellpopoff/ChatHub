#!/usr/bin/env python3
"""Собирает офлайн-архив runtime для Windows-установщика Chat Hub.

Внутрь попадает Python 3.12 embeddable, зафиксированные PyQt6/QtWebEngine
6.7.2 и уже применённый патч кодеков H.264/AAC. Готовый runtime.zip
встраивается в установщик и portable ZIP, поэтому на целевом ПК ничего
не скачивается.

Запуск (на сборочной машине, нужен интернет):
    python installers/windows/build_windows_runtime.py \
        --output build/windows-runtime/runtime.zip
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import installer_windows as core  # noqa: E402


def log(message: str) -> None:
    print(message, flush=True)


def _download(url: str, destination: Path) -> None:
    request = urllib.request.Request(url, headers={"User-Agent": core.USER_AGENT})
    destination.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(request, timeout=120) as response, \
            open(destination, "wb") as handle:
        while True:
            chunk = response.read(1024 * 256)
            if not chunk:
                break
            handle.write(chunk)


def _run(command: list[str], timeout: int = 1200) -> None:
    log("RUN: " + " ".join(command))
    result = subprocess.run(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
    )
    if result.stdout:
        tail = result.stdout.strip().splitlines()[-12:]
        for line in tail:
            log("  " + line)
    if result.returncode != 0:
        raise RuntimeError(
            f"Команда завершилась с кодом {result.returncode}: {command[0]}"
        )


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _md5(path: Path) -> str:
    digest = hashlib.md5()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _clean_pycache(root: Path) -> None:
    for path in sorted(root.rglob("__pycache__"), reverse=True):
        if path.is_dir():
            shutil.rmtree(path, ignore_errors=True)
    for path in root.rglob("*.pyc"):
        try:
            path.unlink()
        except OSError:
            pass


def build_runtime_archive(output: Path) -> str:
    output = output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix="chathub-runtime-build-"))
    target = stage
    runtime = target / "runtime"
    try:
        log(f"Python {core.PY_VERSION} embeddable…")
        python_zip = stage / f"python-{core.PY_VERSION}-embed-amd64.zip"
        _download(core.PY_URL, python_zip)
        if _md5(python_zip) != core.PY_MD5 or _sha256(python_zip) != core.PY_SHA256:
            raise RuntimeError("Контрольная сумма Python не совпала.")
        log("Контрольные суммы Python совпадают.")
        runtime.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(python_zip) as archive:
            archive.extractall(runtime)

        pth = runtime / f"python{core.PY_TAG}._pth"
        if not pth.exists():
            raise RuntimeError(f"Не найден {pth.name}.")
        lines = pth.read_text(encoding="utf-8", errors="replace").splitlines()
        lines = [
            re.sub(r"^#\s*import site\s*$", "import site", line)
            for line in lines
        ]
        if "import site" not in lines:
            lines.append("import site")
        pth.write_text("\n".join(lines) + "\n", encoding="ascii")

        get_pip = stage / "get-pip.py"
        _download(core.GET_PIP_URL, get_pip)
        python = runtime / "python.exe"
        _run([str(python), str(get_pip)], timeout=300)
        log("Установка PyQt6/QtWebEngine (фиксированные версии)…")
        _run(
            [str(python), "-m", "pip", "install", *core.PYQT_PIP_PACKAGES,
             "--disable-pip-version-check"],
            timeout=1200,
        )

        if not core.runtime_ready(target):
            raise RuntimeError("PyQt6 установлен, но не импортируется.")
        core.apply_codec_patch(target, log)
        if not core.runtime_ready(target) or not core.codec_patch_applied(target):
            raise RuntimeError("После патча кодеки/импорт не подтверждены.")
        if not (runtime / "pythonw.exe").exists():
            raise RuntimeError("runtime\\pythonw.exe не создан.")

        _clean_pycache(runtime)
        # Удаляем пользовательские следы pip (кэш/временные файлы).
        for cache_dir in (runtime / "pip-cache", runtime / "Cache"):
            if cache_dir.is_dir():
                shutil.rmtree(cache_dir, ignore_errors=True)

        temp_output = output.with_name(output.name + ".tmp")
        if temp_output.exists():
            temp_output.unlink()
        log("Упаковка runtime.zip…")
        count = 0
        with zipfile.ZipFile(
            temp_output, "w", zipfile.ZIP_DEFLATED, compresslevel=6
        ) as zf:
            for path in sorted(runtime.rglob("*")):
                if path.is_file():
                    arcname = path.relative_to(runtime).as_posix()
                    zf.write(path, arcname)
                    count += 1
        os.replace(temp_output, output)
        digest = _sha256(output)
        output.with_name(output.name + ".sha256").write_text(
            f"{digest}  {output.name}\n", encoding="ascii"
        )
        size_mb = output.stat().st_size / (1024 * 1024)
        log(f"Готово: {output} ({size_mb:.1f} МБ, файлов: {count})")
        log(f"SHA-256: {digest}")
        return digest
    finally:
        shutil.rmtree(stage, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        default="build/windows-runtime/runtime.zip",
        help="путь к итоговому runtime.zip",
    )
    args = parser.parse_args(argv)
    started = time.time()
    try:
        build_runtime_archive(Path(args.output))
    except Exception as exc:  # noqa: BLE001
        log(f"ОШИБКА: {exc}")
        return 1
    log(f"Время сборки: {time.time() - started:.1f} с")
    return 0


if __name__ == "__main__":
    sys.exit(main())
