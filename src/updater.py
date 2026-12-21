"""Проверка и загрузка обновлений Chat Hub из GitHub Releases.

Модуль не зависит от Qt: его можно тестировать отдельно и использовать из
app.py, установщиков и CLI.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import tempfile
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_REPO = "wellpopoff/ChatHub"
REQUEST_TIMEOUT = 20


def api_base() -> str:
    return os.environ.get("CHATHUB_GITHUB_API", "https://api.github.com").rstrip("/")

ASSET_NAMES = {
    "linux": "chathub-{version}-linux-installer.run",
    "windows": "chathub-{version}-windows-installer.exe",
    "macos": "chathub-{version}-macos-arm64.dmg",
}


class UpdateError(RuntimeError):
    """Ошибка проверки или загрузки обновления."""


class UpdateCancelled(UpdateError):
    """Загрузка отменена пользователем."""


@dataclass
class UpdateInfo:
    version: str
    tag: str
    notes: str
    published: str
    asset_name: str
    asset_url: str
    size: int
    sha256: str
    html_url: str = ""
    prerelease: bool = False
    release: dict = field(default_factory=dict)


def platform_key() -> str:
    if sys_platform().startswith("linux"):
        return "linux"
    if sys_platform() == "win32":
        return "windows"
    if sys_platform() == "darwin":
        return "macos"
    return sys_platform()


def sys_platform() -> str:
    # Отдельная функция, чтобы тесты могли подменять платформу.
    import sys
    return sys.platform


def read_version(app_dir) -> str:
    base = Path(app_dir)
    candidates = [
        base / "VERSION",
        base.parent / "VERSION",  # запуск из исходников: src/ -> корень проекта
        base.parent / "Resources" / "VERSION",  # macOS .app: Contents/MacOS -> Contents/Resources
        base / "Resources" / "VERSION",
        base / "Contents" / "Resources" / "VERSION",
        base.parent / "Frameworks" / "VERSION",
        base / "Frameworks" / "VERSION",
    ]
    for candidate in candidates:
        try:
            value = candidate.read_text(encoding="utf-8").strip()
        except OSError:
            continue
        if value:
            return value
    return "unknown"


def parse_version(value: str) -> tuple[int, ...]:
    match = re.match(r"v?(\d+(?:\.\d+)*)", str(value or "").strip())
    if not match:
        return ()
    try:
        return tuple(int(part) for part in match.group(1).split("."))
    except ValueError:
        return ()


def is_newer(candidate: str, current: str) -> bool:
    new = parse_version(candidate)
    old = parse_version(current)
    if not new:
        return False
    # Дополняем нулями, чтобы 1.3 == 1.3.0.
    length = max(len(new), len(old))
    new += (0,) * (length - len(new))
    old += (0,) * (length - len(old))
    return new > old


def _headers() -> dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": f"ChatHub-Updater/{read_local_version()}",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    token = os.environ.get("CHATHUB_GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def read_local_version() -> str:
    # В установленной копии VERSION лежит рядом с updater.py, в исходниках —
    # на уровень выше (src/updater.py -> VERSION в корне проекта).
    here = Path(__file__).resolve().parent
    for candidate in (here / "VERSION", here.parent / "VERSION"):
        try:
            return candidate.read_text(encoding="utf-8").strip()
        except OSError:
            continue
    return "unknown"


def _repo_slug(repo: str | None) -> str:
    repo = (repo or os.environ.get("CHATHUB_GITHUB_REPO") or DEFAULT_REPO).strip()
    if not repo or "/" not in repo:
        raise UpdateError("Не указан репозиторий GitHub (owner/repo).")
    return repo


def _fetch_github_json(url: str, repo: str, timeout: float):
    request = urllib.request.Request(url, headers=_headers())
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise UpdateError(
                f"Репозиторий {repo} не найден или в нём ещё нет релизов. "
                "Проверьте owner/repo и опубликуйте релиз."
            ) from exc
        if exc.code == 403:
            raise UpdateError(
                "GitHub API временно ограничил запросы. Повторите позже."
            ) from exc
        raise UpdateError(f"GitHub API вернул ошибку {exc.code}.") from exc
    except urllib.error.URLError as exc:
        raise UpdateError(f"Нет соединения с GitHub: {exc.reason}") from exc
    except Exception as exc:  # noqa: BLE001
        raise UpdateError(f"Не удалось проверить обновления: {exc}") from exc


def fetch_latest_release(repo: str | None = None, timeout: float = REQUEST_TIMEOUT) -> dict:
    repo = _repo_slug(repo)
    url = f"{api_base()}/repos/{repo}/releases/latest"
    payload = _fetch_github_json(url, repo, timeout)
    if not isinstance(payload, dict):
        raise UpdateError("Некорректный ответ GitHub API.")
    if payload.get("draft") or payload.get("prerelease"):
        raise UpdateError("Последний релиз не является стабильным.")
    return payload


def fetch_releases(
    repo: str | None = None,
    timeout: float = REQUEST_TIMEOUT,
    per_page: int = 30,
) -> list[dict]:
    """Список релизов от новых к старым (для поиска сборки под платформу)."""
    repo = _repo_slug(repo)
    url = f"{api_base()}/repos/{repo}/releases?per_page={max(1, int(per_page))}"
    payload = _fetch_github_json(url, repo, timeout)
    if not isinstance(payload, list):
        raise UpdateError("Некорректный ответ GitHub API.")
    return [item for item in payload if isinstance(item, dict)]


def _normalize_version(tag: str) -> str:
    value = str(tag or "").strip()
    if value.lower().startswith("v"):
        value = value[1:]
    return value


def select_asset(release: dict, platform_name: str | None = None) -> dict | None:
    platform_name = platform_name or platform_key()
    assets = release.get("assets") or []
    version = _normalize_version(release.get("tag_name", ""))

    if platform_name == "linux":
        preferred = ASSET_NAMES["linux"].format(version=version)
        patterns = [preferred, "chathub-*-linux-installer.run"]
    elif platform_name == "windows":
        preferred = ASSET_NAMES["windows"].format(version=version)
        # Fallback: старые релизы с ChatHubSetup.exe и любые версии с
        # chathub-<версия>-windows-installer.exe.
        patterns = [preferred, "ChatHubSetup.exe",
                    "chathub-*-windows-installer.exe"]
    elif platform_name == "macos":
        preferred = ASSET_NAMES["macos"].format(version=version)
        # Новая версионированная схема имён + fallback на старые релизы
        # (ChatHub-macOS-arm64.dmg) и архивные имена.
        patterns = [
            preferred,
            "chathub-*-macos-arm64.dmg",
            "chathub-*-macos*.dmg",
            "ChatHub-macOS-arm64.dmg",
            "ChatHub-*.dmg",
        ]
    else:
        patterns = []

    for pattern in patterns:
        if "*" in pattern:
            regex = re.compile(
                "^" + re.escape(pattern).replace(r"\*", ".*") + "$",
                re.IGNORECASE,
            )
        else:
            regex = None
        for asset in assets:
            name = str(asset.get("name") or "")
            if regex and regex.match(name):
                return asset
            if regex is None and name.lower() == pattern.lower():
                return asset
    return None


def _parse_sha256_text(text: str) -> str:
    match = re.search(r"\b([0-9a-fA-F]{64})\b", text or "")
    return match.group(1).lower() if match else ""


def resolve_sha256(release: dict, asset: dict, timeout: float = REQUEST_TIMEOUT) -> str:
    digest = str(asset.get("digest") or "").strip()
    if digest.lower().startswith("sha256:"):
        value = digest.split(":", 1)[1].strip().lower()
        if re.fullmatch(r"[0-9a-f]{64}", value):
            return value

    # Ищем отдельный asset с контрольной суммой.
    sha_asset = None
    for item in release.get("assets") or []:
        if item.get("name") == f"{asset.get('name')}.sha256":
            sha_asset = item
            break
    if sha_asset is None:
        for item in release.get("assets") or []:
            if str(item.get("name") or "").endswith(".sha256"):
                sha_asset = item
                break
    if sha_asset is None:
        return ""
    url = sha_asset.get("browser_download_url")
    if not url:
        return ""
    try:
        request = urllib.request.Request(url, headers=_headers())
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return _parse_sha256_text(response.read().decode("utf-8", "replace"))
    except Exception:  # noqa: BLE001
        return ""


def _build_update_info(
    release: dict,
    asset: dict,
    timeout: float,
) -> UpdateInfo:
    version = _normalize_version(release.get("tag_name", ""))
    url = asset.get("browser_download_url") or asset.get("url") or ""
    if not url:
        raise UpdateError("У файла обновления нет ссылки для скачивания.")
    sha = resolve_sha256(release, asset, timeout)
    if not sha:
        raise UpdateError(
            "Не удалось получить SHA-256 файла обновления. "
            "Установка остановлена."
        )
    return UpdateInfo(
        version=version,
        tag=str(release.get("tag_name") or version),
        notes=str(release.get("body") or "").strip(),
        published=str(release.get("published_at") or ""),
        asset_name=str(asset.get("name") or ""),
        asset_url=url,
        size=int(asset.get("size") or 0),
        sha256=sha,
        html_url=str(release.get("html_url") or ""),
        prerelease=bool(release.get("prerelease")),
        release=release,
    )


def check_for_update(
    app_dir,
    repo: str | None = None,
    timeout: float = REQUEST_TIMEOUT,
    platform_name: str | None = None,
) -> UpdateInfo | None:
    """Возвращает информацию об обновлении или None, если версия актуальна.

    Если в самом свежем релизе нет сборки для текущей ОС (например, релиз
    вышел только для Linux/macOS), ищем ближайший более новый релиз, в
    котором есть подходящий файл. Если такого нет — обновлений для этой ОС
    нет, ошибку не показываем.
    """
    current = read_version(app_dir)
    platform = platform_name or platform_key()
    release = fetch_latest_release(repo, timeout)
    latest = _normalize_version(release.get("tag_name", ""))
    if not is_newer(latest, current):
        return None
    asset = select_asset(release, platform)
    if asset is not None:
        return _build_update_info(release, asset, timeout)

    candidates = []
    for candidate in fetch_releases(repo, timeout):
        if candidate.get("draft") or candidate.get("prerelease"):
            continue
        version = _normalize_version(candidate.get("tag_name", ""))
        if not is_newer(version, current):
            continue
        candidate_asset = select_asset(candidate, platform)
        if candidate_asset is None:
            continue
        candidates.append((parse_version(version), candidate, candidate_asset))
    if not candidates:
        return None
    candidates.sort(key=lambda item: item[0], reverse=True)
    _parsed, chosen_release, chosen_asset = candidates[0]
    return _build_update_info(chosen_release, chosen_asset, timeout)


def download_asset(
    info: UpdateInfo,
    dest_dir,
    progress=None,
    cancel_event=None,
    timeout: float = REQUEST_TIMEOUT,
) -> Path:
    """Скачивает asset, проверяет размер и SHA-256. Возвращает путь к файлу."""
    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    filename = os.path.basename(info.asset_name or "chathub-update.bin")
    final_path = dest_dir / filename
    temp_path = dest_dir / (filename + ".part")

    request = urllib.request.Request(info.asset_url, headers=_headers())
    digest = hashlib.sha256()
    downloaded = 0
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            total = int(response.headers.get("Content-Length") or info.size or 0)
            with open(temp_path, "wb") as handle:
                while True:
                    if cancel_event is not None and cancel_event.is_set():
                        raise UpdateCancelled("Загрузка обновления отменена.")
                    chunk = response.read(64 * 1024)
                    if not chunk:
                        break
                    handle.write(chunk)
                    digest.update(chunk)
                    downloaded += len(chunk)
                    if progress:
                        progress(downloaded, total)
    except UpdateCancelled:
        try:
            temp_path.unlink()
        except OSError:
            pass
        raise
    except urllib.error.HTTPError as exc:
        try:
            temp_path.unlink()
        except OSError:
            pass
        raise UpdateError(f"Не удалось скачать обновление: HTTP {exc.code}.") from exc
    except urllib.error.URLError as exc:
        try:
            temp_path.unlink()
        except OSError:
            pass
        raise UpdateError(f"Нет соединения при загрузке: {exc.reason}") from exc
    except Exception as exc:  # noqa: BLE001
        try:
            temp_path.unlink()
        except OSError:
            pass
        raise UpdateError(f"Ошибка загрузки обновления: {exc}") from exc

    if info.size and downloaded != info.size:
        try:
            temp_path.unlink()
        except OSError:
            pass
        raise UpdateError(
            f"Размер файла не совпал: получено {downloaded}, ожидалось {info.size}."
        )
    actual = digest.hexdigest()
    if actual.lower() != info.sha256.lower():
        try:
            temp_path.unlink()
        except OSError:
            pass
        raise UpdateError(
            "SHA-256 скачанного файла не совпал с релизом. Установка отменена."
        )
    os.replace(temp_path, final_path)
    return final_path


def make_temp_dir() -> Path:
    return Path(tempfile.mkdtemp(prefix="chathub-update-"))


def cleanup_temp_dir(path) -> None:
    try:
        shutil.rmtree(path, ignore_errors=True)
    except OSError:
        pass


if __name__ == "__main__":
    # Простой CLI для проверки: python updater.py --check
    import argparse
    import sys

    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--app-dir", default=str(Path(__file__).resolve().parent))
    parser.add_argument("--repo", default=None)
    args = parser.parse_args()
    if not args.check:
        parser.print_help()
        sys.exit(0)
    try:
        info = check_for_update(args.app_dir, args.repo)
    except UpdateError as exc:
        print(f"ОШИБКА: {exc}")
        sys.exit(1)
    if info is None:
        print(f"Актуальная версия: {read_version(args.app_dir)}")
        sys.exit(0)
    print(
        json.dumps(
            {
                "version": info.version,
                "asset": info.asset_name,
                "size": info.size,
                "sha256": info.sha256,
                "url": info.asset_url,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
