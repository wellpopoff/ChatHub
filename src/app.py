import sys
import os
import shutil
import re
import time
import ctypes
import json
import socket
import tempfile
import subprocess
import ipaddress
import importlib
import platform
import threading
import traceback
import urllib.request
import zipfile
import queue
import shlex
from pathlib import Path

# Встраиваемый Python для Windows (python312._pth) работает в изолированном
# режиме: каталог скрипта не попадает в sys.path. Добавляем его вручную,
# иначе не импортируются ui_kde.py и ui_desktop.py.
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

import updater
import autostart

# КРИТИЧЕСКИ ВАЖНО ДЛЯ ИЗОЛЯЦИИ ПК, KUBUNTU/WINDOWS И ОБХОДА VPN/ПРОКСИ:
# 1. Отключаем аппаратное ускорение WebEngine только на Linux; на Windows и macOS
#    оставляем GPU (иначе видео H.264/AAC в чатах декодируется программно и тормозит)
# 2. Блокируем WebGL, 3D API и системные шрифты, но НЕ чтение canvas:
#    MAX использует canvas.toDataURL()/captureStream() в звонках, и флаг
#    --disable-reading-from-canvas обрывал звонок с ошибкой SecurityError.
# 3. --proxy-server="direct://" принудительно игнорирует системные прокси от VPN на Windows и Linux
# 4. --force-webrtc-ip-handling-policy скрывает локальные IP виртуальных сетевых карт VPN (tun0/wg0/TAP-Windows)
# 5. JS-щит network_fingerprint_shield дополнительно вычищает локальные IP из WebRTC/SDP/getStats
#    и нормализует Network Information API, чтобы вкладки не видели состояние VPN
os.environ["QTWEBENGINE_DISABLE_SANDBOX"] = "1"
os.environ["QT_WAYLAND_DISABLE_WINDOWDECORATION"] = "1"
os.environ["TZ"] = "Europe/Moscow"
# На Linux TZ применяется к процессу только после tzset(); на Windows функции нет.
if hasattr(time, "tzset"):
    time.tzset()

# Сбрасываем переменные прокси на уровне окружения процесса (актуально для Windows и Linux)
for proxy_var in ["http_proxy", "https_proxy", "all_proxy", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"]:
    os.environ.pop(proxy_var, None)

# ВАЖНО ДЛЯ МИКРОФОНА И СПИСКА УСТРОЙСТВ:
# 1. НЕ используем WebRTCPipeWireCapturer (он относится только к захвату экрана на Wayland и ломает аудио-перечисление в некоторых сборках QtWebEngine)
# 2. Включаем AudioServiceOutOfProcess и убираем блокировки медиа-сессий, чтобы Chromium видел все микрофоны из PulseAudio / PipeWire / Windows WASAPI
_chromium_flags = []
if sys.platform.startswith("linux"):
    # Только Linux: на KDE/Wayland программный рендеринг стабильнее.
    # На Windows и macOS GPU-ускорение нужно для плавного видео.
    _chromium_flags.extend([
        "--disable-gpu",
        "--disable-software-rasterizer",
        "--disable-gpu-compositing",
    ])
if sys.platform == "win32":
    _chromium_flags.append("--enable-accelerated-video-decode")
_chromium_flags.extend([
    "--disable-seccomp-sandbox",
    "--disable-webgl",
    "--disable-3d-apis",
    "--disable-remote-fonts",
    "--disable-bluetooth",
    "--disable-usb-keyboard-detect",
    "--disable-background-networking",
    "--disable-sync",
    "--disable-translate",
    "--enable-usermedia-screen-capturing",
    "--allow-http-screen-capture",
    "--autoplay-policy=no-user-gesture-required",
    "--disable-features=IsolateOrigins,site-per-process,HardwareMediaKeyHandling,AudioServiceSandbox",
    "--proxy-server=direct://",
    "--force-webrtc-ip-handling-policy=default_public_interface_only",
])
os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = " ".join(_chromium_flags)

# Устанавливаем уникальный AppUserModelID для Windows ДО создания QApplication,
# чтобы панель задач Windows объединяла окно с лаунчером ChatHub.exe и позволяла закреплять программу
APP_ID = "ChatHub.Unified.Desktop.1.0"
if sys.platform == "win32":
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    except Exception:
        pass

# Linux использует системный PySide6: только он умеет загружать нативный
# стиль Breeze и тему Plasma 6. Windows и macOS остаются на PyQt6 и получают
# нативный интерфейс Windows 11 / macOS из ui_desktop.py.
# PySide6 импортируется динамически и подменяет PyQt6 в sys.modules, поэтому
# статический анализ PyInstaller на macOS не тянет PySide6 в бандл.
IS_LINUX = sys.platform.startswith("linux")

if IS_LINUX:
    _pyside = importlib.import_module("PySide6")
    for _qt_module in ("QtCore", "QtGui", "QtWidgets", "QtNetwork",
                       "QtWebEngineWidgets", "QtWebEngineCore"):
        sys.modules["PyQt6." + _qt_module] = importlib.import_module(
            "PySide6." + _qt_module
        )
    sys.modules["PyQt6"] = _pyside

    ui_kde = importlib.import_module("ui_kde")
    native_ui = ui_kde
else:
    try:
        ui_desktop = importlib.import_module("ui_desktop")
    except ModuleNotFoundError as exc:
        print(f"Не найден модуль интерфейса: {exc.name}")
        print(f"Каталог приложения: {_SCRIPT_DIR}")
        print("Файлы в каталоге:", ", ".join(sorted(os.listdir(_SCRIPT_DIR))))
        print("sys.path:", sys.path)
        raise
    native_ui = ui_desktop

from PyQt6.QtCore import (QUrl, Qt, QEvent, QTimer, QSettings,
                          QEventLoop, qInstallMessageHandler, qVersion)
from PyQt6.QtWidgets import (QApplication, QMainWindow,
                             QInputDialog, QMessageBox,
                             QSystemTrayIcon, QMenu, QFileDialog,
                             QProgressDialog)
from PyQt6.QtGui import (QAction, QIcon, QDesktopServices, QPalette)
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWebEngineCore import (QWebEngineProfile, QWebEnginePage, 
                                    QWebEngineScript, QWebEngineDownloadRequest,
                                    QWebEngineSettings)
from PyQt6.QtNetwork import QNetworkProxy, QLocalServer, QLocalSocket

# Принудительно отключаем любые системные прокси на уровне всего Qt-приложения
QNetworkProxy.setApplicationProxy(QNetworkProxy(QNetworkProxy.ProxyType.NoProxy))

# --- Журнал приложения и диагностика --------------------------------------
# Журнал нужен, чтобы разбирать проблемы со звонками MAX и демонстрацией
# экрана: в него попадают сообщения JS-щита (ChatHub ...), ошибки страниц,
# предупреждения Qt и необработанные исключения Python.

LOG_PATH = None
_SETTINGS_PATH = None
_LOG_LOCK = threading.Lock()
_LOG_FILE = None
_LOG_MAX_BYTES = 4 * 1024 * 1024
# Последнее сообщение JS: Qt дублирует console.warn/error как qWarning/qCritical.
_LAST_JS_MESSAGE = (None, 0.0)


def _remember_js_message(message):
    global _LAST_JS_MESSAGE
    _LAST_JS_MESSAGE = (message, time.monotonic())


def _is_recent_js_message(message):
    text, stamp = _LAST_JS_MESSAGE
    return (text is not None and text == message
            and time.monotonic() - stamp < 1.0)


def read_app_version(app_dir):
    """Возвращает версию из VERSION рядом с приложением или в бандле."""
    candidates = [os.path.join(app_dir, "VERSION")]
    bundle_dir = getattr(sys, "_MEIPASS", None)
    if bundle_dir:
        candidates.append(os.path.join(bundle_dir, "VERSION"))
    candidates.append(
        os.path.join(os.path.dirname(app_dir), "Resources", "VERSION")
    )
    for path in candidates:
        try:
            with open(path, "r", encoding="utf-8") as version_file:
                return version_file.read().strip() or "unknown"
        except OSError:
            continue
    return "unknown"


def portable_data_root(app_dir):
    """Каталог данных для портативного режима."""
    override = os.environ.get("CHATHUB_DATA_DIR")
    if override:
        return os.path.abspath(os.path.expanduser(override))
    return app_dir


def is_portable_install(app_dir):
    """Портативный режим: маркер .portable, переменная или внешний data-dir."""
    if os.environ.get("CHATHUB_PORTABLE") == "1":
        return True
    if os.environ.get("CHATHUB_DATA_DIR"):
        return True
    return os.path.exists(os.path.join(app_dir, ".portable"))


def app_settings():
    """QSettings с путём внутрь папки в портативном режиме."""
    if _SETTINGS_PATH:
        return QSettings(_SETTINGS_PATH, QSettings.Format.IniFormat)
    return QSettings("ChatHub", "ChatHub")


def _candidate_log_dirs(app_dir):
    """Каталоги, куда приложение может писать chathub.log (по приоритету)."""
    if os.environ.get("CHATHUB_DATA_DIR"):
        return [portable_data_root(app_dir)]
    if sys.platform == "darwin":
        return [
            os.path.expanduser("~/Library/Logs/ChatHub"),
            os.path.expanduser("~/Library/Application Support/ChatHub"),
        ]
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser(
            "~/AppData/Local"
        )
        # Portable-версия хранит журнал в своей папке; если она недоступна
        # для записи (например, Program Files), уходим в LOCALAPPDATA.
        return [app_dir, os.path.join(base, "ChatHub")]
    return [app_dir, os.path.expanduser("~/.local/share/ChatHub")]


def _stderr_points_to(path):
    """True, если stderr уже перенаправлен в этот же файл (run_linux.sh)."""
    try:
        file_stat = os.stat(path)
        stderr_stat = os.fstat(2)
        return (file_stat.st_dev == stderr_stat.st_dev
                and file_stat.st_ino == stderr_stat.st_ino)
    except OSError:
        return False


def log_line(message):
    """Пишет строку в журнал и дублирует её в терминал, если он есть."""
    global _LOG_FILE
    text = str(message)
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {text}\n"
    try:
        if sys.stderr.isatty():
            sys.stderr.write(line)
            sys.stderr.flush()
    except Exception:
        pass
    path = LOG_PATH
    if not path:
        return
    try:
        with _LOG_LOCK:
            if _LOG_FILE is None:
                _LOG_FILE = open(path, "a", encoding="utf-8", buffering=1)
            _LOG_FILE.write(line)
    except OSError:
        pass


def _install_exception_hook():
    """Сохраняет traceback необработанных ошибок Python в журнал."""
    previous_hook = sys.excepthook

    def hook(exc_type, exc_value, exc_tb):
        try:
            log_line("Необработанная ошибка:\n" + "".join(
                traceback.format_exception(exc_type, exc_value, exc_tb)
            ).rstrip())
        except Exception:
            pass
        stderr = None
        try:
            stderr = sys.stderr
            interactive = stderr is not None and stderr.isatty()
        except Exception:
            interactive = False
        if interactive or (stderr is not None and not LOG_PATH):
            previous_hook(exc_type, exc_value, exc_tb)

    sys.excepthook = hook


# Шумные предупреждения QtWebEngine, которые забивают журнал и не несут
# пользы при диагностике (Chromium повторяет их при каждой загрузке ресурсов).
_QT_NOISE_MARKERS = (
    "was preloaded using link preload but not used within a few seconds",
)


def _install_qt_message_handler():
    """Сохраняет предупреждения Qt/WebEngine в журнал."""
    def handler(mode, context, message):
        try:
            if _is_recent_js_message(message):
                return
            if any(marker in message for marker in _QT_NOISE_MARKERS):
                return
            mode_text = str(getattr(mode, "name", mode)).lower()
            if ("warning" in mode_text or "critical" in mode_text
                    or "fatal" in mode_text):
                log_line(f"Qt {mode_text}: {message}")
        except Exception:
            pass

    try:
        qInstallMessageHandler(handler)
    except Exception:
        pass


def configure_logging(app_dir):
    """Включает журнал в chathub.log и перехват ошибок. Вызывается один раз."""
    global LOG_PATH
    if LOG_PATH:
        return LOG_PATH

    for directory in _candidate_log_dirs(app_dir):
        try:
            os.makedirs(directory, exist_ok=True)
            path = os.path.join(directory, "chathub.log")
            with open(path, "a", encoding="utf-8"):
                pass
            if os.access(path, os.W_OK):
                LOG_PATH = path
                break
        except OSError:
            continue

    if not LOG_PATH:
        return None

    try:
        if os.path.getsize(LOG_PATH) > _LOG_MAX_BYTES:
            if _stderr_points_to(LOG_PATH):
                # run_linux.sh держит файл открытым в режиме append:
                # очищаем его, не подменяя inode.
                with open(LOG_PATH, "w", encoding="utf-8"):
                    pass
            else:
                os.replace(LOG_PATH, LOG_PATH + ".1")
    except OSError:
        pass

    log_line("=" * 60)
    log_line(f"ChatHub {read_app_version(app_dir)} запущен")
    log_line(f"Python {platform.python_version()}, {platform.platform()}")
    _install_exception_hook()
    _install_qt_message_handler()
    return LOG_PATH


def _run_diag_command(args, timeout=8):
    """Выполняет команду для диагностики и возвращает её вывод."""
    try:
        result = subprocess.run(
            args, capture_output=True, text=True, timeout=timeout,
            errors="replace",
        )
    except FileNotFoundError:
        return f"$ {' '.join(args)}\n(команда не найдена)\n"
    except subprocess.TimeoutExpired:
        return f"$ {' '.join(args)}\n(превышено время ожидания)\n"
    except Exception as exc:
        return f"$ {' '.join(args)}\n(ошибка: {exc})\n"
    output = ((result.stdout or "") + (result.stderr or "")).strip()
    return f"$ {' '.join(args)}\n{output or '(пусто)'}\n"


def _log_tail(path, max_lines=8000):
    """Возвращает последние строки журнала для архива диагностики."""
    if not path or not os.path.exists(path):
        return "(журнал ещё не создан)\n"
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as log_file:
            lines = log_file.readlines()
    except OSError as exc:
        return f"Не удалось прочитать журнал: {exc}\n"
    return "".join(lines[-max_lines:])


def get_webengine_chromium_version():
    """Версия Chromium из User-Agent QtWebEngine."""
    if QApplication.instance() is None:
        return "unknown"
    try:
        user_agent = QWebEngineProfile.defaultProfile().httpUserAgent()
    except Exception:
        user_agent = ""
    match = re.search(r"Chrome/([\d.]+)", user_agent or "")
    return match.group(1) if match else "unknown"


def get_installed_webengine_version():
    """Версия установленного пакета PyQt6-WebEngine."""
    try:
        from importlib import metadata
        return metadata.version("PyQt6-WebEngine")
    except Exception:
        return "unknown"


def _version_tuple(value):
    """Превращает версию вида 6.9.0 в кортеж чисел для сравнения."""
    parts = []
    for chunk in str(value).replace("-", ".").split("."):
        match = re.match(r"(\d+)", chunk)
        if not match:
            break
        parts.append(int(match.group(1)))
    return tuple(parts)


def fetch_latest_webengine_version(timeout=10):
    """Последняя версия PyQt6-WebEngine на PyPI."""
    url = "https://pypi.org/pypi/PyQt6-WebEngine/json"
    with urllib.request.urlopen(url, timeout=timeout) as response:
        payload = json.loads(response.read().decode("utf-8"))
    return str(payload.get("info", {}).get("version") or "")


def bundled_python_executable():
    """Возвращает python.exe вместо pythonw.exe (для pip на Windows)."""
    executable = sys.executable
    if os.path.basename(executable).lower() == "pythonw.exe":
        candidate = os.path.join(os.path.dirname(executable), "python.exe")
        if os.path.exists(candidate):
            return candidate
    return executable


def _run_page_diagnostics(page, timeout_ms=3000):
    """Спрашивает у активной страницы состояние медиаустройств и прав.

    QtWebEngine не дожидается Promise в runJavaScript, поэтому результат
    складывается в window.__CHATHUB_DIAG_RESULT и опрашивается из Python.
    """
    if page is None:
        return "Активная вкладка не найдена.\n"

    script = r"""
(function () {
  window.__CHATHUB_DIAG_RESULT = '';
  var info = {
    origin: location.origin,
    href: location.href,
    secureContext: window.isSecureContext,
    mediaAllowedFlag: window.__CHATHUB_MEDIA_ALLOWED,
    audioUnlocked: window.__CHATHUB_AUDIO_UNLOCKED,
    hasMediaDevices: !!navigator.mediaDevices,
    hasGetUserMedia: !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia),
    hasRTCPeerConnection: typeof window.RTCPeerConnection !== 'undefined'
  };
  try {
    var probe = document.createElement('video');
    info.codecs = {
      h264_aac: probe.canPlayType('video/mp4; codecs="avc1.42E01E, mp4a.40.2"'),
      hevc: probe.canPlayType('video/mp4; codecs="hvc1.1.6.L93.B0"'),
      vp9_opus: probe.canPlayType('video/webm; codecs="vp9, opus"'),
      av1: probe.canPlayType('video/mp4; codecs="av01.0.05M.08"')
    };
  } catch (e) { info.codecsError = String(e); }
  var tasks = [];
  if (navigator.mediaDevices && navigator.mediaDevices.enumerateDevices) {
    tasks.push(navigator.mediaDevices.enumerateDevices().then(function (devices) {
      info.devices = devices.map(function (d) {
        return {
          kind: d.kind,
          label: d.label,
          deviceId: d.deviceId ? d.deviceId.slice(0, 12) + '…' : ''
        };
      });
    }).catch(function (e) { info.devicesError = String(e); }));
  }
  if (navigator.permissions && navigator.permissions.query) {
    ['microphone', 'camera'].forEach(function (name) {
      tasks.push(navigator.permissions.query({name: name}).then(function (p) {
        info[name + 'Permission'] = p.state;
      }).catch(function (e) {
        info[name + 'Permission'] = 'query failed: ' + (e && e.name ? e.name : e);
      }));
    });
  }
  Promise.all(tasks).then(function () {
    window.__CHATHUB_DIAG_RESULT = JSON.stringify(info, null, 2);
  }, function (e) {
    window.__CHATHUB_DIAG_RESULT = JSON.stringify({error: String(e)}, null, 2);
  });
  return 'started';
})()
"""

    try:
        page.runJavaScript(script, lambda _value: None)
    except Exception as exc:
        return f"Не удалось выполнить JavaScript: {exc}\n"

    deadline = time.monotonic() + max(0.5, timeout_ms / 1000.0)
    result = ""
    while time.monotonic() < deadline and not result:
        loop = QEventLoop()
        holder = {}

        def on_value(value, holder=holder, loop=loop):
            holder["value"] = value
            loop.quit()

        try:
            page.runJavaScript(
                "window.__CHATHUB_DIAG_RESULT || ''", on_value
            )
        except Exception:
            break
        QTimer.singleShot(200, loop.quit)
        loop.exec()
        value = holder.get("value")
        if value:
            result = str(value)
            break
        # Даём странице время на асинхронные вызовы enumerateDevices.
        wait_loop = QEventLoop()
        QTimer.singleShot(150, wait_loop.quit)
        wait_loop.exec()

    try:
        page.runJavaScript("window.__CHATHUB_DIAG_RESULT = '';")
    except Exception:
        pass

    if not result:
        return "Страница не ответила за отведённое время.\n"
    return result + "\n"


class CustomWebPage(QWebEnginePage):
    def __init__(self, profile, parent=None, on_custom_notify=None):
        super().__init__(profile, parent)
        self._on_custom_notify = on_custom_notify

    def javaScriptConsoleMessage(self, level, message, lineNumber, sourceID):
        # Перехватываем внутренние сигналы уведомлений и счетчиков из нашего скрипта в Телемосте / MAX
        if message and message.startswith("__CHATHUB_EVENT__:"):
            if self._on_custom_notify:
                self._on_custom_notify(message[len("__CHATHUB_EVENT__:"):])
            return
        if message and message.startswith("ChatHub"):
            _remember_js_message(message)
            log_line(f"JS {message}")
        elif message:
            try:
                is_error = "error" in str(getattr(level, "name", level)).lower()
            except Exception:
                is_error = False
            if is_error:
                _remember_js_message(message)
                log_line(f"JS error: {message} ({sourceID}:{lineNumber})")
        super().javaScriptConsoleMessage(level, message, lineNumber, sourceID)

    # Домены, которые разрешено открывать внутри профиля приложения.
    # Сравнение идёт по хосту, а не по подстроке в URL, чтобы нельзя было
    # подсунуть "yandex.ru.evil.com" или "evil.com/login".
    ALLOWED_INTERNAL_DOMAINS = (
        "yandex.ru",
        "yandex.net",
        "yandex.com",
        "yastatic.net",
        "max.ru",
        "vk.com",
        "vk.me",
        "userapi.com",
    )

    @classmethod
    def _is_internal_url(cls, url):
        scheme = url.scheme().lower()
        if scheme in ("about", "blob", "data"):
            return True
        if scheme not in ("http", "https"):
            return False
        host = url.host().lower().rstrip(".")
        if not host:
            return False
        return any(host == domain or host.endswith("." + domain)
                   for domain in cls.ALLOWED_INTERNAL_DOMAINS)

    def acceptNavigationRequest(self, url, nav_type, is_main_frame):
        # Субфреймы не трогаем: блокировка сторонних iframe ломает плееры, капчу и виджеты
        if not is_main_frame:
            return super().acceptNavigationRequest(url, nav_type, is_main_frame)

        # Навигация внутри доменов Телемоста, MAX и их OAuth-страниц
        if self._is_internal_url(url):
            return super().acceptNavigationRequest(url, nav_type, is_main_frame)

        # Внешние ссылки и редиректы открываем в системном браузере, а не внутри профиля
        if nav_type == QWebEnginePage.NavigationType.NavigationTypeLinkClicked:
            QDesktopServices.openUrl(url)
            return False

        if url.scheme().lower() in ("http", "https"):
            QDesktopServices.openUrl(url)
            return False

        return super().acceptNavigationRequest(url, nav_type, is_main_frame)

class CustomWebView(QWebEngineView):
    # Минимальная CSS-ширина, при которой мессенджеры показывают ПК-вёрстку.
    DESKTOP_VIEW_MIN_CSS_WIDTH = 1024.0

    def __init__(self, parent=None):
        super().__init__(parent)
        self._popup_views = []
        self._desktop_view = False
        self._user_zoom = 1.0
        self.loadFinished.connect(self._update_view_zoom)

    def set_view_mode(self, desktop_view, user_zoom):
        """Применяет режим ПК/мобильный и пользовательский масштаб."""
        self._desktop_view = bool(desktop_view)
        self._user_zoom = float(user_zoom)
        self._update_view_zoom()

    def _update_view_zoom(self, *_args):
        # На Windows/macOS режим не включается и масштаб не трогаем.
        if not self._desktop_view and abs(self._user_zoom - 1.0) < 1e-6:
            if abs(self.zoomFactor() - 1.0) > 1e-6:
                self.setZoomFactor(1.0)
            return

        base_zoom = 1.0
        if self._desktop_view:
            width = max(self.width(), 800)
            base_zoom = min(1.0, width / self.DESKTOP_VIEW_MIN_CSS_WIDTH)
        effective = max(0.25, min(5.0, base_zoom * self._user_zoom))
        if abs(self.zoomFactor() - effective) > 1e-4:
            self.setZoomFactor(effective)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_view_zoom()

    def createWindow(self, _type):
        # Создаем фоновый обработчик для новых вкладок (например, при скачивании файлов из Яндекса),
        # чтобы они не перезагружали текущее окно чата
        log_line(f"ChatHub createWindow: type={_type}")
        popup = QWebEngineView()
        popup_page = CustomWebPage(self.page().profile(), popup)
        popup.setPage(popup_page)

        owner = self.window()
        attach_handlers = getattr(owner, "attach_popup_page_handlers", None)
        if callable(attach_handlers):
            attach_handlers(popup_page)

        self._popup_views.append(popup)
        logged_blank = False

        def on_url_changed(url):
            nonlocal logged_blank
            url_str = url.toString()
            # Если пользователь перешел на саму комнату/чат, открываем в основном окне
            if "telemost.yandex" in url_str or "max.ru" in url_str:
                log_line(f"ChatHub popup -> основная вкладка: {url_str}")
                self.load(url)
                if popup in self._popup_views:
                    self._popup_views.remove(popup)
                popup.deleteLater()
            elif url_str and not url_str.startswith("about:blank"):
                # Открываем внешние всплывающие окна в системном браузере
                log_line(f"ChatHub popup -> внешний браузер: {url_str}")
                QDesktopServices.openUrl(url)
                if popup in self._popup_views:
                    self._popup_views.remove(popup)
                popup.deleteLater()
            elif not logged_blank:
                # window.open('') часто сначала открывает about:blank,
                # а содержимое дописывает позже. Такое окно остаётся скрытым.
                logged_blank = True
                log_line("ChatHub popup: about:blank (ожидание содержимого)")

        popup_page.urlChanged.connect(on_url_changed)
        return popup

def _app_icon_candidates(app_dir, filename):
    """Пути, где может лежать иконка приложения (установка, _MEIPASS, исходники)."""
    dirs = []
    if app_dir:
        dirs.append(app_dir)
    base = getattr(sys, "_MEIPASS", None)
    if base:
        dirs.extend([base, os.path.join(base, "assets")])
    if getattr(sys, "frozen", False):
        exe_dir = os.path.dirname(os.path.abspath(sys.executable))
        dirs.extend([
            exe_dir,
            os.path.join(exe_dir, "assets"),
            os.path.join(exe_dir, "..", "Resources"),
            os.path.join(exe_dir, "..", "Frameworks"),
        ])
    here = os.path.dirname(os.path.abspath(__file__))
    dirs.extend([here, os.path.join(os.path.dirname(here), "assets")])
    seen = set()
    paths = []
    for directory in dirs:
        full = os.path.abspath(directory)
        if full in seen:
            continue
        seen.add(full)
        paths.append(os.path.join(full, filename))
    return paths


def create_chat_icon(app_dir=None):
    """Загружает иконку приложения из chathub.ico / chathub.png.

    Иконка не рисуется кодом и не перезаписывает файлы на диске: используются
    файлы из комплекта поставки (assets/chathub.* или рядом с приложением).
    """
    order = ("chathub.ico", "chathub.png") if sys.platform == "win32" else (
        "chathub.png", "chathub.ico"
    )
    for filename in order:
        for path in _app_icon_candidates(app_dir, filename):
            if not os.path.isfile(path):
                continue
            icon = QIcon(path)
            if not icon.isNull():
                return icon
    return QIcon()

def setup_windows_integration(app_dir):
    """Компилирует ChatHub.exe и создает ярлыки.

    Возвращает True только если ярлыки созданы и, когда компилятор доступен,
    ChatHub.exe действительно собран. Иначе установщик не должен писать
    «Setup finished successfully!».
    """
    print("=== Настройка интеграции ChatHub для Windows ===")

    ok = True
    ico_path = os.path.join(app_dir, "chathub.ico")
    exe_path = os.path.join(app_dir, "ChatHub.exe")
    cs_path = os.path.join(app_dir, "launcher.cs")

    cs_code = """using System;
using System.IO;
using System.Diagnostics;
using System.Runtime.InteropServices;

class Program {
    [DllImport("shell32.dll", SetLastError=true)]
    static extern int SetCurrentProcessExplicitAppUserModelID([MarshalAs(UnmanagedType.LPWStr)] string AppID);

    [DllImport("user32.dll", CharSet = CharSet.Unicode)]
    static extern int MessageBox(IntPtr hWnd, string text, string caption, uint type);

    [STAThread]
    static void Main() {
        try { SetCurrentProcessExplicitAppUserModelID("ChatHub.Unified.Desktop.1.0"); } catch {}
        string dir = AppDomain.CurrentDomain.BaseDirectory;
        string runtime = Path.Combine(dir, "runtime");
        string pyw = Path.Combine(runtime, "pythonw.exe");
        string app = Path.Combine(dir, "app.py");

        // Без консоли ошибку видно только через MessageBox.
        if (!File.Exists(app)) {
            MessageBox(IntPtr.Zero,
                "Не найден файл app.py.\\n\\nПапка Chat Hub скопирована не полностью.\\nРаспакуйте архив chathub-<версия>-windows.zip заново.",
                "Chat Hub", 0x10);
            return;
        }
        if (!File.Exists(pyw)) {
            MessageBox(IntPtr.Zero,
                "Не найдено портативное окружение runtime\\\\pythonw.exe.\\n\\nЗапустите setup_windows.bat из папки Chat Hub.",
                "Chat Hub", 0x10);
            return;
        }

        ProcessStartInfo psi = new ProcessStartInfo();
        psi.FileName = pyw;
        psi.Arguments = "\\"" + app + "\\"";
        psi.WorkingDirectory = dir;
        psi.UseShellExecute = false;
        psi.CreateNoWindow = true;
        try {
            Process.Start(psi);
        } catch (Exception ex) {
            MessageBox(IntPtr.Zero, "Не удалось запустить Chat Hub:\\n" + ex.Message, "Chat Hub", 0x10);
        }
    }
}
"""
    try:
        # utf-8-sig: csc.exe без BOM читает файл в системной ANSI-кодировке
        # и портит русский текст в MessageBox.
        with open(cs_path, "w", encoding="utf-8-sig") as f:
            f.write(cs_code)
    except Exception as e:
        print(f"[ERROR] Не удалось записать launcher.cs: {e}")
        return False

    try:
        windir = os.environ.get("WINDIR", r"C:\Windows")
        csc_candidates = [
            os.path.join(windir, "Microsoft.NET", "Framework64", "v4.0.30319", "csc.exe"),
            os.path.join(windir, "Microsoft.NET", "Framework", "v4.0.30319", "csc.exe"),
        ]
        csc_path = next((p for p in csc_candidates if os.path.exists(p)), None)

        if csc_path:
            # Относительные пути + cwd=app_dir: пробелы и спецсимволы в пути
            # приложения больше не ломают командную строку csc.exe.
            cmd = [csc_path, "/target:winexe", "/out:ChatHub.exe", "/nologo"]
            if os.path.exists(ico_path):
                cmd.append("/win32icon:chathub.ico")
            cmd.append("launcher.cs")
            result = subprocess.run(cmd, cwd=app_dir, check=False)
            if result.returncode != 0:
                print(f"[ERROR] csc.exe завершился с кодом {result.returncode}; ChatHub.exe не собран.")
                ok = False
            elif not os.path.exists(exe_path):
                print("[ERROR] csc.exe не создал ChatHub.exe.")
                ok = False
            else:
                print("[OK] Создан нативный файл запуска: ChatHub.exe")
        else:
            print("[WARN] Компилятор csc.exe не найден.")
            print("       Ярлык будет запускать runtime\\pythonw.exe напрямую.")
    except Exception as e:
        print(f"[ERROR] Ошибка при сборке ChatHub.exe: {e}")
        ok = False
    finally:
        if os.path.exists(cs_path):
            try:
                os.remove(cs_path)
            except Exception:
                pass

    ps_script = """
$ErrorActionPreference = 'Stop'
$appDir = $env:CHATHUB_APP_DIR
$appId = $env:CHATHUB_APP_ID
if ([string]::IsNullOrWhiteSpace($appDir)) { throw 'CHATHUB_APP_DIR is not set.' }
if ([string]::IsNullOrWhiteSpace($appId)) { throw 'CHATHUB_APP_ID is not set.' }
$exePath = Join-Path $appDir 'ChatHub.exe'
$icoPath = Join-Path $appDir 'chathub.ico'

$code = @'
using System;
using System.Runtime.InteropServices;
using System.Runtime.InteropServices.ComTypes;

namespace ShortcutHelper {
    [ComImport, Guid("00021401-0000-0000-C000-000000000046")]
    internal class ShellLink { }

    [ComImport, InterfaceType(ComInterfaceType.InterfaceIsIUnknown), Guid("000214F9-0000-0000-C000-000000000046")]
    internal interface IShellLinkW {
        void GetPath([Out, MarshalAs(UnmanagedType.LPWStr)] System.Text.StringBuilder pszFile, int cchMaxPath, IntPtr pfd, int fFlags);
        void GetIDList(out IntPtr ppidl);
        void SetIDList(IntPtr pidl);
        void GetDescription([Out, MarshalAs(UnmanagedType.LPWStr)] System.Text.StringBuilder pszName, int cchMaxName);
        void SetDescription([MarshalAs(UnmanagedType.LPWStr)] string pszName);
        void GetWorkingDirectory([Out, MarshalAs(UnmanagedType.LPWStr)] System.Text.StringBuilder pszDir, int cchMaxPath);
        void SetWorkingDirectory([MarshalAs(UnmanagedType.LPWStr)] string pszDir);
        void GetArguments([Out, MarshalAs(UnmanagedType.LPWStr)] System.Text.StringBuilder pszArgs, int cchMaxPath);
        void SetArguments([MarshalAs(UnmanagedType.LPWStr)] string pszArgs);
        void GetHotkey(out short pwHotkey);
        void SetHotkey(short wHotkey);
        void GetShowCmd(out int piShowCmd);
        void SetShowCmd(int iShowCmd);
        void GetIconLocation([Out, MarshalAs(UnmanagedType.LPWStr)] System.Text.StringBuilder pszIconPath, int cchIconPath, out int piIcon);
        void SetIconLocation([MarshalAs(UnmanagedType.LPWStr)] string pszIconPath, int iIcon);
        void SetRelativePath([MarshalAs(UnmanagedType.LPWStr)] string pszPathRel, int dwReserved);
        void Resolve(IntPtr hwnd, int fFlags);
        void SetPath([MarshalAs(UnmanagedType.LPWStr)] string pszFile);
    }

    [ComImport, InterfaceType(ComInterfaceType.InterfaceIsIUnknown), Guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99")]
    internal interface IPropertyStore {
        void GetCount(out uint cProps);
        void GetAt(uint iProp, out PropertyKey pkey);
        void GetValue(ref PropertyKey key, out PropVariant pv);
        void SetValue(ref PropertyKey key, ref PropVariant pv);
        void Commit();
    }

    [StructLayout(LayoutKind.Sequential, Pack = 4)]
    internal struct PropertyKey {
        public Guid fmtid;
        public uint pid;
        public PropertyKey(Guid guid, uint id) { fmtid = guid; pid = id; }
    }

    [StructLayout(LayoutKind.Explicit)]
    internal struct PropVariant {
        [FieldOffset(0)] public ushort vt;
        [FieldOffset(8)] public IntPtr ptr;
        public void SetString(string val) {
            vt = 31; // VT_LPWSTR
            ptr = Marshal.StringToCoTaskMemUni(val);
        }
        public void Clear() {
            if (vt == 31 && ptr != IntPtr.Zero) Marshal.FreeCoTaskMem(ptr);
        }
    }

    public class Maker {
        public static void Create(string lnkPath, string target, string args, string workDir, string icon, string appId) {
            var link = (IShellLinkW)new ShellLink();
            link.SetPath(target);
            if (!string.IsNullOrEmpty(args)) link.SetArguments(args);
            link.SetWorkingDirectory(workDir);
            if (!string.IsNullOrEmpty(icon)) link.SetIconLocation(icon, 0);
            link.SetDescription("Chat Hub Messenger");

            var store = (IPropertyStore)link;
            var key = new PropertyKey(new Guid("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3"), 5);
            var pv = new PropVariant();
            pv.SetString(appId);
            store.SetValue(ref key, ref pv);
            store.Commit();
            pv.Clear();

            ((IPersistFile)link).Save(lnkPath, true);
        }
    }
}
'@

Add-Type -TypeDefinition $code -Language CSharp
$DesktopPath = [Environment]::GetFolderPath('Desktop')
$StartMenuPath = [Environment]::GetFolderPath('Programs')
$pyw = Join-Path $appDir 'runtime\\pythonw.exe'
if (-not (Test-Path $exePath) -and -not (Test-Path $pyw)) {
    throw 'Neither ChatHub.exe nor runtime\\pythonw.exe exists.'
}
$created = 0
foreach ($dir in @($DesktopPath, $StartMenuPath, $appDir)) {
    if ([string]::IsNullOrWhiteSpace($dir)) { continue }
    $lnk = Join-Path $dir 'Chat Hub.lnk'
    if (Test-Path $exePath) {
        [ShortcutHelper.Maker]::Create($lnk, $exePath, "", $appDir, $icoPath, $appId)
    } else {
        $arg = '"' + (Join-Path $appDir 'app.py') + '"'
        [ShortcutHelper.Maker]::Create($lnk, $pyw, $arg, $appDir, $icoPath, $appId)
    }
    if (Test-Path $lnk) { $created++ }
}
if ($created -eq 0) { throw 'No shortcuts were created.' }
Write-Output "Created shortcuts: $created"
"""
    try:
        env = os.environ.copy()
        env["CHATHUB_APP_DIR"] = app_dir
        env["CHATHUB_APP_ID"] = APP_ID
        result = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
            env=env,
            check=False,
        )
        if result.returncode != 0:
            print(f"[ERROR] PowerShell завершился с кодом {result.returncode}; ярлыки не созданы.")
            ok = False
        else:
            print("[OK] Ярлыки 'Chat Hub' с единым AppUserModelID созданы на Рабочем столе и в меню Пуск!")
    except Exception as e:
        print(f"[ERROR] Не удалось создать ярлыки: {e}")
        ok = False

    return ok

WINDOWS_ELEVATION_WRAPPER = r"""
param([string]$ScriptPath, [string]$ResultPath, [string]$StatusPath)
$ErrorActionPreference = 'Stop'
$text = ''
try {
    Set-Content -Path $StatusPath -Value 'RUNNING' -Encoding UTF8
    $arguments = "-NoProfile -NonInteractive -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$ScriptPath`" -StatusFile `"$ResultPath`""
    $p = Start-Process powershell.exe -Verb RunAs -Wait -PassThru -ArgumentList $arguments
    if (-not $p) { throw 'Не удалось запустить процесс с правами администратора.' }
    $exitCode = $null
    try { $exitCode = $p.ExitCode } catch {}
    if ($exitCode -eq 0) {
        $text = 'OK'
    } else {
        if (Test-Path $ResultPath) {
            $text = Get-Content -Path $ResultPath -Raw -ErrorAction SilentlyContinue
        }
        if ([string]::IsNullOrWhiteSpace($text)) {
            if ($exitCode -ne $null) {
                $text = "Не удалось настроить маршруты (код $exitCode)."
            } else {
                $text = 'Скрипт настройки не записал результат.'
            }
        } elseif ($text.Trim() -eq 'RUNNING') {
            $text = 'Скрипт настройки не завершился.'
        } else {
            $text = $text.Trim()
        }
    }
} catch {
    $text = 'Запрос прав администратора отменён или недоступен.'
}
try {
    Set-Content -Path "${StatusPath}.tmp" -Value $text -Encoding UTF8
    Move-Item -Path "${StatusPath}.tmp" -Destination $StatusPath -Force
} catch {
    Set-Content -Path $StatusPath -Value 'Не удалось записать статус настройки.' -Encoding UTF8
}
"""


class VpnBypassManager:
    """Маршруты в обход TUN/VPN для доменов Яндекс Телемоста, MAX и VK.

    Настройка выполняется отдельным процессом с правами администратора
    (UAC на Windows, pkexec/sudo на Linux). Маршруты добавляются только для
    конкретных IP/подсетей мессенджеров, а не для всего трафика пользователя.
    """

    DOMAINS = (
        "telemost.yandex.ru",
        "telemost.yandex.net",
        "yandex.ru",
        "yandex.net",
        "yastatic.net",
        "web.max.ru",
        "max.ru",
        "vk.com",
        "vk.me",
        "userapi.com",
        "api.vk.com",
        "id.vk.com",
        "login.vk.com",
        "mycdn.me",
        "vk-cdn.net",
        "okcdn.ru",
        "stun.yandex.ru",
        "turn.yandex.ru",
        "stun.telemost.yandex.net",
        "turn.telemost.yandex.net",
    )

    # Основные IPv4-диапазоны Яндекса и VK/MAX. Нужны, чтобы маршруты
    # работали даже если DNS в момент включения вернул не все адреса.
    STATIC_NETWORKS = (
        "5.255.192.0/18",
        "77.88.0.0/18",
        "87.250.224.0/19",
        "93.158.128.0/18",
        "213.180.192.0/19",
        "87.240.128.0/18",
        "93.186.224.0/20",
        "95.142.192.0/20",
        "185.32.248.0/22",
        "217.20.144.0/20",
    )

    VPN_MARKERS = (
        "tun", "tap", "wg", "wintun", "wireguard", "amnezia", "hiddify",
        "openvpn", "vpn", "ppp", "utun", "tailscale", "zerotier", "zt",
        "nebula", "warp", "clash", "singbox", "sing-box", "mihomo",
        "outline", "proton", "nord", "express",
        "docker", "virbr", "veth", "lxc", "podman", "vmnet", "vboxnet", "br-",
        "ipsec",
    )

    def __init__(self, base_data_path):
        self.base_data_path = base_data_path
        self.marker_path = os.path.join(base_data_path, "vpn_bypass.json")

    def _is_vpn_interface(self, name):
        value = (name or "").lower()
        return any(marker in value for marker in self.VPN_MARKERS)

    def system_boot_time(self):
        """Приблизительное время загрузки ОС, чтобы понять, живы ли маршруты."""
        try:
            if sys.platform.startswith("linux"):
                with open("/proc/stat", "r", encoding="utf-8") as f:
                    for line in f:
                        if line.startswith("btime "):
                            return float(line.split()[1])
            elif sys.platform == "win32":
                get_tick_count = ctypes.windll.kernel32.GetTickCount64
                get_tick_count.restype = ctypes.c_ulonglong
                return time.time() - (get_tick_count() / 1000.0)
            elif sys.platform == "darwin":
                output = subprocess.check_output(
                    ["sysctl", "-n", "kern.boottime"],
                    text=True, encoding="utf-8", errors="replace", timeout=10,
                )
                match = re.search(r"sec\s*=\s*(\d+)", output)
                if match:
                    return float(match.group(1))
        except Exception:
            pass
        return 0.0

    def load_marker(self):
        try:
            with open(self.marker_path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, json.JSONDecodeError):
            return None
        if not isinstance(data, dict) or not isinstance(data.get("routes"), list):
            return None
        return data

    def save_marker(self, routes, gateway, dev, applied=True):
        data = {
            "routes": [str(route) for route in routes],
            "gateway": gateway,
            "dev": dev or "",
            "created_at": time.time(),
            "applied": bool(applied),
        }
        try:
            with open(self.marker_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except OSError:
            pass

    def clear_marker(self):
        try:
            if os.path.exists(self.marker_path):
                os.remove(self.marker_path)
        except OSError:
            pass

    def _as_networks(self, routes):
        networks = []
        for route in routes or []:
            if isinstance(route, (ipaddress.IPv4Network, ipaddress.IPv6Network)):
                networks.append(route)
                continue
            try:
                networks.append(ipaddress.ip_network(str(route)))
            except ValueError:
                continue
        return networks

    def _sanitize_networks(self, routes):
        """Не даём подменённому marker-файлу удалить default или крупные сети."""
        static = {ipaddress.ip_network(item) for item in self.STATIC_NETWORKS}
        safe = []
        for net in self._as_networks(routes):
            if net.version != 4:
                continue
            if net in static:
                safe.append(net)
            elif net.prefixlen == 32 and net.network_address.is_global:
                safe.append(net)
        return safe

    def _marker_networks(self, marker):
        return self._sanitize_networks((marker or {}).get("routes", []))

    def routes_active(self, marker):
        """Проверяет, что маршруты из marker реально присутствуют в системе."""
        routes = self._marker_networks(marker)
        if not routes:
            return False
        try:
            if sys.platform == "win32":
                output = subprocess.check_output(
                    [
                        "powershell", "-NoProfile", "-NonInteractive", "-Command",
                        "Get-NetRoute -AddressFamily IPv4 -ErrorAction SilentlyContinue | "
                        "Select-Object -ExpandProperty DestinationPrefix",
                    ],
                    text=True, encoding="utf-8", errors="replace", timeout=20,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                active = {
                    line.strip().lstrip("\ufeff")
                    for line in output.splitlines()
                    if line.strip()
                }
                return all(net.with_prefixlen in active for net in routes)

            if sys.platform == "darwin":
                output = subprocess.check_output(
                    ["netstat", "-rn", "-f", "inet"],
                    text=True, encoding="utf-8", errors="replace", timeout=20,
                )
                active = set()
                for line in output.splitlines():
                    tokens = line.split()
                    if len(tokens) < 4:
                        continue
                    destination = tokens[0]
                    if destination in ("Destination", "default"):
                        continue
                    active.add(destination)
                return all(
                    net.with_prefixlen in active
                    or str(net.network_address) in active
                    for net in routes
                )

            if sys.platform.startswith("linux"):
                output = subprocess.check_output(
                    ["ip", "-j", "route", "show", "table", "10007"],
                    text=True, encoding="utf-8", errors="replace", timeout=20,
                )
                entries = json.loads(output or "[]")
                active = {str(entry.get("dst") or "") for entry in entries}
                return all(net.with_prefixlen in active for net in routes)
        except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
            return False
        return False

    def detect_gateway(self):
        if sys.platform == "win32":
            return self._detect_gateway_windows()
        if sys.platform.startswith("linux"):
            return self._detect_gateway_linux()
        if sys.platform == "darwin":
            return self._detect_gateway_macos()
        raise RuntimeError(
            "Автоматический обход VPN поддерживается на Windows, Linux и macOS."
        )

    def _detect_gateway_windows(self):
        ps_script = (
            "Get-NetRoute -DestinationPrefix '0.0.0.0/0' -ErrorAction SilentlyContinue | "
            "Where-Object { $_.NextHop -ne '0.0.0.0' } | "
            "ForEach-Object { "
            "$adapter = Get-NetAdapter -InterfaceIndex $_.ifIndex -ErrorAction SilentlyContinue; "
            "[PSCustomObject]@{ Gateway=$_.NextHop; IfIndex=$_.ifIndex; "
            "Alias=$adapter.Name; Description=$adapter.InterfaceDescription; "
            "Hardware=$adapter.HardwareInterface; Metric=$_.RouteMetric } "
            "} | ConvertTo-Json -Compress"
        )
        try:
            output = subprocess.check_output(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_script],
                text=True, encoding="utf-8", errors="replace", timeout=20,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except (OSError, subprocess.SubprocessError) as exc:
            raise RuntimeError(f"Не удалось прочитать маршруты Windows: {exc}") from exc

        output = output.strip().lstrip("\ufeff")
        if not output:
            raise RuntimeError("В Windows не найден маршрут по умолчанию.")
        try:
            data = json.loads(output)
        except json.JSONDecodeError as exc:
            raise RuntimeError("Не удалось разобрать маршруты Windows.") from exc
        if isinstance(data, dict):
            data = [data]

        candidates = []
        for item in data:
            alias = str(item.get("Alias") or "")
            description = str(item.get("Description") or "")
            gateway = str(item.get("Gateway") or "")
            if not gateway or gateway == "0.0.0.0":
                continue
            if self._is_vpn_interface(alias + " " + description):
                continue
            try:
                ipaddress.IPv4Address(gateway)
            except ValueError:
                continue
            try:
                metric = int(item.get("Metric") or 9999)
            except (TypeError, ValueError):
                metric = 9999
            hardware_rank = 0 if item.get("Hardware") else 1
            candidates.append(
                (hardware_rank, metric, gateway, alias, item.get("IfIndex"))
            )

        if not candidates:
            raise RuntimeError(
                "Не найден физический шлюз. Похоже, VPN перехватил все маршруты "
                "по умолчанию. Отключите VPN или настройте split tunneling вручную."
            )
        candidates.sort(key=lambda item: (item[0], item[1]))
        _, _, gateway, alias, ifindex = candidates[0]
        return gateway, alias, ifindex

    def _detect_gateway_linux(self):
        routes = []
        try:
            output = subprocess.check_output(
                ["ip", "-j", "route", "show", "table", "all"],
                text=True, encoding="utf-8", errors="replace", timeout=20,
            )
            routes = json.loads(output or "[]")
        except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
            try:
                output = subprocess.check_output(
                    ["ip", "route", "show", "table", "all"],
                    text=True, encoding="utf-8", errors="replace", timeout=20,
                )
            except (OSError, subprocess.SubprocessError) as exc:
                raise RuntimeError(f"Не удалось прочитать маршруты Linux: {exc}") from exc
            for line in output.splitlines():
                tokens = line.split()
                if not tokens or tokens[0] != "default":
                    continue
                dev = tokens[tokens.index("dev") + 1] if "dev" in tokens else ""
                gateway = tokens[tokens.index("via") + 1] if "via" in tokens else ""
                metric = 0
                if "metric" in tokens:
                    try:
                        metric = int(tokens[tokens.index("metric") + 1])
                    except (ValueError, IndexError):
                        metric = 0
                routes.append({
                    "dst": "default",
                    "dev": dev,
                    "gateway": gateway,
                    "metric": metric,
                })

        candidates = []
        for route in routes:
            dst = str(route.get("dst") or "")
            if dst not in ("default", "0.0.0.0/0"):
                continue
            dev = str(route.get("dev") or "")
            gateway = str(route.get("gateway") or "")
            if not dev or not gateway or gateway == "0.0.0.0":
                continue
            if self._is_vpn_interface(dev):
                continue
            if not re.fullmatch(r"[A-Za-z0-9_.:@-]+", dev):
                continue
            try:
                ipaddress.IPv4Address(gateway)
            except ValueError:
                continue
            try:
                metric = int(route.get("metric") or 0)
            except (TypeError, ValueError):
                metric = 0
            try:
                priority = int(route.get("priority") or 0)
            except (TypeError, ValueError):
                priority = 0
            candidates.append((metric, priority, gateway, dev))

        if not candidates:
            raise RuntimeError(
                "Не найден физический шлюз. Похоже, VPN перехватил все маршруты "
                "по умолчанию. Отключите VPN или настройте split tunneling вручную."
            )
        candidates.sort(key=lambda item: (item[0], item[1]))
        _, _, gateway, dev = candidates[0]
        return gateway, dev, None

    def _detect_gateway_macos(self):
        try:
            output = subprocess.check_output(
                ["netstat", "-rn", "-f", "inet"],
                text=True, encoding="utf-8", errors="replace", timeout=20,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            raise RuntimeError(f"Не удалось прочитать маршруты macOS: {exc}") from exc

        candidates = []
        for line in output.splitlines():
            tokens = line.split()
            if len(tokens) < 4 or tokens[0] != "default":
                continue
            gateway = tokens[1]
            netif = tokens[3]
            if not gateway or gateway.startswith("link#") or gateway == "0.0.0.0":
                continue
            if self._is_vpn_interface(netif):
                continue
            try:
                ipaddress.IPv4Address(gateway)
            except ValueError:
                continue
            candidates.append((gateway, netif))

        if not candidates:
            raise RuntimeError(
                "Не найден физический шлюз. Похоже, VPN перехватил все маршруты "
                "по умолчанию. Отключите VPN или настройте split tunneling вручную."
            )
        gateway, netif = candidates[0]
        return gateway, netif, None

    def resolve_routes(self):
        static = [ipaddress.ip_network(item) for item in self.STATIC_NETWORKS]
        routes = set(static)
        for domain in self.DOMAINS:
            try:
                infos = socket.getaddrinfo(domain, 443, socket.AF_INET, socket.SOCK_STREAM)
            except OSError:
                continue
            for info in infos:
                address = info[4][0]
                try:
                    host = ipaddress.ip_network(address + "/32", strict=False)
                except ValueError:
                    continue
                if not any(host.subnet_of(net) for net in static if host.version == net.version):
                    routes.add(host)
        return sorted(
            self._sanitize_networks(routes),
            key=lambda net: (int(net.network_address), net.prefixlen),
        )

    def _build_windows_enable_script(self, routes, gateway, stale_routes):
        lines = [
            "param([string]$StatusFile)",
            "$ErrorActionPreference = 'SilentlyContinue'",
            "Set-Content -Path $StatusFile -Value 'RUNNING' -Encoding UTF8",
            "$script:errors = @()",
            "function Add-Route($dest, $mask, $gw) {",
            "  & route.exe change $dest mask $mask $gw metric 1 > $null 2>&1",
            "  if ($LASTEXITCODE -ne 0) { & route.exe add $dest mask $mask $gw metric 1 > $null 2>&1 }",
            "  if ($LASTEXITCODE -ne 0) { $script:errors += \"$dest/$mask\" }",
            "}",
        ]
        for net in stale_routes:
            if net.version == 4:
                lines.append(
                    f"& route.exe delete '{net.network_address}' mask '{net.netmask}' > $null 2>&1"
                )
        for net in routes:
            if net.version == 4:
                lines.append(
                    f"Add-Route '{net.network_address}' '{net.netmask}' '{gateway}'"
                )
        lines.extend([
            "if ($script:errors.Count -eq 0) { Set-Content -Path $StatusFile -Value 'OK' -Encoding UTF8; exit 0 }",
            "else { Set-Content -Path $StatusFile -Value ($script:errors -join ', ') -Encoding UTF8; exit 1 }",
        ])
        return "\n".join(lines) + "\n"

    def _build_windows_disable_script(self, routes):
        lines = [
            "param([string]$StatusFile)",
            "$ErrorActionPreference = 'SilentlyContinue'",
            "Set-Content -Path $StatusFile -Value 'RUNNING' -Encoding UTF8",
        ]
        for net in routes:
            if net.version == 4:
                lines.append(
                    f"& route.exe delete '{net.network_address}' mask '{net.netmask}' > $null 2>&1"
                )
        lines.append("Set-Content -Path $StatusFile -Value 'OK' -Encoding UTF8")
        lines.append("exit 0")
        return "\n".join(lines) + "\n"

    def _build_macos_enable_script(self, routes, gateway, stale_routes):
        lines = [
            "#!/bin/bash",
            "STATUS=\"$1\"",
            "printf 'RUNNING' > \"$STATUS\"",
            "chmod 0644 \"$STATUS\" 2>/dev/null || true",
            "ROUTE=/sbin/route",
            "errors=\"\"",
        ]
        for net in stale_routes:
            if net.version == 4:
                if net.prefixlen == 32:
                    lines.append(
                        f"\"$ROUTE\" -n delete -host {net.network_address} >/dev/null 2>&1 || true"
                    )
                else:
                    lines.append(
                        f"\"$ROUTE\" -n delete -net {net.with_prefixlen} >/dev/null 2>&1 || true"
                    )
        for net in routes:
            if net.version == 4:
                if net.prefixlen == 32:
                    lines.append(
                        f"if ! \"$ROUTE\" -n add -host {net.network_address} {gateway} "
                        f">/dev/null 2>&1; then errors=\"$errors {net}\"; fi"
                    )
                else:
                    lines.append(
                        f"if ! \"$ROUTE\" -n add -net {net.with_prefixlen} {gateway} "
                        f">/dev/null 2>&1; then errors=\"$errors {net}\"; fi"
                    )
        lines.append(
            "if [ -z \"$errors\" ]; then printf 'OK' > \"$STATUS\"; "
            "else printf '%s' \"$errors\" > \"$STATUS\"; fi"
        )
        lines.append("chmod 0644 \"$STATUS\" 2>/dev/null || true")
        return "\n".join(lines) + "\n"

    def _build_macos_disable_script(self, routes):
        lines = [
            "#!/bin/bash",
            "STATUS=\"$1\"",
            "printf 'RUNNING' > \"$STATUS\"",
            "chmod 0644 \"$STATUS\" 2>/dev/null || true",
            "ROUTE=/sbin/route",
        ]
        for net in routes:
            if net.version == 4:
                if net.prefixlen == 32:
                    lines.append(
                        f"\"$ROUTE\" -n delete -host {net.network_address} >/dev/null 2>&1 || true"
                    )
                else:
                    lines.append(
                        f"\"$ROUTE\" -n delete -net {net.with_prefixlen} >/dev/null 2>&1 || true"
                    )
        lines.append("printf 'OK' > \"$STATUS\"")
        lines.append("chmod 0644 \"$STATUS\" 2>/dev/null || true")
        return "\n".join(lines) + "\n"

    def _build_linux_enable_script(self, routes, gateway, dev, stale_routes):
        table = 10007
        priority = 10
        lines = [
            "#!/bin/bash",
            "STATUS=\"$1\"",
            "printf 'RUNNING' > \"$STATUS\"",
            "chmod 0644 \"$STATUS\" 2>/dev/null || true",
            "IP_BIN=$(command -v ip || echo /sbin/ip)",
            "errors=\"\"",
            "run() { if ! \"$@\" >/dev/null 2>&1; then errors=\"$errors $*\"; fi; }",
        ]
        for net in stale_routes:
            if net.version == 4:
                lines.append(
                    f"\"$IP_BIN\" rule del to {net.with_prefixlen} lookup {table} "
                    f"priority {priority} >/dev/null 2>&1 || true"
                )
                lines.append(
                    f"\"$IP_BIN\" route del {net.with_prefixlen} table {table} "
                    f">/dev/null 2>&1 || true"
                )
        for net in routes:
            if net.version == 4:
                lines.append(
                    f"\"$IP_BIN\" rule del to {net.with_prefixlen} lookup {table} "
                    f"priority {priority} >/dev/null 2>&1 || true"
                )
                lines.append(
                    f"\"$IP_BIN\" route del {net.with_prefixlen} table {table} "
                    f">/dev/null 2>&1 || true"
                )
                lines.append(
                    f"run \"$IP_BIN\" route replace {net.with_prefixlen} via {gateway} "
                    f"dev {dev} table {table} metric 50"
                )
                lines.append(
                    f"run \"$IP_BIN\" rule add to {net.with_prefixlen} lookup {table} "
                    f"priority {priority}"
                )
        lines.append(
            "if [ -z \"$errors\" ]; then printf 'OK' > \"$STATUS\"; "
            "else printf '%s' \"$errors\" > \"$STATUS\"; fi"
        )
        lines.append("chmod 0644 \"$STATUS\" 2>/dev/null || true")
        return "\n".join(lines) + "\n"

    def _build_linux_disable_script(self, routes):
        table = 10007
        priority = 10
        lines = [
            "#!/bin/bash",
            "STATUS=\"$1\"",
            "printf 'RUNNING' > \"$STATUS\"",
            "chmod 0644 \"$STATUS\" 2>/dev/null || true",
            "IP_BIN=$(command -v ip || echo /sbin/ip)",
        ]
        for net in routes:
            if net.version == 4:
                lines.append(
                    f"\"$IP_BIN\" rule del to {net.with_prefixlen} lookup {table} "
                    f"priority {priority} >/dev/null 2>&1 || true"
                )
                lines.append(
                    f"\"$IP_BIN\" route del {net.with_prefixlen} table {table} "
                    f">/dev/null 2>&1 || true"
                )
        lines.append("printf 'OK' > \"$STATUS\"")
        lines.append("chmod 0644 \"$STATUS\" 2>/dev/null || true")
        return "\n".join(lines) + "\n"

    def _wait_for_status(self, status_path, process):
        deadline = time.time() + 120
        empty_since = None
        running_since = None
        while time.time() < deadline:
            QApplication.processEvents()
            status = None
            if os.path.exists(status_path):
                try:
                    with open(status_path, "r", encoding="utf-8-sig", errors="replace") as f:
                        status = f.read().strip()
                except OSError:
                    status = None
                if status:
                    if status == "OK":
                        return True, "OK"
                    if status == "RUNNING":
                        if running_since is None:
                            running_since = time.time()
                        elif time.time() - running_since > 100.0:
                            return False, "Скрипт настройки не завершился (статус RUNNING)."
                    else:
                        return False, status
                if status != "RUNNING":
                    if empty_since is None:
                        empty_since = time.time()
                    elif time.time() - empty_since > 5.0:
                        return False, "Скрипт настройки завершился без статуса (пустой файл статуса)."
            else:
                empty_since = None
            if process is not None and process.poll() is not None:
                if not os.path.exists(status_path):
                    return False, "Запрос прав отменён или нет доступа к настройке маршрутов."
                if status == "RUNNING":
                    return False, "Запрос прав отменён или нет доступа к настройке маршрутов."
            time.sleep(0.1)
        return False, "Истекло время ожидания настройки маршрутов."

    def _run_elevated(self, script_text, action):
        temp_dir = tempfile.mkdtemp(prefix="chathub_vpn_")
        status_path = os.path.join(temp_dir, "status.txt")
        # Сразу создаём непустой статус, чтобы GUI никогда не читал пустой файл.
        try:
            with open(status_path, "w", encoding="utf-8") as f:
                f.write("RUNNING")
        except OSError:
            pass

        # result.txt пишет elevated-процесс. На Windows кладём его в общую
        # папку Public, чтобы он был доступен даже при UAC с другой учётной записью.
        result_dir = temp_dir
        if sys.platform == "win32":
            public_dir = os.environ.get("PUBLIC") or temp_dir
            try:
                result_dir = tempfile.mkdtemp(prefix="chathub_vpn_result_", dir=public_dir)
            except OSError:
                result_dir = temp_dir
        result_path = os.path.join(result_dir, "result.txt")

        try:
            if sys.platform == "win32":
                script_path = os.path.join(result_dir, "routes.ps1")
                wrapper_path = os.path.join(temp_dir, "run_elevated.ps1")
                with open(script_path, "w", encoding="utf-8") as f:
                    f.write(script_text)
                wrapper = WINDOWS_ELEVATION_WRAPPER
                with open(wrapper_path, "w", encoding="utf-8-sig") as f:
                    f.write(wrapper)
                process = subprocess.Popen(
                    [
                        "powershell", "-NoProfile", "-NonInteractive",
                        "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden",
                        "-File", wrapper_path,
                        "-ScriptPath", script_path,
                        "-ResultPath", result_path,
                        "-StatusPath", status_path,
                    ],
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                return self._wait_for_status(status_path, process)

            if sys.platform == "darwin":
                script_path = os.path.join(temp_dir, "routes.sh")
                with open(script_path, "w", encoding="utf-8") as f:
                    f.write(script_text)
                os.chmod(script_path, 0o700)
                bash = shutil.which("bash") or "/bin/bash"
                if os.geteuid() == 0:
                    process = subprocess.Popen([bash, script_path, status_path])
                else:
                    osascript = shutil.which("osascript") or "/usr/bin/osascript"
                    if os.path.exists(osascript):
                        def _as_quote(value):
                            return value.replace("\\", "\\\\").replace('"', '\\"')

                        apple_script = (
                            'do shell script "' + _as_quote(bash) + ' " '
                            '& quoted form of "' + _as_quote(script_path) + '" '
                            '& " " & quoted form of "' + _as_quote(status_path) + '" '
                            'with administrator privileges'
                        )
                        process = subprocess.Popen([osascript, "-e", apple_script])
                    else:
                        sudo = shutil.which("sudo")
                        if not sudo:
                            return False, "Не найден osascript/sudo для получения прав администратора."
                        process = subprocess.Popen([sudo, "-n", bash, script_path, status_path])
                return self._wait_for_status(status_path, process)

            if sys.platform.startswith("linux"):
                script_path = os.path.join(temp_dir, "routes.sh")
                with open(script_path, "w", encoding="utf-8") as f:
                    f.write(script_text)
                os.chmod(script_path, 0o700)
                bash = shutil.which("bash") or "/bin/bash"
                if os.geteuid() == 0:
                    process = subprocess.Popen([bash, script_path, status_path])
                else:
                    pkexec = shutil.which("pkexec")
                    if pkexec:
                        process = subprocess.Popen([pkexec, bash, script_path, status_path])
                    else:
                        sudo = shutil.which("sudo")
                        if not sudo:
                            return False, "Не найден pkexec/sudo для получения прав администратора."
                        process = subprocess.Popen([sudo, "-n", bash, script_path, status_path])
                return self._wait_for_status(status_path, process)

            return False, "Автоматический обход VPN поддерживается на Windows, Linux и macOS."
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)
            if result_dir != temp_dir:
                shutil.rmtree(result_dir, ignore_errors=True)

    def enable(self):
        gateway, dev, _ = self.detect_gateway()
        routes = self.resolve_routes()
        if not routes:
            raise RuntimeError("Не удалось определить IP-адреса мессенджеров.")

        stale_routes = self._marker_networks(self.load_marker())
        self.save_marker(routes, gateway, dev, applied=False)

        if sys.platform == "win32":
            script = self._build_windows_enable_script(routes, gateway, stale_routes)
        elif sys.platform == "darwin":
            script = self._build_macos_enable_script(routes, gateway, stale_routes)
        else:
            script = self._build_linux_enable_script(routes, gateway, dev, stale_routes)

        ok, message = self._run_elevated(script, "enable")
        if not ok:
            # Если пользователь отменил UAC/polkit, маршруты не менялись — чистим marker.
            if "отменён" in message or "нет доступа" in message:
                self.clear_marker()
            raise RuntimeError(message)
        self.save_marker(routes, gateway, dev, applied=True)
        return routes, gateway, dev

    def disable(self, routes=None):
        marker = self.load_marker()
        if routes is None:
            routes = self._marker_networks(marker)
        else:
            routes = self._sanitize_networks(routes)
        if not routes:
            self.clear_marker()
            return True, "OK"

        if sys.platform == "win32":
            script = self._build_windows_disable_script(routes)
        elif sys.platform == "darwin":
            script = self._build_macos_disable_script(routes)
        else:
            script = self._build_linux_disable_script(routes)

        ok, message = self._run_elevated(script, "disable")
        if ok:
            self.clear_marker()
        return ok, message


class ChatHubApp(QMainWindow):
    def __init__(self, app_icon):
        super().__init__()
        
        self.setWindowTitle("Chat Hub")
        self.resize(1280, 800)
        self.setMinimumSize(800, 600)
        
        if getattr(sys, 'frozen', False):
            self.app_dir = os.path.dirname(sys.executable)
        else:
            self.app_dir = os.path.dirname(os.path.abspath(__file__))

        if sys.platform == "darwin" and not (
            os.environ.get("CHATHUB_DATA_DIR")
            or is_portable_install(self.app_dir)
        ):
            # В .app нельзя писать внутрь бандла: подпись/карантин и права.
            self.base_data_path = os.path.expanduser(
                "~/Library/Application Support/ChatHub/UserData"
            )
        else:
            self.base_data_path = os.path.join(
                portable_data_root(self.app_dir), "UserData"
            )
        if not os.path.exists(self.base_data_path):
            os.makedirs(self.base_data_path)

        # Журнал создаётся в main(); здесь только запоминаем путь для меню.
        self.log_path = LOG_PATH or configure_logging(self.app_dir)

        # Профили, чьи файлы не удалось удалить сразу (на Windows они ещё открыты),
        # окончательно удаляются при следующем запуске.
        self._pending_deletions = set()
        self._last_notification_at = {}
        self._recent_notifications = {}
        self.cleanup_pending_deletions()

        self.vpn_manager = VpnBypassManager(self.base_data_path)
        self.vpn_bypass_active = False
        self._vpn_busy = False
        self._vpn_routes = []

        self.views = {}
        self.loaded_profiles = {}
        self.tab_buttons = {}
        self.tab_unread_counts = {}
        self.current_tab_id = None
        self.current_messenger = None
        self.current_profile = None
        self.last_notified_tab_id = None
        self.profile_view_settings = {}
        self._renderer_crash_times = {}

        self.desktop_view_mode = True
        self.browser_zoom = 1.0

        native_ui.build_native_ui(self)

        # Восстанавливаем состояние маршрутов обхода VPN после перезапуска.
        marker = self.vpn_manager.load_marker()
        if marker:
            boot_time = self.vpn_manager.system_boot_time()
            try:
                created_at = float(marker.get("created_at") or 0)
            except (TypeError, ValueError):
                created_at = 0
            if boot_time and created_at and created_at < boot_time - 5:
                # Маршруты не переживают перезагрузку.
                self.vpn_manager.clear_marker()
            else:
                restored_routes = self.vpn_manager._marker_networks(marker)
                if not restored_routes:
                    self.vpn_manager.clear_marker()
                elif marker.get("applied", True) is False:
                    # В прошлый раз маршруты не применились (например, отменили UAC).
                    # Оставляем предупреждение, чтобы их можно было вычистить.
                    self._vpn_routes = restored_routes
                    self._set_vpn_status(
                        "⚠ Обход VPN: маршруты не применены", "#f59e0b"
                    )
                elif not self.vpn_manager.routes_active(marker):
                    # Маршруты пропали (сменилась сеть, VPN, ручное удаление).
                    self._vpn_routes = restored_routes
                    self._set_vpn_status(
                        "⚠ Обход VPN: маршруты не найдены", "#f59e0b"
                    )
                else:
                    current_gateway = None
                    try:
                        current_gateway, _, _ = self.vpn_manager.detect_gateway()
                    except Exception:
                        pass
                    marker_gateway = str(marker.get("gateway") or "")
                    if current_gateway and marker_gateway and current_gateway != marker_gateway:
                        self._vpn_routes = restored_routes
                        self._set_vpn_status(
                            "⚠ Обход VPN: сеть изменилась", "#f59e0b"
                        )
                    else:
                        self._vpn_routes = restored_routes
                        self.vpn_bypass_active = True
                        self.vpn_checkbox.blockSignals(True)
                        self.vpn_checkbox.setChecked(True)
                        self.vpn_checkbox.blockSignals(False)
                        self._set_vpn_status(
                            "🛡 Обход VPN: включён (прошлый запуск)", "#22c55e"
                        )

        self.app_icon = app_icon
        self.setWindowIcon(self.app_icon)

        # Настройка иконки в системном трее
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray_icon = QSystemTrayIcon(self)
            self.tray_icon.setIcon(self.app_icon)
            
            tray_menu = QMenu()
            restore_action = QAction("Развернуть", self)
            restore_action.triggered.connect(self.show_window)
            quit_action = QAction("Выход", self)
            quit_action.triggered.connect(self.quit_app)
            
            tray_menu.addAction(restore_action)
            tray_menu.addSeparator()
            diagnostics_action = QAction("Собрать диагностику…", self)
            diagnostics_action.triggered.connect(
                lambda *_: self.collect_diagnostics()
            )
            tray_menu.addAction(diagnostics_action)
            tray_menu.addSeparator()
            tray_menu.addAction(quit_action)
            
            self.tray_icon.setContextMenu(tray_menu)
            self.tray_icon.activated.connect(self.on_tray_activated)
            self.tray_icon.messageClicked.connect(self.on_notification_clicked)
            self.tray_icon.show()

        self.update_profile_list()

        if IS_LINUX:
            # Breeze иногда подменяет палитру QMenuBar на светлую после
            # инициализации QtWebEngine. Возвращаем наследование палитры окна.
            self.menuBar().setPalette(QPalette())
            vpn_widget = getattr(self, "_vpn_status_widget", None)
            if vpn_widget is not None:
                vpn_widget.setPalette(QPalette())

        # --- Автообновление -------------------------------------------------
        self._update_busy = False
        self._update_downloading = False
        self._update_info = None
        self._update_temp_dir = None
        self._update_cancel_event = None
        self._update_progress_dialog = None
        self._update_check_queue = queue.Queue()
        self._update_download_queue = queue.Queue()
        self._update_progress_queue = queue.Queue()
        self._update_poll_timer = QTimer(self)
        self._update_poll_timer.timeout.connect(self._poll_update_check)
        self._update_download_timer = QTimer(self)
        self._update_download_timer.timeout.connect(self._poll_update_download)
        QTimer.singleShot(12000, self._auto_check_updates)
        self._update_daily_timer = QTimer(self)
        self._update_daily_timer.timeout.connect(self._auto_check_updates)
        self._update_daily_timer.start(24 * 60 * 60 * 1000)

    # --- Автозагрузка при входе в систему ----------------------------------
    def is_autostart_enabled(self) -> bool:
        try:
            return autostart.is_enabled(self.app_dir)
        except Exception as exc:  # noqa: BLE001
            log_line(f"Autostart: state check failed: {exc}")
            return False

    def set_autostart(self, enabled: bool) -> bool:
        enabled = bool(enabled)
        try:
            autostart.set_enabled(enabled, self.app_dir)
        except Exception as exc:  # noqa: BLE001
            action_word = "включить" if enabled else "выключить"
            log_line(f"Autostart: failed to {'enable' if enabled else 'disable'}: {exc}")
            QMessageBox.warning(
                self, "Автозагрузка",
                f"Не удалось {action_word} автозагрузку.\n{exc}"
            )
            native_ui.update_autostart_action(self)
            return False
        log_line(f"Autostart: {'enabled' if enabled else 'disabled'}")
        native_ui.update_autostart_action(self)
        return True

    # --- Автообновление из GitHub Releases ---------------------------------
    def _update_setting_bool(self, key: str, default: bool) -> bool:
        value = app_settings().value(key, default)
        if isinstance(value, bool):
            return value
        return str(value).strip().lower() in ("1", "true", "yes", "on", "да")

    def _auto_check_updates(self):
        if self._update_busy or self._update_downloading:
            return
        if not self._update_setting_bool("updates/auto_check", True):
            return
        self.check_updates(manual=False)

    def check_updates(self, manual: bool = False):
        if self._update_busy or self._update_downloading:
            if manual:
                QMessageBox.information(
                    self, "Обновление",
                    "Проверка или загрузка обновления уже выполняется."
                )
            return
        if not manual and not self._update_setting_bool("updates/auto_check", True):
            return
        self._update_busy = True
        configured_repo = str(
            app_settings().value("updates/repo", "") or ""
        ).strip()
        if manual:
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        threading.Thread(
            target=self._update_check_worker,
            args=(manual, configured_repo),
            daemon=True,
        ).start()
        self._update_poll_timer.start(150)

    def _update_check_worker(self, manual: bool, repo: str = ""):
        try:
            info = updater.check_for_update(
                self.app_dir, repo=repo or None
            )
        except Exception as exc:  # noqa: BLE001
            self._update_check_queue.put(("error", manual, str(exc)))
        else:
            self._update_check_queue.put(("ok", manual, info))

    def _poll_update_check(self):
        try:
            kind, manual, payload = self._update_check_queue.get_nowait()
        except queue.Empty:
            return
        self._update_poll_timer.stop()
        self._update_busy = False
        if manual:
            QApplication.restoreOverrideCursor()
        if kind == "error":
            log_line(f"Updates: check failed: {payload}")
            if manual:
                hint = ""
                if "нет соединения" in payload.lower():
                    hint = "\n\nПроверьте подключение к интернету."
                QMessageBox.warning(
                    self, "Обновление",
                    f"Не удалось проверить обновления.\n{payload}{hint}"
                )
            return
        info = payload
        if info is None:
            current = updater.read_version(self.app_dir)
            if manual:
                QMessageBox.information(
                    self, "Обновление",
                    f"Установлена последняя версия Chat Hub {current}."
                )
            else:
                log_line(f"Updates: latest version {current}")
            return
        skipped = str(app_settings().value("updates/skipped_version", "") or "")
        if not manual and skipped == info.version:
            return
        self._prompt_update(info, manual)

    def _prompt_update(self, info, manual: bool):
        current = updater.read_version(self.app_dir)
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Information)
        box.setWindowTitle("Доступно обновление")
        box.setText(f"Доступна версия Chat Hub {info.version}.")
        box.setInformativeText(
            f"Установлена версия {current}.\n"
            "Скачать и установить обновление сейчас?"
        )
        if info.notes:
            box.setDetailedText(info.notes)
        update_btn = box.addButton("Обновить", QMessageBox.ButtonRole.AcceptRole)
        box.addButton("Позже", QMessageBox.ButtonRole.RejectRole)
        skip_btn = box.addButton(
            "Пропустить версию", QMessageBox.ButtonRole.DestructiveRole
        )
        box.setDefaultButton(update_btn)
        box.exec()
        clicked = box.clickedButton()
        if clicked is skip_btn:
            settings = app_settings()
            settings.setValue("updates/skipped_version", info.version)
            settings.sync()
            log_line(f"Updates: skipped {info.version}")
        elif clicked is update_btn:
            self._start_update_download(info)

    def _start_update_download(self, info):
        if self._update_downloading:
            return
        self._update_downloading = True
        self._update_info = info
        self._update_temp_dir = updater.make_temp_dir()
        self._update_cancel_event = threading.Event()

        dialog = QProgressDialog("Загрузка обновления…", "Отмена", 0, 100, self)
        dialog.setWindowTitle("Обновление Chat Hub")
        dialog.setWindowModality(Qt.WindowModality.WindowModal)
        dialog.setMinimumDuration(0)
        dialog.setAutoClose(False)
        dialog.setAutoReset(False)
        dialog.setValue(0)
        dialog.canceled.connect(self._cancel_update_download)
        dialog.show()
        self._update_progress_dialog = dialog

        threading.Thread(
            target=self._update_download_worker,
            args=(info, self._update_temp_dir, self._update_cancel_event),
            daemon=True,
        ).start()
        self._update_download_timer.start(100)

    def _cancel_update_download(self):
        if self._update_cancel_event is not None:
            self._update_cancel_event.set()
        if self._update_progress_dialog is not None:
            self._update_progress_dialog.setLabelText("Отмена загрузки…")

    def _update_download_worker(self, info, temp_dir, cancel_event):
        def progress(done, total):
            self._update_progress_queue.put((done, total))
        try:
            path = updater.download_asset(
                info, temp_dir, progress=progress, cancel_event=cancel_event
            )
        except updater.UpdateCancelled as exc:
            self._update_download_queue.put(("cancel", str(exc)))
        except Exception as exc:  # noqa: BLE001
            self._update_download_queue.put(("error", str(exc)))
        else:
            self._update_download_queue.put(("ok", str(path)))

    def _poll_update_download(self):
        dialog = self._update_progress_dialog
        while True:
            try:
                done, total = self._update_progress_queue.get_nowait()
            except queue.Empty:
                break
            if dialog is not None:
                if total > 0:
                    dialog.setRange(0, 100)
                    dialog.setValue(min(100, int(done * 100 / total)))
                    dialog.setLabelText(
                        f"Загрузка обновления… {done / 1048576:.1f} / "
                        f"{total / 1048576:.1f} МБ"
                    )
                else:
                    dialog.setRange(0, 0)
                    dialog.setLabelText(
                        f"Загрузка обновления… {done / 1048576:.1f} МБ"
                    )
        try:
            kind, payload = self._update_download_queue.get_nowait()
        except queue.Empty:
            return
        self._update_download_timer.stop()
        if dialog is not None:
            dialog.close()
            self._update_progress_dialog = None
        self._update_downloading = False
        if kind == "cancel":
            updater.cleanup_temp_dir(self._update_temp_dir)
            self._update_temp_dir = None
            log_line("Updates: download cancelled")
            return
        if kind == "error":
            updater.cleanup_temp_dir(self._update_temp_dir)
            self._update_temp_dir = None
            log_line(f"Updates: download failed: {payload}")
            QMessageBox.warning(
                self, "Обновление",
                f"Не удалось скачать обновление.\n{payload}"
            )
            return
        asset_path = Path(payload)
        log_line(f"Updates: downloaded {asset_path}")
        self._apply_update(self._update_info, asset_path, self._update_temp_dir)

    def _apply_update(self, info, asset_path: Path, temp_dir: Path):
        QMessageBox.information(
            self, "Обновление",
            f"Обновление {info.version} скачано.\n"
            "Chat Hub сейчас закроется, установит обновление и запустится снова."
        )
        if not self._launch_update_helper(info, asset_path, temp_dir):
            QMessageBox.warning(
                self, "Обновление",
                "Не удалось запустить установку обновления. "
                "Файл сохранён: " + str(asset_path)
            )
            log_line("Updates: failed to start helper")
            return
        log_line(f"Updates: applying {info.version}")
        self.quit_app()

    def _launch_update_helper(self, info, asset_path: Path, temp_dir: Path) -> bool:
        try:
            if sys.platform.startswith("linux"):
                return self._launch_update_helper_linux(asset_path, temp_dir)
            if sys.platform == "win32":
                return self._launch_update_helper_windows(asset_path, temp_dir)
            if sys.platform == "darwin":
                return self._launch_update_helper_macos(asset_path, temp_dir)
        except Exception as exc:  # noqa: BLE001
            log_line(f"Updates: helper error: {exc}")
        return False

    def _launch_update_helper_linux(self, asset_path: Path, temp_dir: Path) -> bool:
        app_dir = os.path.abspath(self.app_dir)
        portable = os.path.exists(os.path.join(app_dir, ".portable"))
        cmd = ["bash", str(asset_path), "--auto", "--dir", app_dir, "--no-run"]
        if portable:
            cmd.append("--portable")
        cmd_line = " ".join(shlex.quote(part) for part in cmd)
        script = temp_dir / "apply_update.sh"
        log = os.path.join(app_dir, "update.log")
        script.write_text(
            "#!/bin/bash\n"
            f"while kill -0 {os.getpid()} 2>/dev/null; do sleep 1; done\n"
            f"{cmd_line} >> {shlex.quote(log)} 2>&1\n"
            f"rm -rf {shlex.quote(str(temp_dir))}\n"
            f"exec {shlex.quote(os.path.join(app_dir, 'run_linux.sh'))}\n",
            encoding="utf-8",
        )
        script.chmod(0o700)
        subprocess.Popen(
            ["/bin/bash", str(script)],
            start_new_session=True,
            close_fds=True,
        )
        return True

    def _launch_update_helper_windows(self, asset_path: Path, temp_dir: Path) -> bool:
        app_dir = os.path.abspath(self.app_dir)
        portable = os.path.exists(os.path.join(app_dir, ".portable"))
        log = os.path.join(app_dir, "update.log")
        script = temp_dir / "apply_update.bat"
        # Сам bat-файл должен оставаться ASCII: cmd.exe читает его в OEM-кодировке
        # и ломает кириллицу в путях. Пути передаём через переменные окружения
        # (они в Windows хранятся в Unicode).
        portable_arg = " --portable" if portable else ""
        script.write_text(
            "@echo off\r\n"
            f'powershell -NoProfile -Command "Wait-Process -Id {os.getpid()} '
            '-Timeout 60 -ErrorAction SilentlyContinue" >nul 2>&1\r\n'
            '"%CHATHUB_UPDATE_ASSET%" --auto --dir "%CHATHUB_UPDATE_DIR%" '
            f'--no-run{portable_arg} >> "%CHATHUB_UPDATE_LOG%" 2>&1\r\n'
            'if exist "%CHATHUB_UPDATE_DIR%\\ChatHub.exe" (\r\n'
            '  start "" "%CHATHUB_UPDATE_DIR%\\ChatHub.exe"\r\n'
            ') else (\r\n'
            '  start "" "%CHATHUB_UPDATE_DIR%\\runtime\\pythonw.exe" '
            '"%CHATHUB_UPDATE_DIR%\\app.py"\r\n'
            ')\r\n',
            encoding="ascii",
        )
        env = os.environ.copy()
        env["CHATHUB_UPDATE_ASSET"] = str(asset_path)
        env["CHATHUB_UPDATE_DIR"] = app_dir
        env["CHATHUB_UPDATE_LOG"] = log
        creationflags = 0
        for flag in ("DETACHED_PROCESS", "CREATE_NEW_PROCESS_GROUP"):
            creationflags |= getattr(subprocess, flag, 0)
        subprocess.Popen(
            ["cmd", "/c", str(script)],
            creationflags=creationflags,
            close_fds=True,
            env=env,
        )
        return True

    def _launch_update_helper_macos(self, asset_path: Path, temp_dir: Path) -> bool:
        if not getattr(sys, "frozen", False):
            return False
        exe = Path(os.path.realpath(sys.executable))
        bundle = None
        for parent in exe.parents:
            if parent.suffix == ".app":
                bundle = str(parent)
                break
        if not bundle:
            return False
        script = temp_dir / "apply_update.sh"
        script.write_text(
            "#!/bin/bash\n"
            'LOG="$HOME/Library/Logs/ChatHub/update.log"\n'
            'mkdir -p "$HOME/Library/Logs/ChatHub" 2>/dev/null || true\n'
            '( : >> "$LOG" ) 2>/dev/null || LOG=/dev/null\n'
            'echo "=== Chat Hub update $(date) ===" >> "$LOG"\n'
            f"while kill -0 {os.getpid()} 2>/dev/null; do sleep 1; done\n"
            f"DEST={shlex.quote(bundle)}\n"
            f"ASSET={shlex.quote(str(asset_path))}\n"
            'MNT=$(mktemp -d /tmp/chathub-update-mnt.XXXXXX) || { '
            'echo "mktemp failed" >> "$LOG"; open "$DEST"; exit 1; }\n'
            'cleanup() { hdiutil detach "$MNT" >/dev/null 2>&1 || true; '
            'rmdir "$MNT" >/dev/null 2>&1 || true; }\n'
            'trap cleanup EXIT\n'
            'if ! hdiutil attach -nobrowse -readonly -mountpoint "$MNT" '
            '"$ASSET" >> "$LOG" 2>&1; then\n'
            '  echo "hdiutil attach failed" >> "$LOG"\n'
            '  open "$DEST"\n'
            '  exit 1\n'
            'fi\n'
            'SRC="$MNT/Chat Hub.app"\n'
            'if [ ! -d "$SRC" ]; then\n'
            '  echo "Chat Hub.app not found in DMG" >> "$LOG"\n'
            '  open "$DEST"\n'
            '  exit 1\n'
            'fi\n'
            'OLD="$DEST.old.$$"\n'
            'if ! mv "$DEST" "$OLD"; then\n'
            '  echo "mv to backup failed" >> "$LOG"\n'
            '  open "$DEST"\n'
            '  exit 1\n'
            'fi\n'
            'if ditto "$SRC" "$DEST" >> "$LOG" 2>&1; then\n'
            '  xattr -cr "$DEST" >/dev/null 2>&1 || true\n'
            '  chmod -R u+w "$OLD" >/dev/null 2>&1 || true\n'
            '  rm -rf "$OLD" >/dev/null 2>&1 || echo "warning: cannot remove $OLD" >> "$LOG"\n'
            '  echo "update applied" >> "$LOG"\n'
            '  open "$DEST"\n'
            'else\n'
            '  echo "ditto failed, restoring old bundle" >> "$LOG"\n'
            '  chmod -R u+w "$DEST" >/dev/null 2>&1 || true\n'
            '  rm -rf "$DEST" >/dev/null 2>&1 || true\n'
            '  if mv "$OLD" "$DEST" 2>> "$LOG"; then\n'
            '    echo "old bundle restored" >> "$LOG"\n'
            '  else\n'
            '    echo "restore failed; old bundle kept at $OLD" >> "$LOG"\n'
            '    DEST="$OLD"\n'
            '  fi\n'
            '  open "$DEST"\n'
            '  exit 1\n'
            'fi\n',
            encoding="utf-8",
        )
        script.chmod(0o700)
        subprocess.Popen(
            ["/bin/bash", str(script)],
            start_new_session=True,
            close_fds=True,
        )
        return True

    def sync_window_active_state(self, is_active: bool):
        """Информирует каждую веб-страницу, активна ли именно её вкладка.

        Раньше все невидимые вкладки получали visible/focused, пока окно активно.
        Из-за этого фоновые мессенджеры могли считать сообщения прочитанными.
        """
        for tab_id, view in list(self.views.items()):
            view_active = bool(is_active and self.current_tab_id == tab_id)
            js_val = "true" if view_active else "false"
            try:
                view.page().runJavaScript(f"""
                    if (window.__CHATHUB_SET_ACTIVE) {{
                        window.__CHATHUB_SET_ACTIVE({js_val});
                    }}
                """)
            except Exception:
                pass

    def changeEvent(self, event):
        """Отслеживает сворачивание окна (минимизацию) и потерю активности."""
        super().changeEvent(event)
        if event.type() in (QEvent.Type.WindowStateChange, QEvent.Type.ActivationChange):
            is_active = self.isVisible() and not self.isMinimized() and self.isActiveWindow()
            self.sync_window_active_state(is_active)

    def showEvent(self, event):
        """После показа окна сообщаем вкладкам, какая из них действительно видима."""
        super().showEvent(event)
        QTimer.singleShot(0, self._sync_active_state_after_show)

    def _sync_active_state_after_show(self):
        self.sync_window_active_state(
            self.isVisible() and not self.isMinimized() and self.isActiveWindow()
        )

    def _update_privacy_script_media_state(self, checked):
        """Обновляет начальный флаг медиа для новых документов и iframe."""
        js_value = "true" if checked else "false"
        for profile in self.loaded_profiles.values():
            try:
                scripts = profile.scripts()
                found = scripts.find("privacy_and_notifications_shield")
            except Exception:
                continue
            for old_script in found:
                source = old_script.sourceCode()
                new_source = re.sub(
                    r"window\.__CHATHUB_MEDIA_ALLOWED\s*=\s*(?:true|false);",
                    f"window.__CHATHUB_MEDIA_ALLOWED = {js_value};",
                    source,
                    count=1,
                )
                if new_source == source:
                    continue
                updated = QWebEngineScript()
                updated.setName(old_script.name())
                updated.setInjectionPoint(old_script.injectionPoint())
                updated.setWorldId(old_script.worldId())
                updated.setRunsOnSubFrames(old_script.runsOnSubFrames())
                updated.setSourceUrl(old_script.sourceUrl())
                updated.setSourceCode(new_source)
                try:
                    scripts.remove(old_script)
                    scripts.insert(updated)
                except Exception:
                    pass

    def on_media_toggled(self, checked):
        """Динамически включает или блокирует доступ к микрофону и камере при нажатии на чекбокс."""
        log_line(f"ChatHub media toggle -> {'on' if checked else 'off'}")
        js_flag = "true" if checked else "false"
        self._update_privacy_script_media_state(checked)

        media_features = (
            QWebEnginePage.Feature.MediaAudioCapture,
            QWebEnginePage.Feature.MediaVideoCapture,
            QWebEnginePage.Feature.MediaAudioVideoCapture,
            QWebEnginePage.Feature.DesktopVideoCapture,
            QWebEnginePage.Feature.DesktopAudioVideoCapture
        )

        pages = []
        for view in list(self.views.values()):
            try:
                pages.append(view.page())
            except RuntimeError:
                pass
            for popup in list(getattr(view, "_popup_views", [])):
                try:
                    pages.append(popup.page())
                except RuntimeError:
                    pass

        for page in pages:
            url = page.url()
            # Обновляем JS-флаг во всех кадрах и уведомляем сайт об изменении
            # списка устройств. Для iframe флаг передаётся через postMessage.
            page.runJavaScript(f"""
                if (window.__CHATHUB_SET_MEDIA_ALLOWED) {{
                    window.__CHATHUB_SET_MEDIA_ALLOWED({js_flag});
                }} else {{
                    window.__CHATHUB_MEDIA_ALLOWED = {js_flag};
                }}
                if ({js_flag} && window.__CHATHUB_UNLOCK_AUDIO_DEVICES) {{
                    window.__CHATHUB_UNLOCK_AUDIO_DEVICES();
                }}
            """)
            if not url.isEmpty():
                origin = QUrl(f"{url.scheme()}://{url.host()}/")
                policy = (QWebEnginePage.PermissionPolicy.PermissionGrantedByUser 
                          if checked else QWebEnginePage.PermissionPolicy.PermissionDeniedByUser)
                for feat in media_features:
                    page.setFeaturePermission(url, feat, policy)
                    page.setFeaturePermission(origin, feat, policy)

            # Если чекбокс снят — останавливаем все активные потоки микрофона и камеры
            if not checked:
                page.runJavaScript("""
                    if (window.__CHATHUB_ACTIVE_STREAMS) {
                        window.__CHATHUB_ACTIVE_STREAMS.forEach(s => {
                            try { s.getTracks().forEach(t => t.stop()); } catch(e) {}
                        });
                        window.__CHATHUB_ACTIVE_STREAMS = [];
                    }
                    if (navigator.mediaDevices && navigator.mediaDevices.dispatchEvent) {
                        try { navigator.mediaDevices.dispatchEvent(new Event('devicechange')); } catch(e) {}
                    }
                """)

    @staticmethod
    def _routes_word(count):
        if count % 10 == 1 and count % 100 != 11:
            return "маршрут"
        if count % 10 in (2, 3, 4) and count % 100 not in (12, 13, 14):
            return "маршрута"
        return "маршрутов"

    def _set_vpn_status(self, text, color):
        native_ui.set_vpn_status(self, text, color)

    def _set_vpn_checkbox(self, checked):
        self.vpn_checkbox.blockSignals(True)
        self.vpn_checkbox.setChecked(bool(checked))
        self.vpn_checkbox.blockSignals(False)

    def on_vpn_bypass_toggled(self, checked):
        if self._vpn_busy:
            return
        self.set_vpn_bypass(bool(checked))

    def set_vpn_bypass(self, enable, silent=False):
        """Включает или выключает маршруты в обход TUN/VPN."""
        if self._vpn_busy:
            return

        self._vpn_busy = True
        self.vpn_checkbox.setEnabled(False)
        self._set_vpn_status("⏳ Настройка маршрутов…", "#f59e0b")
        if hasattr(self, "status_left"):
            self.status_left.setText("Настройка маршрутов обхода VPN…")
        QApplication.processEvents()

        try:
            if enable:
                routes, gateway, dev = self.vpn_manager.enable()
                self._vpn_routes = routes
                self.vpn_bypass_active = True
                self._set_vpn_checkbox(True)
                self._set_vpn_status("🛡 Обход VPN: включён", "#22c55e")
                if hasattr(self, "status_left"):
                    self.status_left.setText(
                        f"Обход VPN включён: {len(routes)} "
                        f"{self._routes_word(len(routes))} через {gateway}"
                    )
                if not silent and hasattr(self, "tray_icon"):
                    self.tray_icon.showMessage(
                        "Chat Hub",
                        "Маршруты обхода VPN включены. Трафик Яндекс Телемоста, MAX и VK идёт напрямую.",
                        self.app_icon,
                        4000,
                    )
            else:
                ok, message = self.vpn_manager.disable(self._vpn_routes or None)
                if not ok:
                    raise RuntimeError(message)
                self.vpn_bypass_active = False
                self._vpn_routes = []
                self._set_vpn_checkbox(False)
                self._set_vpn_status("🛡 Обход VPN: выкл", "#94a3b8")
                if hasattr(self, "status_left"):
                    self.status_left.setText("Маршруты обхода VPN удалены")
                if not silent and hasattr(self, "tray_icon"):
                    self.tray_icon.showMessage(
                        "Chat Hub",
                        "Маршруты обхода VPN отключены.",
                        self.app_icon,
                        3000,
                    )
        except Exception as exc:
            self._set_vpn_checkbox(self.vpn_bypass_active)
            self._set_vpn_status("⚠ Обход VPN: ошибка", "#ef4444")
            if hasattr(self, "status_left"):
                self.status_left.setText("Не удалось настроить маршруты обхода VPN")
            if not silent:
                QMessageBox.warning(self, "Обход VPN", str(exc))
        finally:
            self._vpn_busy = False
            self.vpn_checkbox.setEnabled(True)

    def send_system_notification(self, title, body, tab_id=None, dedupe=True):
        """Универсальная отправка системного уведомления для Windows и Linux (KDE Plasma / GNOME)."""
        if hasattr(self, 'notif_checkbox') and not self.notif_checkbox.isChecked():
            return

        if tab_id:
            self.last_notified_tab_id = tab_id
            if dedupe:
                now = time.monotonic()
                # Одно и то же событие приходит сразу из JS-перехвата, нативного
                # presenter и BADGE-сканера — показываем уведомление только один раз.
                if now - self._last_notification_at.get(tab_id, 0.0) < 3.0:
                    return
                key = (tab_id, body)
                if now - self._recent_notifications.get(key, 0.0) < 5.0:
                    return
                self._last_notification_at[tab_id] = now
                self._recent_notifications[key] = now
                if len(self._recent_notifications) > 200:
                    cutoff = now - 10.0
                    self._recent_notifications = {
                        k: v for k, v in self._recent_notifications.items() if v >= cutoff
                    }
            
        if hasattr(self, 'tray_icon') and self.tray_icon.isVisible():
            self.tray_icon.showMessage(
                title,
                body,
                self.app_icon,
                5000
            )
            
        # Если окно свернуто или неактивно, подсвечиваем иконку на панели задач Windows/Linux
        if self.isMinimized() or not self.isActiveWindow() or not self.isVisible():
            QApplication.alert(self, 0)

    def on_notification_clicked(self):
        """При клике по всплывающему уведомлению разворачиваем окно и переключаемся на нужный чат."""
        self.show_window()
        if self.last_notified_tab_id and self.last_notified_tab_id in self.tab_buttons:
            self.tab_buttons[self.last_notified_tab_id].setChecked(True)
            self.switch_tab(*self.last_notified_tab_id.split('_', 1))

    def _pending_delete_file(self):
        return os.path.join(self.base_data_path, ".pending_delete")

    def cleanup_pending_deletions(self):
        """Удаляет папки профилей, отложенные в прошлом сеансе."""
        path = self._pending_delete_file()
        if not os.path.exists(path):
            return

        try:
            with open(path, "r", encoding="utf-8") as f:
                names = [line.strip() for line in f if line.strip()]
        except OSError:
            names = []

        remaining = set()
        for name in names:
            # Не позволяем выйти за пределы UserData
            if os.path.basename(name) != name or name in ("", ".", ".."):
                continue
            target = os.path.join(self.base_data_path, name)
            try:
                if os.path.isdir(target):
                    shutil.rmtree(target)
            except OSError:
                remaining.add(name)

        self._pending_deletions = remaining
        self.save_pending_deletions()

    def save_pending_deletions(self):
        path = self._pending_delete_file()
        try:
            if self._pending_deletions:
                with open(path, "w", encoding="utf-8") as f:
                    f.write("\n".join(sorted(self._pending_deletions)))
            elif os.path.exists(path):
                os.remove(path)
        except OSError:
            pass

    def update_profile_list(self, tab_to_select=None):
        native_ui.reset_tabs(self)

        try:
            entries = os.listdir(self.base_data_path)
        except OSError:
            entries = []

        profiles = sorted([
            d for d in entries
            if d not in self._pending_deletions
            and os.path.isdir(os.path.join(self.base_data_path, d))
        ])
        
        if not profiles:
            default_path = os.path.join(self.base_data_path, "Main")
            os.makedirs(default_path)
            with open(os.path.join(default_path, "services.txt"), "w", encoding="utf-8") as f:
                f.write("yandex")
            profiles = ["Main"]
            
        first_tab_id = None
        
        for profile in profiles:
            services_file = os.path.join(self.base_data_path, profile, "services.txt")
            services = []
            if os.path.exists(services_file):
                try:
                    with open(services_file, "r", encoding="utf-8") as f:
                        content = f.read().strip()
                except OSError:
                    content = ""
                if content:
                    services = [s.strip() for s in content.split(",") if s.strip()]
                        
            if not first_tab_id and services:
                first_tab_id = f"{services[0]}_{profile}"
            
            if "yandex" in services:
                tab_id = f"yandex_{profile}"
                self.create_tab_button(tab_id, f"🎥 Телемост ({profile})", profile, "yandex", "Яндекс Телемост")
                self.load_tab_if_needed("yandex", profile, tab_id)
                
            if "max" in services:
                tab_id = f"max_{profile}"
                self.create_tab_button(tab_id, f"💬 MAX ({profile})", profile, "max", "MAX Chat")
                self.load_tab_if_needed("max", profile, tab_id)
            
        # Фоновая прогрузка всех вкладок для обхода спящего режима Chromium
        # list() защищает от изменения словаря во время processEvents()
        for view in list(self.views.values()):
            self.stacked_widget.setCurrentWidget(view)
            QApplication.processEvents()
            
        if not tab_to_select:
            tab_to_select = first_tab_id
            
        if tab_to_select and tab_to_select in self.tab_buttons:
            self.tab_buttons[tab_to_select].setChecked(True)
            self.current_tab_id = None  # Сброс для гарантированного срабатывания switch_tab
            self.switch_tab(*tab_to_select.split('_', 1))
        else:
            self.current_tab_id = None
            self.stacked_widget.setCurrentWidget(self.empty_page)
            if hasattr(self, "status_left"):
                self.status_left.setText("Нет профилей — добавьте первый профиль")

    def create_tab_button(self, tab_id, text, profile, messenger, messenger_name):
        return native_ui.add_tab(
            self, tab_id, text, profile, messenger, messenger_name
        )

    def load_tab_if_needed(self, messenger, profile_name, tab_id):
        if tab_id in self.views:
            return

        if profile_name not in self.loaded_profiles:
            profile_path = os.path.join(self.base_data_path, profile_name)
            qprofile = QWebEngineProfile(f"Profile_{profile_name}", self)
            
            # Настройки безопасности движка и включение медиа-потоков для звонков
            settings = qprofile.settings()
            # Разрешаем запись в буфер обмена (для кнопки "Скопировать текст"), но чтение буфера блокируем в JS ниже
            settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptCanAccessClipboard, True)
            settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, False)
            settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, False)
            settings.setAttribute(QWebEngineSettings.WebAttribute.WebGLEnabled, False)
            settings.setAttribute(QWebEngineSettings.WebAttribute.Accelerated2dCanvasEnabled, False)
            settings.setAttribute(QWebEngineSettings.WebAttribute.PlaybackRequiresUserGesture, False)
            settings.setAttribute(QWebEngineSettings.WebAttribute.ScreenCaptureEnabled, True)
            settings.setAttribute(QWebEngineSettings.WebAttribute.WebRTCPublicInterfacesOnly, True)

            media_init_state = "true" if (hasattr(self, 'media_checkbox') and self.media_checkbox.isChecked()) else "false"

            # 1. Скрипт глубокой изоляции ПК + Управление активностью/прочитанностью + Контроль медиа
            script = QWebEngineScript()
            script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation)
            script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
            script.setName("privacy_and_notifications_shield")
            script.setSourceCode(f"""
                window.__CHATHUB_MEDIA_ALLOWED = {media_init_state};
                window.__CHATHUB_ACTIVE_STREAMS = [];
                window.__CHATHUB_AUDIO_UNLOCKED = false;
                window.__CHATHUB_WINDOW_ACTIVE = true;

                // Распространение состояния медиадоступа на вложенные iframe
                // (MAX использует кросс-доменный звонковый iframe).
                (function() {{
                    function broadcastMediaState(allowed) {{
                        var data = {{ __chathub_media_allowed: !!allowed }};
                        try {{
                            var frames = document.querySelectorAll('iframe');
                            for (var i = 0; i < frames.length; i++) {{
                                try {{ frames[i].contentWindow.postMessage(data, '*'); }} catch (e) {{}}
                            }}
                        }} catch (e) {{}}
                    }}

                    window.__CHATHUB_SET_MEDIA_ALLOWED = function(allowed) {{
                        window.__CHATHUB_MEDIA_ALLOWED = !!allowed;
                        broadcastMediaState(allowed);
                        if (allowed && window.__CHATHUB_UNLOCK_AUDIO_DEVICES) {{
                            try {{ window.__CHATHUB_UNLOCK_AUDIO_DEVICES(); }} catch (e) {{}}
                        }}
                        if (!allowed && window.__CHATHUB_ACTIVE_STREAMS) {{
                            try {{
                                window.__CHATHUB_ACTIVE_STREAMS.forEach(function(stream) {{
                                    try {{
                                        stream.getTracks().forEach(function(track) {{ track.stop(); }});
                                    }} catch (e) {{}}
                                }});
                                window.__CHATHUB_ACTIVE_STREAMS = [];
                            }} catch (e) {{}}
                        }}
                    }};

                    window.addEventListener('message', function(event) {{
                        if (event.source !== window.parent && event.source !== window.top) return;
                        var data = event.data;
                        if (!data || typeof data !== 'object'
                                || data.__chathub_media_allowed === undefined) return;
                        var allowed = !!data.__chathub_media_allowed;
                        window.__CHATHUB_MEDIA_ALLOWED = allowed;
                        broadcastMediaState(allowed);
                        if (allowed && window.__CHATHUB_UNLOCK_AUDIO_DEVICES) {{
                            try {{ window.__CHATHUB_UNLOCK_AUDIO_DEVICES(); }} catch (e) {{}}
                        }}
                    }});
                }})();

                // Защищаем буфер обмена: разрешаем копирование текста (writeText), но строго запрещаем скрытое чтение (readText / read)
                if (navigator.clipboard) {{
                    navigator.clipboard.readText = () => Promise.reject(new DOMException('Clipboard reading blocked by Privacy Shield', 'NotAllowedError'));
                    navigator.clipboard.read = () => Promise.reject(new DOMException('Clipboard reading blocked by Privacy Shield', 'NotAllowedError'));
                }}

                // Логируем window.open: видно, просит ли MAX открепить звонок в отдельное окно
                (function() {{
                    const origOpen = window.open;
                    if (typeof origOpen !== 'function') return;
                    window.open = function(url, name, features) {{
                        try {{
                            console.info('ChatHub window.open: ' + (url || '') +
                                ' | name=' + (name || '') +
                                ' | features=' + (features || ''));
                        }} catch (e) {{}}
                        return origOpen.apply(window, arguments);
                    }};
                }})();

                // Перехватываем HTML5 Web Notifications (Яндекс Телемост и MAX)
                (function() {{
                    const OrigNotification = window.Notification;
                    function CustomNotification(title, options) {{
                        options = options || {{}};
                        const body = options.body || '';
                        try {{
                            console.info('__CHATHUB_EVENT__:NOTIFY|' + (title || 'Новое сообщение') + '|' + body);
                        }} catch(e) {{}}
                        if (OrigNotification) {{
                            try {{ return new OrigNotification(title, options); }} catch(e) {{}}
                        }}
                        this.title = title;
                        this.body = body;
                        this.close = function() {{}};
                        this.addEventListener = function() {{}};
                    }}
                    CustomNotification.permission = 'granted';
                    CustomNotification.requestPermission = function(cb) {{
                        if (typeof cb === 'function') cb('granted');
                        return Promise.resolve('granted');
                    }};
                    window.Notification = CustomNotification;
                }})();

                // Сообщаем сайту статус разрешения микрофона, камеры и буфера обмена
                if (navigator.permissions && navigator.permissions.query) {{
                    const origQuery = navigator.permissions.query.bind(navigator.permissions);
                    navigator.permissions.query = async (desc) => {{
                        if (desc && (desc.name === 'microphone' || desc.name === 'camera' || desc.name === 'audio-capture' || desc.name === 'video-capture')) {{
                            const stateVal = window.__CHATHUB_MEDIA_ALLOWED ? 'granted' : 'denied';
                            return {{
                                state: stateVal,
                                status: stateVal,
                                onchange: null,
                                addEventListener: function() {{}},
                                removeEventListener: function() {{}}
                            }};
                        }}
                        if (desc && desc.name === 'clipboard-write') {{
                            return {{
                                state: 'granted',
                                status: 'granted',
                                onchange: null,
                                addEventListener: function() {{}},
                                removeEventListener: function() {{}}
                            }};
                        }}
                        if (desc && desc.name === 'clipboard-read') {{
                            return {{
                                state: 'denied',
                                status: 'denied',
                                onchange: null,
                                addEventListener: function() {{}},
                                removeEventListener: function() {{}}
                            }};
                        }}
                        return origQuery(desc);
                    }};
                }}

                // Разблокировка микрофонов по требованию
                if (navigator.mediaDevices) {{
                    const origGetUserMedia = navigator.mediaDevices.getUserMedia ? navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices) : null;
                    const origEnumerateDevices = navigator.mediaDevices.enumerateDevices ? navigator.mediaDevices.enumerateDevices.bind(navigator.mediaDevices) : null;

                    window.__CHATHUB_UNLOCK_AUDIO_DEVICES = async function() {{
                        if (!window.__CHATHUB_MEDIA_ALLOWED || !origGetUserMedia) return;
                        try {{
                            const tempStream = await origGetUserMedia({{ audio: true, video: false }});
                            tempStream.getTracks().forEach(t => t.stop());
                            window.__CHATHUB_AUDIO_UNLOCKED = true;
                            if (navigator.mediaDevices.dispatchEvent) {{
                                navigator.mediaDevices.dispatchEvent(new Event('devicechange'));
                            }}
                        }} catch (e) {{}}
                    }};

                    if (origEnumerateDevices) {{
                        navigator.mediaDevices.enumerateDevices = async function() {{
                            if (!window.__CHATHUB_MEDIA_ALLOWED) {{
                                return [];
                            }}
                            let devices = await origEnumerateDevices();
                            const hasLabeledAudio = devices.some(d => d.kind === 'audioinput' && d.label && d.label.trim() !== '');
                            if (!hasLabeledAudio && !window.__CHATHUB_AUDIO_UNLOCKED && origGetUserMedia) {{
                                window.__CHATHUB_AUDIO_UNLOCKED = true;
                                try {{
                                    const s = await origGetUserMedia({{ audio: true, video: false }});
                                    s.getTracks().forEach(t => t.stop());
                                    devices = await origEnumerateDevices();
                                }} catch (e) {{}}
                            }}
                            return devices;
                        }};
                    }}

                    if (origGetUserMedia) {{
                        navigator.mediaDevices.getUserMedia = async function(constraints) {{
                            if (!window.__CHATHUB_MEDIA_ALLOWED) {{
                                console.warn('ChatHub: media blocked by toggle');
                                throw new DOMException('Media access blocked by ChatHub checkbox', 'NotAllowedError');
                            }}
                            try {{
                                const stream = await origGetUserMedia(constraints);
                                window.__CHATHUB_ACTIVE_STREAMS.push(stream);
                                if (constraints && constraints.audio) {{
                                    window.__CHATHUB_AUDIO_UNLOCKED = true;
                                }}
                                return stream;
                            }} catch (err) {{
                                console.warn('ChatHub getUserMedia failed: ' + err.name + ' ' + err.message);
                                if (constraints && (
                                        err.name === 'OverconstrainedError' ||
                                        err.name === 'NotFoundError' ||
                                        (constraints.audio && typeof constraints.audio === 'object') ||
                                        (constraints.video && typeof constraints.video === 'object'))) {{
                                    // Устройство могло быть скрыто/изменено защитой.
                                    // Пробуем те же типы потоков с настройками по умолчанию.
                                    const fallbackConstraints = Object.assign({{}}, constraints);
                                    if (constraints.audio) fallbackConstraints.audio = true;
                                    if (constraints.video) fallbackConstraints.video = true;
                                    try {{
                                        const stream = await origGetUserMedia(fallbackConstraints);
                                        window.__CHATHUB_ACTIVE_STREAMS.push(stream);
                                        return stream;
                                    }} catch (fallbackError) {{
                                        console.warn('ChatHub getUserMedia fallback failed: ' +
                                                     fallbackError.name + ' ' + fallbackError.message);
                                    }}
                                }}
                                throw err;
                            }}
                        }};
                    }}
                }}

                // ВАЖНО: Управление видимостью и фокусом для того, чтобы мессенджер не помечал сообщения
                // прочитанными, когда приложение свернуто или не активно, позволяя пушам уходить на телефон!
                Object.defineProperty(document, 'visibilityState', {{
                    get: () => (window.__CHATHUB_WINDOW_ACTIVE ? 'visible' : 'hidden'),
                    configurable: true
                }});
                Object.defineProperty(document, 'hidden', {{
                    get: () => !window.__CHATHUB_WINDOW_ACTIVE,
                    configurable: true
                }});
                document.hasFocus = () => !!window.__CHATHUB_WINDOW_ACTIVE;

                window.__CHATHUB_SET_ACTIVE = function(active) {{
                    if (window.__CHATHUB_WINDOW_ACTIVE === active) return;
                    window.__CHATHUB_WINDOW_ACTIVE = active;
                    try {{
                        document.dispatchEvent(new Event('visibilitychange'));
                        if (active) {{
                            window.dispatchEvent(new Event('focus'));
                        }} else {{
                            window.dispatchEvent(new Event('blur'));
                        }}
                    }} catch(e) {{}}
                }};

                // Изоляция параметров экрана, окон, железа, батареи и сети (защита от слежки за ПК)
                try {{
                    Object.defineProperty(screen, 'width', {{ get: () => 1920, configurable: true }});
                    Object.defineProperty(screen, 'height', {{ get: () => 1080, configurable: true }});
                    Object.defineProperty(screen, 'availWidth', {{ get: () => 1920, configurable: true }});
                    Object.defineProperty(screen, 'availHeight', {{ get: () => 1040, configurable: true }});
                    Object.defineProperty(screen, 'colorDepth', {{ get: () => 24, configurable: true }});
                    Object.defineProperty(screen, 'pixelDepth', {{ get: () => 24, configurable: true }});
                    Object.defineProperty(window, 'devicePixelRatio', {{ get: () => 1, configurable: true }});
                    Object.defineProperty(window, 'outerWidth', {{ get: () => 1920, configurable: true }});
                    Object.defineProperty(window, 'outerHeight', {{ get: () => 1040, configurable: true }});

                    Object.defineProperty(navigator, 'hardwareConcurrency', {{ get: () => 8, configurable: true }});
                    Object.defineProperty(navigator, 'deviceMemory', {{ get: () => 8, configurable: true }});
                    Object.defineProperty(navigator, 'platform', {{ get: () => 'Win32', configurable: true }});
                    Object.defineProperty(navigator, 'language', {{ get: () => 'ru-RU', configurable: true }});
                    Object.defineProperty(navigator, 'languages', {{ get: () => ['ru-RU', 'ru'], configurable: true }});
                    Object.defineProperty(navigator, 'webdriver', {{ get: () => false, configurable: true }});

                    if (navigator.getBattery) {{
                        navigator.getBattery = () => Promise.resolve({{
                            charging: true, chargingTime: 0, dischargingTime: Infinity, level: 1.0,
                            addEventListener: () => {{}}, removeEventListener: () => {{}}
                        }});
                    }}

                    if (navigator.getGamepads) navigator.getGamepads = () => [];
                    if (navigator.usb) delete navigator.usb;
                    if (navigator.bluetooth) delete navigator.bluetooth;
                    if (navigator.serial) delete navigator.serial;
                    if (navigator.hid) delete navigator.hid;
                    if (window.IdleDetector) delete window.IdleDetector;

                    if (navigator.connection) {{
                        Object.defineProperty(navigator.connection, 'effectiveType', {{ get: () => '4g', configurable: true }});
                        Object.defineProperty(navigator.connection, 'rtt', {{ get: () => 50, configurable: true }});
                        Object.defineProperty(navigator.connection, 'downlink', {{ get: () => 10, configurable: true }});
                        Object.defineProperty(navigator.connection, 'saveData', {{ get: () => false, configurable: true }});
                    }}
                }} catch(e) {{}}
            """)
            qprofile.scripts().insert(script)

            # 2. Сетевой щит: скрываем от страниц состояние VPN/сетевых интерфейсов
            #    (WebRTC-кандидаты, Network Information API, online/offline).
            #    Одинаково работает на Windows и Linux, т.к. это чистый JS + флаги Chromium.
            network_script = QWebEngineScript()
            network_script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation)
            network_script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
            network_script.setName("network_fingerprint_shield")
            network_script.setSourceCode(r"""
                (function() {
                    // 1. Network Information API: не показываем тип интерфейса,
                    //    RTT и скорость, по которым можно заметить VPN/TUN.
                    try {
                        var conn = navigator.connection;
                        if (conn) {
                            var connValues = {
                                type: 'ethernet',
                                effectiveType: '4g',
                                rtt: 50,
                                downlink: 10,
                                downlinkMax: 10,
                                saveData: false
                            };
                            Object.keys(connValues).forEach(function(key) {
                                try {
                                    Object.defineProperty(conn, key, {
                                        get: function() { return connValues[key]; },
                                        configurable: true
                                    });
                                } catch (e) {}
                            });
                            try {
                                conn.addEventListener = function() {};
                                conn.removeEventListener = function() {};
                                Object.defineProperty(conn, 'onchange', {
                                    get: function() { return null; },
                                    set: function() {},
                                    configurable: true
                                });
                            } catch (e) {}
                        }
                    } catch (e) {}

                    // 2. Переключение VPN не должно выглядеть как offline/online.
                    try {
                        Object.defineProperty(navigator, 'onLine', {
                            get: function() { return true; },
                            configurable: true
                        });
                        ['online', 'offline'].forEach(function(type) {
                            window.addEventListener(type, function(event) {
                                event.stopImmediatePropagation();
                            }, true);
                        });
                    } catch (e) {}

                    // 3. WebRTC: вырезаем локальные IP-адреса интерфейсов
                    //    (tun0/wg0/TAP-Windows, 10.x, 192.168.x, fe80:: и т.д.)
                    //    из ICE-кандидатов и SDP, чтобы сайт не видел VPN-адаптеры.
                    function isPrivateAddress(address) {
                        if (!address) return false;
                        if (address.indexOf(':') >= 0) {
                            var ip6 = address.toLowerCase();
                            return ip6 === '::' || ip6 === '::1' ||
                                   ip6.indexOf('fe80:') === 0 ||
                                   ip6.indexOf('fc') === 0 ||
                                   ip6.indexOf('fd') === 0 ||
                                   ip6.indexOf('::ffff:') === 0;
                        }
                        var parts = address.split('.');
                        if (parts.length !== 4) return false;
                        var a = parseInt(parts[0], 10);
                        var b = parseInt(parts[1], 10);
                        if (isNaN(a) || isNaN(b)) return false;
                        return a === 0 || a === 10 || a === 127 ||
                               (a === 169 && b === 254) ||
                               (a === 172 && b >= 16 && b <= 31) ||
                               (a === 192 && b === 168);
                    }

                    function sanitizeCandidateString(value) {
                        if (!value) return value;
                        var parts = value.split(' ');
                        // candidate:foundation component protocol priority address port typ ...
                        if (parts.length > 4 && isPrivateAddress(parts[4])) {
                            return null;
                        }
                        for (var i = 0; i < parts.length - 1; i++) {
                            if (parts[i] === 'raddr' && isPrivateAddress(parts[i + 1])) {
                                parts[i + 1] = '0.0.0.0';
                            }
                        }
                        return parts.join(' ');
                    }

                    function sanitizeIceEvent(event) {
                        if (!event || !event.candidate || !event.candidate.candidate) return true;
                        var original = event.candidate.candidate;
                        var clean = sanitizeCandidateString(original);
                        if (clean === null) return false;
                        if (clean !== original && window.RTCIceCandidate) {
                            try {
                                Object.defineProperty(event, 'candidate', {
                                    value: new RTCIceCandidate({
                                        candidate: clean,
                                        sdpMid: event.candidate.sdpMid,
                                        sdpMLineIndex: event.candidate.sdpMLineIndex,
                                        usernameFragment: event.candidate.usernameFragment
                                    }),
                                    configurable: true
                                });
                            } catch (e) {}
                        }
                        return true;
                    }

                    function sanitizeSdp(sdp) {
                        if (!sdp) return sdp;
                        var eol = sdp.indexOf('\r\n') >= 0 ? '\r\n' : '\n';
                        return sdp.split(/\r?\n/).map(function(line) {
                            if (line.indexOf('a=candidate:') === 0) {
                                return sanitizeCandidateString(line);
                            }
                            if (line.indexOf('c=IN IP4 ') === 0 || line.indexOf('c=IN IP6 ') === 0) {
                                var cParts = line.split(' ');
                                if (cParts.length > 3 && isPrivateAddress(cParts[3])) {
                                    cParts[3] = '0.0.0.0';
                                }
                                return cParts.join(' ');
                            }
                            if (line.indexOf('o=') === 0) {
                                var oParts = line.split(' ');
                                if (oParts.length > 5 && isPrivateAddress(oParts[5])) {
                                    oParts[5] = '0.0.0.0';
                                }
                                return oParts.join(' ');
                            }
                            return line;
                        }).filter(function(line) {
                            return line !== null;
                        }).join(eol);
                    }

                    try {
                        var OrigRTC = window.RTCPeerConnection || window.webkitRTCPeerConnection;
                        if (OrigRTC && OrigRTC.prototype) {
                            var proto = OrigRTC.prototype;
                            var origAddEventListener = proto.addEventListener;
                            var origRemoveEventListener = proto.removeEventListener;
                            var wrappedListeners = new WeakMap();

                            proto.addEventListener = function(type, listener, options) {
                                if (type === 'icecandidate' && typeof listener === 'function') {
                                    var wrapped = wrappedListeners.get(listener);
                                    if (!wrapped) {
                                        wrapped = function(event) {
                                            if (!sanitizeIceEvent(event)) return;
                                            return listener.call(this, event);
                                        };
                                        wrappedListeners.set(listener, wrapped);
                                    }
                                    return origAddEventListener.call(this, type, wrapped, options);
                                }
                                if ((type === 'icecandidateerror' ||
                                     type === 'connectionstatechange' ||
                                     type === 'iceconnectionstatechange') &&
                                        typeof listener === 'function') {
                                    try {
                                        origAddEventListener.call(this, type, function(event) {
                                            try {
                                                if (type === 'icecandidateerror') {
                                                    console.warn('ChatHub RTC: ICE candidate error ' +
                                                        (event.errorCode || '') + ' ' + (event.url || ''));
                                                } else if (type === 'connectionstatechange') {
                                                    console.warn('ChatHub RTC: connectionState ' +
                                                        this.connectionState);
                                                } else {
                                                    console.warn('ChatHub RTC: iceConnectionState ' +
                                                        this.iceConnectionState);
                                                }
                                            } catch (e) {}
                                        }, options);
                                    } catch (e) {}
                                }
                                return origAddEventListener.call(this, type, listener, options);
                            };

                            proto.removeEventListener = function(type, listener, options) {
                                if (type === 'icecandidate' && wrappedListeners.has(listener)) {
                                    return origRemoveEventListener.call(this, type, wrappedListeners.get(listener), options);
                                }
                                return origRemoveEventListener.call(this, type, listener, options);
                            };

                            var onIceDescriptor = Object.getOwnPropertyDescriptor(proto, 'onicecandidate');
                            if (onIceDescriptor && onIceDescriptor.set) {
                                Object.defineProperty(proto, 'onicecandidate', {
                                    configurable: true,
                                    get: function() {
                                        return onIceDescriptor.get ? onIceDescriptor.get.call(this) : null;
                                    },
                                    set: function(handler) {
                                        if (typeof handler !== 'function') {
                                            return onIceDescriptor.set.call(this, handler);
                                        }
                                        var wrapped = function(event) {
                                            if (!sanitizeIceEvent(event)) return;
                                            return handler.call(this, event);
                                        };
                                        return onIceDescriptor.set.call(this, wrapped);
                                    }
                                });
                            }

                            ['localDescription', 'currentLocalDescription', 'pendingLocalDescription'].forEach(function(name) {
                                var descriptor = Object.getOwnPropertyDescriptor(proto, name);
                                if (!descriptor || !descriptor.get) return;
                                Object.defineProperty(proto, name, {
                                    configurable: true,
                                    get: function() {
                                        var description = descriptor.get.call(this);
                                        if (!description || !description.sdp) return description;
                                        var clean = sanitizeSdp(description.sdp);
                                        if (clean === description.sdp) return description;
                                        try {
                                            return new RTCSessionDescription({
                                                type: description.type,
                                                sdp: clean
                                            });
                                        } catch (e) {
                                            return description;
                                        }
                                    }
                                });
                            });

                            // getStats() тоже умеет отдавать локальные адреса
                            // (local-candidate.address, relatedAddress) — чистим и там.
                            function sanitizeReport(report) {
                                var clean = new Map();
                                try {
                                    report.forEach(function(stats, id) {
                                        var copy = {};
                                        for (var key in stats) {
                                            var value = stats[key];
                                            if (key === 'networkType') {
                                                copy[key] = 'ethernet';
                                            } else if ((key === 'address' || key === 'ip' ||
                                                        key === 'relatedAddress' || key === 'remoteAddress' ||
                                                        key === 'localAddress') &&
                                                       isPrivateAddress(value)) {
                                                copy[key] = '';
                                            } else {
                                                copy[key] = value;
                                            }
                                        }
                                        clean.set(id, copy);
                                    });
                                } catch (e) {}
                                return clean;
                            }

                            function wrapGetStats(target) {
                                if (!target || !target.getStats) return;
                                var originalGetStats = target.getStats;
                                target.getStats = function(selector) {
                                    return Promise.resolve(originalGetStats.call(this, selector))
                                        .then(sanitizeReport);
                                };
                            }

                            wrapGetStats(proto);
                            try { wrapGetStats(window.RTCRtpSender && window.RTCRtpSender.prototype); } catch (e) {}
                            try { wrapGetStats(window.RTCRtpReceiver && window.RTCRtpReceiver.prototype); } catch (e) {}
                        }
                    } catch (e) {}
                })();
            """)
            qprofile.scripts().insert(network_script)

            # 3. Скрипт сканирования DOM-бейджей непрочитанных сообщений специально для Яндекс Телемоста и MAX Chat
            badge_script = QWebEngineScript()
            badge_script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentReady)
            badge_script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
            badge_script.setName("telemost_badge_watcher")
            badge_script.setSourceCode(r"""
                (function() {
                    let lastCount = -1;

                    // Заголовок вкладки — самый надёжный источник:
                    // "1 непрочитанное сообщение", "(3) Чат", "2 новых сообщения".
                    function parseTitleCount(title) {
                        if (!title) return 0;
                        let m = title.match(/[\(\[]\s*(\d+)\s*[\)\]]/);
                        if (m) return parseInt(m[1], 10) || 0;
                        m = title.match(/(\d+)\s+[^\d]{0,24}(?:сообщ|чат)/i);
                        if (m) return parseInt(m[1], 10) || 0;
                        return 0;
                    }

                    function hasMatchedAncestor(el, matched) {
                        let p = el.parentElement;
                        while (p) {
                            if (matched.has(p)) return true;
                            p = p.parentElement;
                        }
                        return false;
                    }

                    function scanUnreadBadges() {
                        try {
                            let total = parseTitleCount(document.title);

                            // MAX всегда пишет количество непрочитанных чатов в title.
                            // DOM-сканер там суммирует счётчики сообщений по всем чатам
                            // и даёт огромные числа, поэтому для MAX его не используем.
                            const host = location.hostname || "";
                            const isMaxHost = /(^|\.)max\.ru$/.test(host) || /(^|\.)vk\.(com|me)$/.test(host);

                            // Резервный путь: только специфичные для непрочитанных селекторы.
                            // Вложенные элементы (badge -> badge__count) считаем один раз,
                            // а счётчики файлов ("37 файлов") игнорируем.
                            if (total === 0 && !isMaxHost) {
                                const selectors = [
                                    '[class*="unread" i]',
                                    '[data-testid*="unread" i]',
                                    '[aria-label*="непрочитан" i]',
                                    '[aria-label*="новое сообщение" i]',
                                    '[aria-label*="новых сообщений" i]',
                                    '[aria-label*="непрочитанных" i]'
                                ];
                                const nodes = Array.from(document.querySelectorAll(selectors.join(',')));
                                const matched = new Set(nodes);
                                const seen = new Set();
                                nodes.forEach(el => {
                                    if (seen.has(el) || hasMatchedAncestor(el, matched)) return;
                                    seen.add(el);
                                    if (el.offsetParent === null) return;
                                    const aria = (el.getAttribute('aria-label') || '').toLowerCase();
                                    if (aria.includes('файл') || aria.includes('file')) return;
                                    const txt = (el.innerText || el.textContent || '').trim();
                                    let val = 0;
                                    if (/^\d+$/.test(txt)) {
                                        val = parseInt(txt, 10);
                                    } else if (aria) {
                                        const aMatch = aria.match(/(\d+)/);
                                        if (aMatch && (aria.includes('непрочит') || aria.includes('сообщ'))) {
                                            val = parseInt(aMatch[1], 10);
                                        }
                                    }
                                    if (val > 0 && val < 10000) total += val;
                                });
                            }

                            if (total !== lastCount) {
                                lastCount = total;
                                console.info('__CHATHUB_EVENT__:BADGE|' + total);
                            }
                        } catch (e) {}
                    }
                    setInterval(scanUnreadBadges, 2000);
                    setTimeout(scanUnreadBadges, 1000);
                })();
            """)
            qprofile.scripts().insert(badge_script)
            
            # Нейтральный User-Agent: берём реальную версию Chromium из движка,
            # чтобы сайты не считали браузер устаревшим, но скрываем ОС
            default_ua = qprofile.httpUserAgent()
            ua_match = re.search(r"Chrome/([\d.]+)", default_ua)
            chrome_version = ua_match.group(1) if ua_match else "130.0.0.0"
            qprofile.setHttpUserAgent(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                f"(KHTML, like Gecko) Chrome/{chrome_version} Safari/537.36"
            )
            qprofile.setPersistentStoragePath(profile_path)
            qprofile.setCachePath(os.path.join(profile_path, "Cache"))
            qprofile.setPersistentCookiesPolicy(QWebEngineProfile.PersistentCookiesPolicy.ForcePersistentCookies)
            
            # Подключаем нативный обработчик уведомлений Chromium -> Системный трей Qt
            def make_notification_presenter(prof_name):
                def present_notification(web_notif):
                    title = web_notif.title() or f"Уведомление ({prof_name})"
                    msg = web_notif.message() or "Новое событие в мессенджере"

                    # Определяем вкладку по origin уведомления, а не угадываем
                    origin = ""
                    try:
                        origin = web_notif.origin().toString().lower()
                    except Exception:
                        pass

                    if "max.ru" in origin or "vk.com" in origin:
                        preferred = f"max_{prof_name}"
                    elif "yandex" in origin or "yastatic" in origin:
                        preferred = f"yandex_{prof_name}"
                    else:
                        preferred = (f"yandex_{prof_name}"
                                     if f"yandex_{prof_name}" in self.tab_buttons
                                     else f"max_{prof_name}")

                    if preferred not in self.tab_buttons:
                        preferred = (f"yandex_{prof_name}"
                                     if f"yandex_{prof_name}" in self.tab_buttons
                                     else f"max_{prof_name}")
                    target_tid = preferred

                    is_hidden = (
                        self.current_tab_id != target_tid
                        or self.isMinimized()
                        or not self.isVisible()
                        or not self.isActiveWindow()
                    )
                    if is_hidden:
                        self.send_system_notification(
                            f"{title} — {prof_name}", msg, tab_id=target_tid
                        )
                    web_notif.show()
                return present_notification

            try:
                qprofile.setNotificationPresenter(make_notification_presenter(profile_name))
            except Exception:
                pass

            # Подключаем обработчик скачивания файлов для профиля
            qprofile.downloadRequested.connect(self.on_download_requested)
            
            self.loaded_profiles[profile_name] = qprofile

        url = "https://telemost.yandex.ru/" if messenger == "yandex" else "https://web.max.ru/"
        
        view = CustomWebView()
        page = CustomWebPage(
            self.loaded_profiles[profile_name],
            view,
            on_custom_notify=lambda payload, tid=tab_id: self.on_web_custom_event(payload, tid)
        )
        page.featurePermissionRequested.connect(self.on_permission_requested)
        page.titleChanged.connect(lambda title, tid=tab_id: self.on_title_changed(title, tid))
        page.renderProcessTerminated.connect(
            lambda status, code, tid=tab_id: self.on_render_process_terminated(
                tid, status, code
            )
        )
        page.loadFinished.connect(
            lambda ok, tid=tab_id: (
                log_line(f"ChatHub {tid}: страница не загрузилась")
                if not ok else None
            )
        )
        if hasattr(native_ui, "choose_desktop_media"):
            page.desktopMediaRequested.connect(self.on_desktop_media_request)

        view.setPage(page)
        view.load(QUrl(url))
        
        self.views[tab_id] = view
        self.stacked_widget.addWidget(view)
        data = self._get_profile_view_settings(profile_name)
        view.set_view_mode(data["desktop_view"], data["zoom"])

    def on_render_process_terminated(self, tab_id, status, exit_code):
        """Обрабатывает падение renderer-процесса страницы.

        Нормальное завершение (страница сама закрылась) не трогаем. При
        аварийном падении (крах/kill) перезагружаем вкладку, чтобы она не
        осталась пустой и не «зависала», но ограничиваем число попыток,
        чтобы не зациклить перезагрузку при повторяющемся крахе.
        """
        status_name = str(getattr(status, "name", status))
        log_line(
            f"ChatHub {tab_id}: процесс страницы завершён "
            f"status={status_name} code={exit_code}"
        )
        if status_name == "NormalTerminationStatus":
            return
        view = self.views.get(tab_id)
        if view is None:
            return
        now = time.monotonic()
        crash_window = 300.0
        crashes = [
            stamp for stamp in self._renderer_crash_times.get(tab_id, [])
            if now - stamp < crash_window
        ]
        if len(crashes) >= 3:
            self._renderer_crash_times[tab_id] = crashes
            log_line(
                f"ChatHub {tab_id}: слишком много падений за 5 минут, "
                "автоперезагрузка остановлена"
            )
            return
        crashes.append(now)
        self._renderer_crash_times[tab_id] = crashes
        log_line(f"ChatHub {tab_id}: автоперезагрузка после падения")
        QTimer.singleShot(1000, lambda tid=tab_id: self._reload_tab_after_crash(tid))

    def _reload_tab_after_crash(self, tab_id):
        view = self.views.get(tab_id)
        if view is not None:
            try:
                view.reload()
            except Exception as exc:  # noqa: BLE001
                log_line(f"ChatHub {tab_id}: не удалось перезагрузить: {exc}")

    def switch_tab(self, messenger, profile_name):
        tab_id = f"{messenger}_{profile_name}"
        btn = self.tab_buttons.get(tab_id)

        if self.current_tab_id == tab_id:
            if btn:
                btn.setText(btn.property("base_text"))
            self.tab_unread_counts[tab_id] = 0
            return

        self.current_tab_id = tab_id
        self.current_messenger = messenger
        self._activate_profile_view_settings(profile_name)

        if btn:
            btn.setText(btn.property("base_text"))
        self.tab_unread_counts[tab_id] = 0

        self.load_tab_if_needed(messenger, profile_name, tab_id)
        view = self.views.get(tab_id)
        if view is not None:
            self.stacked_widget.setCurrentWidget(view)

        # Сообщаем страницам, какая вкладка реально видима
        self.sync_window_active_state(
            self.isVisible() and not self.isMinimized() and self.isActiveWindow()
        )
        if hasattr(self, "status_left"):
            names = {"yandex": "Яндекс Телемост", "max": "MAX Chat"}
            self.status_left.setText(
                f"{names.get(messenger, messenger)} • профиль «{profile_name}»"
            )

    def add_profile(self):
        name, ok = QInputDialog.getText(self, 'Новый аккаунт', 'Введите название профиля (например, "Рабочий"):')
        if ok and name:
            safe_name = "".join([c for c in name if c.isalnum() or c in (' ', '-', '_')]).strip()
            if not safe_name:
                QMessageBox.warning(self, "Ошибка", "Недопустимое имя профиля.")
                return
            
            profile_path = os.path.join(self.base_data_path, safe_name)
            if not os.path.exists(profile_path):
                items = ["Яндекс Телемост", "MAX Chat", "Оба мессенджера"]
                item, ok_item = QInputDialog.getItem(self, "Выбор сервиса", 
                                                     "Для какого мессенджера создать вкладку?", 
                                                     items, 0, False)
                if not ok_item:
                    return 
                    
                try:
                    os.makedirs(profile_path)
                    services = []
                    if item == "Яндекс Телемост":
                        services.append("yandex")
                    elif item == "MAX Chat":
                        services.append("max")
                    else:
                        services.extend(["yandex", "max"])

                    with open(os.path.join(profile_path, "services.txt"), "w", encoding="utf-8") as f:
                        f.write(",".join(services))
                except OSError as e:
                    QMessageBox.warning(self, "Ошибка", f"Не удалось создать профиль:\n{e}")
                    return

                self.update_profile_list(tab_to_select=f"{services[0]}_{safe_name}" if services else None)
                QMessageBox.information(self, "Успех", f"Профиль «{safe_name}» успешно создан.")
            else:
                QMessageBox.warning(self, "Ошибка", "Профиль с таким именем уже существует.")

    def delete_profile(self):
        try:
            entries = os.listdir(self.base_data_path)
        except OSError:
            entries = []
        profiles = sorted([
            d for d in entries
            if d not in self._pending_deletions
            and os.path.isdir(os.path.join(self.base_data_path, d))
        ])
        if not profiles:
            return
            
        item, ok = QInputDialog.getItem(self, "Удаление профиля", 
                                        "Выберите профиль для удаления:", profiles, 0, False)
        if ok and item:
            reply = QMessageBox.question(self, 'Подтверждение', 
                                         f'Удалить профиль "{item}" со всеми данными?',
                                         QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if reply == QMessageBox.StandardButton.Yes:
                for msg in ["yandex", "max"]:
                    tid = f"{msg}_{item}"
                    self._renderer_crash_times.pop(tid, None)
                    if tid in self.views:
                        view = self.views.pop(tid)
                        try:
                            page = view.page()
                        except Exception:
                            page = None
                        try:
                            view.stop()
                        except Exception:
                            pass
                        for popup in list(getattr(view, "_popup_views", [])):
                            try:
                                popup.deleteLater()
                            except Exception:
                                pass
                        self.stacked_widget.removeWidget(view)
                        view.deleteLater()
                        if page is not None:
                            try:
                                page.deleteLater()
                            except Exception:
                                pass
                        if self.current_tab_id == tid:
                            self.current_tab_id = None
                    if tid in self.tab_unread_counts:
                        del self.tab_unread_counts[tid]

                profile = self.loaded_profiles.pop(item, None)
                if profile is not None:
                    try:
                        profile.setParent(None)
                        profile.deleteLater()
                    except Exception:
                        pass

                # Помечаем профиль удалённым заранее: если Windows не отдаст файлы,
                # папка будет вычищена при следующем запуске.
                self._pending_deletions.add(item)
                self.save_pending_deletions()

                try:
                    shutil.rmtree(os.path.join(self.base_data_path, item))
                    self._pending_deletions.discard(item)
                    self.save_pending_deletions()
                except OSError:
                    QMessageBox.information(
                        self, "Профиль удалён",
                        f"Профиль «{item}» убран из списка.\n"
                        "Его файлы будут окончательно удалены при следующем запуске Chat Hub."
                    )

                settings = app_settings()
                settings.remove(self._profile_settings_key(item))
                settings.sync()
                self.profile_view_settings.pop(item, None)
                if self.current_profile == item:
                    self.current_profile = None

                self.update_profile_list()

    def on_permission_requested(self, url, feature):
        page = self.sender()
        
        if feature == QWebEnginePage.Feature.Notifications:
            page.setFeaturePermission(url, feature, QWebEnginePage.PermissionPolicy.PermissionGrantedByUser)
            return

        media_features = (
            QWebEnginePage.Feature.MediaAudioCapture,
            QWebEnginePage.Feature.MediaVideoCapture,
            QWebEnginePage.Feature.MediaAudioVideoCapture,
            QWebEnginePage.Feature.DesktopVideoCapture,
            QWebEnginePage.Feature.DesktopAudioVideoCapture
        )
        
        if feature in media_features:
            allowed = (
                hasattr(self, "media_checkbox")
                and self.media_checkbox.isChecked()
            )
            if allowed:
                page.setFeaturePermission(url, feature, QWebEnginePage.PermissionPolicy.PermissionGrantedByUser)
            else:
                page.setFeaturePermission(url, feature, QWebEnginePage.PermissionPolicy.PermissionDeniedByUser)
            log_line(
                "ChatHub media permission: "
                f"{feature} {url.toString()} -> "
                f"{'granted' if allowed else 'denied'}"
            )
        else:
            # Геолокацию и слежку всегда блокируем
            page.setFeaturePermission(url, feature, QWebEnginePage.PermissionPolicy.PermissionDeniedByUser)

    def attach_popup_page_handlers(self, page):
        """Подключает права и демонстрацию экрана для попапов (например, звонок MAX)."""
        page.featurePermissionRequested.connect(self.on_permission_requested)
        page.renderProcessTerminated.connect(
            lambda status, code: log_line(
                f"ChatHub popup: процесс страницы завершён "
                f"status={getattr(status, 'name', status)} code={code}"
            )
        )
        page.loadFinished.connect(
            lambda ok: (
                log_line("ChatHub popup: страница не загрузилась")
                if not ok else None
            )
        )
        if hasattr(native_ui, "choose_desktop_media"):
            page.desktopMediaRequested.connect(self.on_desktop_media_request)

    def on_desktop_media_request(self, request):
        """Пишет в журнал параметры запроса демонстрации экрана и открывает выбор."""
        try:
            screens = request.screensModel().rowCount()
            windows = request.windowsModel().rowCount()
        except Exception:  # noqa: BLE001
            screens = windows = -1
        access_check = getattr(native_ui, "macos_screen_capture_allowed", None)
        allowed = access_check() if access_check else None
        log_line(
            "ChatHub desktop media request: "
            f"platform={sys.platform} screens={screens} windows={windows} "
            f"screen_access={allowed}"
        )
        native_ui.choose_desktop_media(self, request)

    def on_download_requested(self, download: QWebEngineDownloadRequest):
        suggested_name = download.downloadFileName()
        downloads_dir = os.path.expanduser("~/Downloads")
        if not os.path.exists(downloads_dir):
            downloads_dir = os.path.expanduser("~")
            
        default_path = os.path.join(downloads_dir, suggested_name)
        
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Сохранить файл",
            default_path,
            "Все файлы (*.*)"
        )
        
        if file_path:
            download.setDownloadDirectory(os.path.dirname(file_path))
            download.setDownloadFileName(os.path.basename(file_path))
            download.accept()
            
            def on_state_changed(state):
                if state == QWebEngineDownloadRequest.DownloadState.DownloadCompleted:
                    self.send_system_notification(
                        "Загрузка завершена",
                        f"Файл «{os.path.basename(file_path)}» успешно сохранен.",
                        tab_id=self.current_tab_id,
                        dedupe=False
                    )
            download.stateChanged.connect(on_state_changed)
        else:
            download.cancel()

    def go_home(self):
        if not self.current_tab_id or self.current_tab_id not in self.views:
            return
        view = self.views[self.current_tab_id]
        if self.current_messenger == "yandex":
            view.load(QUrl("https://telemost.yandex.ru/"))
        elif self.current_messenger == "max":
            view.load(QUrl("https://web.max.ru/"))

    # --- Режим просмотра и масштаб браузера (Linux) ----------------------
    def _legacy_browser_view_defaults(self):
        settings = app_settings()
        desktop = settings.value("browser/desktop_view", True, type=bool)
        try:
            zoom = float(settings.value("browser/zoom", 1.0))
        except (TypeError, ValueError):
            zoom = 1.0
        return bool(desktop), max(0.5, min(2.0, zoom))

    def _save_legacy_browser_view_defaults(self):
        settings = app_settings()
        settings.setValue("browser/desktop_view", bool(self.desktop_view_mode))
        settings.setValue("browser/zoom", float(self.browser_zoom))
        settings.sync()

    @staticmethod
    def _profile_settings_key(profile_name):
        return f"profiles/{profile_name}"

    def _get_profile_view_settings(self, profile_name):
        if profile_name in self.profile_view_settings:
            return self.profile_view_settings[profile_name]

        settings = app_settings()
        key = self._profile_settings_key(profile_name)
        if settings.contains(key + "/desktop_view") or settings.contains(key + "/zoom"):
            desktop = settings.value(key + "/desktop_view", True, type=bool)
            try:
                zoom = float(settings.value(key + "/zoom", 1.0))
            except (TypeError, ValueError):
                zoom = 1.0
        else:
            # Новый профиль наследует настройки активного профиля.
            active = getattr(self, "current_profile", None)
            if active and active in self.profile_view_settings:
                active_settings = self.profile_view_settings[active]
                desktop = active_settings["desktop_view"]
                zoom = active_settings["zoom"]
            else:
                desktop, zoom = self._legacy_browser_view_defaults()

        data = {
            "desktop_view": bool(desktop),
            "zoom": max(0.5, min(2.0, zoom)),
        }
        self.profile_view_settings[profile_name] = data
        self._save_profile_view_settings(profile_name)
        return data

    def _save_profile_view_settings(self, profile_name):
        data = self.profile_view_settings.get(profile_name)
        if data is None:
            return
        settings = app_settings()
        key = self._profile_settings_key(profile_name)
        settings.setValue(key + "/desktop_view", bool(data["desktop_view"]))
        settings.setValue(key + "/zoom", float(data["zoom"]))
        settings.sync()

    def _profile_tab_ids(self, profile_name):
        result = []
        for tab_id in self.views:
            if "_" in tab_id and tab_id.split("_", 1)[1] == profile_name:
                result.append(tab_id)
        return result

    def _apply_profile_view_mode(self, profile_name, reload_views=False):
        data = self._get_profile_view_settings(profile_name)
        tab_ids = self._profile_tab_ids(profile_name)
        if reload_views:
            # Активную вкладку перезагружаем первой.
            tab_ids.sort(key=lambda tab_id: tab_id != self.current_tab_id)

        for tab_id in tab_ids:
            view = self.views.get(tab_id)
            if view is None:
                continue
            view.set_view_mode(data["desktop_view"], data["zoom"])
            if reload_views:
                url = view.url()
                if not url.isEmpty() and url.scheme().lower() in ("http", "https"):
                    view.reload()

    def _activate_profile_view_settings(self, profile_name):
        self.current_profile = profile_name
        data = self._get_profile_view_settings(profile_name)
        self.desktop_view_mode = data["desktop_view"]
        self.browser_zoom = data["zoom"]
        for tab_id in self._profile_tab_ids(profile_name):
            view = self.views.get(tab_id)
            if view is not None:
                view.set_view_mode(data["desktop_view"], data["zoom"])
        native_ui.update_view_mode_action(self)
        native_ui.update_zoom_menu(self)

    def set_browser_view_mode(self, desktop_view):
        desktop_view = bool(desktop_view)
        profile_name = getattr(self, "current_profile", None)
        if profile_name is None:
            self.desktop_view_mode = desktop_view
            self._save_legacy_browser_view_defaults()
            native_ui.update_view_mode_action(self)
            return

        data = self._get_profile_view_settings(profile_name)
        if data["desktop_view"] == desktop_view:
            native_ui.update_view_mode_action(self)
            return

        data["desktop_view"] = desktop_view
        self.desktop_view_mode = desktop_view
        self._apply_profile_view_mode(profile_name, reload_views=True)
        self._save_profile_view_settings(profile_name)
        native_ui.update_view_mode_action(self)

    def set_browser_zoom(self, percent):
        try:
            percent = float(percent)
        except (TypeError, ValueError):
            return
        profile_name = getattr(self, "current_profile", None)
        if profile_name is None:
            self.browser_zoom = max(0.5, min(2.0, percent / 100.0))
            self._save_legacy_browser_view_defaults()
            native_ui.update_zoom_menu(self)
            return

        data = self._get_profile_view_settings(profile_name)
        data["zoom"] = max(0.5, min(2.0, percent / 100.0))
        self.browser_zoom = data["zoom"]
        self._apply_profile_view_mode(profile_name)
        self._save_profile_view_settings(profile_name)
        native_ui.update_zoom_menu(self)

    def on_web_custom_event(self, payload, tab_id):
        """Обрабатывает уведомления и счетчики непрочитанных сообщений из Яндекс Телемоста и MAX."""
        btn = self.tab_buttons.get(tab_id)
        if not btn:
            return
            
        m_name = btn.property("messenger_name")
        p_name = btn.property("profile_name")
        base_text = btn.property("base_text")
        is_background_or_hidden = (self.current_tab_id != tab_id) or self.isMinimized() or (not self.isVisible()) or (not self.isActiveWindow())

        if payload.startswith("NOTIFY|"):
            parts = payload.split("|", 2)
            title = parts[1].strip() if len(parts) > 1 and parts[1].strip() else m_name
            body = parts[2].strip() if len(parts) > 2 and parts[2].strip() else f"Новое сообщение в {m_name}"
            
            if is_background_or_hidden:
                if self.current_tab_id != tab_id:
                    cur_unread = self.tab_unread_counts.get(tab_id, 0) + 1
                    self.tab_unread_counts[tab_id] = cur_unread
                    btn.setText(f"{base_text} [{cur_unread}]")
                self.send_system_notification(f"{title} ({p_name})", body, tab_id=tab_id)

        elif payload.startswith("BADGE|"):
            try:
                count = int(payload.split("|", 1)[1])
            except ValueError:
                return
                
            last_count = self.tab_unread_counts.get(tab_id, 0)
            if count > 0:
                if self.current_tab_id != tab_id:
                    btn.setText(f"{base_text} [{count}]")
                if count > last_count and is_background_or_hidden:
                    diff = count - last_count
                    msg_text = f"Новых сообщений: {count}" if diff == 1 else f"Непрочитанных сообщений: {count}"
                    self.send_system_notification(
                        f"{m_name} ({p_name})",
                        msg_text,
                        tab_id=tab_id
                    )
                self.tab_unread_counts[tab_id] = count
            else:
                btn.setText(base_text)
                self.tab_unread_counts[tab_id] = 0

    def on_title_changed(self, title, tab_id):
        btn = self.tab_buttons.get(tab_id)
        if not btn:
            return
            
        base_text = btn.property("base_text")
        is_background_or_hidden = (self.current_tab_id != tab_id) or self.isMinimized() or (not self.isVisible()) or (not self.isActiveWindow())

        match = re.search(r'[\(\[]\s*(\d+)\s*[\)\]]|(\d+)\s+[^\d]{0,24}(?:сообщ|чат)', title, re.IGNORECASE)
        count = 0
        if match:
            count = int(match.group(1) or match.group(2) or 0)

        if count > 0:
            if self.current_tab_id != tab_id:
                btn.setText(f"{base_text} [{count}]")
            last_count = self.tab_unread_counts.get(tab_id, 0)
            if count > last_count and is_background_or_hidden:
                m_name = btn.property("messenger_name")
                p_name = btn.property("profile_name")
                self.send_system_notification(
                    f"Новое сообщение — {m_name}",
                    f"Непрочитанных сообщений в профиле «{p_name}»: {count}",
                    tab_id=tab_id
                )
            self.tab_unread_counts[tab_id] = count
        else:
            # Сбрасываем бейдж только у активной вкладки. Фоновые вкладки
            # сбрасывает BADGE-сканер, когда в заголовке и DOM больше нет счётчика.
            if self.current_tab_id == tab_id:
                btn.setText(base_text)
                self.tab_unread_counts[tab_id] = 0

    # --- Диагностика ------------------------------------------------------
    def open_log_file(self):
        """Открывает chathub.log в системном просмотрщике."""
        path = getattr(self, "log_path", None) or LOG_PATH
        if not path or not os.path.exists(path):
            QMessageBox.information(
                self, "Журнал",
                "Файл журнала ещё не создан.\n"
                "Он появится после первого запуска или после действий в звонке."
            )
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    def open_user_folder(self):
        """Открывает папку с данными пользователя (UserData) в файловом менеджере."""
        path = getattr(self, "base_data_path", None)
        if not path:
            QMessageBox.information(
                self, "Папка пользователя",
                "Папка с данными профилей ещё не определена."
            )
            return
        try:
            os.makedirs(path, exist_ok=True)
        except OSError:
            pass
        if not os.path.isdir(path):
            QMessageBox.warning(
                self, "Папка пользователя",
                f"Не удалось открыть папку с данными профилей:\n{path}"
            )
            return
        log_line(f"Open user folder: {path}")
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    # --- Обновление встроенного Chromium ---------------------------------
    def _chromium_update_windows_note(self):
        QMessageBox.information(
            self, "Обновление Chromium",
            "В Windows-версии Chat Hub встроенный Chromium зафиксирован "
            "(QtWebEngine 6.7.2 с патчем кодеков H.264/AAC) и отдельно "
            "не обновляется, чтобы не потерять воспроизведение видео.\n\n"
            "Обновления Chromium выходят вместе с новой версией Chat Hub."
        )

    def check_chromium_update(self):
        """Проверяет и при возможности обновляет PyQt6-WebEngine."""
        if sys.platform.startswith("linux"):
            return
        if sys.platform == "win32":
            self._chromium_update_windows_note()
            return

        chromium = get_webengine_chromium_version()
        installed = get_installed_webengine_version()

        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        error = ""
        try:
            latest = fetch_latest_webengine_version()
        except Exception as exc:
            latest = ""
            error = str(exc)
        finally:
            QApplication.restoreOverrideCursor()

        if not latest:
            QMessageBox.warning(
                self, "Обновление Chromium",
                "Не удалось проверить обновления.\n"
                f"{error or 'нет ответа от PyPI'}\n\n"
                "Проверьте подключение к интернету."
            )
            return

        header = (
            f"Встроенный Chromium: {chromium}\n"
            f"PyQt6-WebEngine: {installed}\n"
            f"Доступная версия: {latest}"
        )

        if _version_tuple(latest) <= _version_tuple(installed):
            QMessageBox.information(
                self, "Обновление Chromium",
                "Установлена последняя версия.\n\n" + header
            )
            return

        answer = QMessageBox.question(
            self, "Доступно обновление Chromium",
            header + "\n\nОбновить сейчас? Приложение будет закрыто, "
            "обновление продолжится в фоне."
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self._apply_webengine_update(latest)

    def _apply_webengine_update(self, latest):
        """Запускает pip-обновление PyQt6/QtWebEngine после выхода."""
        if sys.platform == "win32":
            self._chromium_update_windows_note()
            return
        if getattr(sys, "frozen", False):
            QMessageBox.information(
                self, "Обновление Chromium",
                "Приложение собрано как готовый пакет.\n"
                f"Доступна версия: {latest}\n\n"
                "Установите новую версию Chat Hub целиком — в неё входит "
                "свежий QtWebEngine/Chromium."
            )
            return

        python = bundled_python_executable()
        command = [
            python, "-m", "pip", "install", "--upgrade",
            "PyQt6", "PyQt6-WebEngine",
        ]
        log_path = os.path.join(self.app_dir, "update.log")

        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            started = self._start_detached_update(command, log_path)
        finally:
            QApplication.restoreOverrideCursor()

        if not started:
            QMessageBox.warning(
                self, "Обновление Chromium",
                "Не удалось запустить обновление. Подробности в журнале:\n"
                f"{getattr(self, 'log_path', None) or LOG_PATH or '(нет)'}"
            )
            return

        log_line(f"Chromium update started: {command}")
        QMessageBox.information(
            self, "Обновление Chromium",
            "Обновление запущено. Chat Hub сейчас закроется.\n"
            f"Ход обновления: {log_path}"
        )
        self.quit_app()

    def _start_detached_update(self, command, log_path):
        """Пишет скрипт обновления и запускает его отдельным процессом."""
        try:
            if sys.platform == "win32":
                script_path = os.path.join(
                    tempfile.gettempdir(), "chathub_update_chromium.bat"
                )
                pip_line = " ".join(f'"{part}"' for part in command)
                lines = [
                    "@echo off",
                    "timeout /t 5 /nobreak >nul",
                    f'{pip_line} >> "{log_path}" 2>&1',
                ]
                exe_path = os.path.join(self.app_dir, "ChatHub.exe")
                if os.path.exists(exe_path):
                    lines.append(f'start "" "{exe_path}"')
                with open(script_path, "w", encoding="utf-8") as f:
                    f.write("\r\n".join(lines) + "\r\n")

                creationflags = 0
                for flag in ("DETACHED_PROCESS", "CREATE_NEW_PROCESS_GROUP"):
                    creationflags |= getattr(subprocess, flag, 0)
                subprocess.Popen(
                    ["cmd", "/c", script_path],
                    creationflags=creationflags,
                    close_fds=True,
                )
            else:
                script_path = os.path.join(
                    tempfile.gettempdir(), "chathub_update_chromium.sh"
                )
                pip_line = " ".join(f'"{part}"' for part in command)
                lines = [
                    "#!/bin/bash",
                    "sleep 3",
                    f'{pip_line} >> "{log_path}" 2>&1',
                ]
                with open(script_path, "w", encoding="utf-8") as f:
                    f.write("\n".join(lines) + "\n")
                os.chmod(script_path, 0o700)
                subprocess.Popen(
                    ["/bin/bash", script_path], start_new_session=True
                )
        except Exception as exc:
            log_line(f"Chromium update failed to start: {exc}")
            return False
        return True

    def _diagnostics_page(self):
        """Страница активной вкладки (или первая доступная)."""
        tab_id = getattr(self, "current_tab_id", None)
        view = self.views.get(tab_id) if tab_id else None
        if view is None and self.views:
            view = next(iter(self.views.values()))
        return view.page() if view is not None else None

    def _diagnostics_profiles_text(self):
        """Список профилей и сервисов — без cookies и содержимого чатов."""
        lines = ["Профили Chat Hub (без персональных данных)", ""]
        try:
            entries = sorted(os.listdir(self.base_data_path))
        except OSError as exc:
            return "\n".join(lines + [f"Не удалось прочитать каталог: {exc}"])
        for name in entries:
            profile_path = os.path.join(self.base_data_path, name)
            if not os.path.isdir(profile_path):
                continue
            services = ""
            services_file = os.path.join(profile_path, "services.txt")
            try:
                with open(services_file, "r", encoding="utf-8") as f:
                    services = f.read().strip()
            except OSError:
                services = "(services.txt не найден)"
            lines.append(f"{name}: {services or '(пусто)'}")
        if len(lines) == 2:
            lines.append("(профили не найдены)")
        return "\n".join(lines) + "\n"

    def _diagnostics_screen_text(self):
        """Состояние разрешения macOS на запись экрана."""
        lines = [f"Платформа: {sys.platform}", f"Python: {sys.version.split()[0]}"]
        access_check = getattr(native_ui, "macos_screen_capture_allowed", None)
        if access_check is None:
            lines.append("Проверка Screen Recording недоступна.")
            return "\n".join(lines)
        allowed = access_check()
        if allowed is True:
            lines.append("Screen Recording: разрешено")
        elif allowed is False:
            lines.append("Screen Recording: НЕТ ДОСТУПА")
            lines.append(
                "System Settings → Privacy & Security → "
                "Screen & System Audio Recording → Chat Hub"
            )
        else:
            lines.append("Screen Recording: состояние неизвестно")
        lines.append(f"Bundle: {getattr(sys, 'frozen', False) and sys.executable or __file__}")
        return "\n".join(lines)

    def _diagnostics_media_text(self):
        """Состояние звуковой подсистемы, медиаустройств и портала."""
        sections = []
        if sys.platform.startswith("linux"):
            for args in (
                ["pactl", "info"],
                ["pactl", "list", "short", "sources"],
                ["pactl", "list", "short", "sinks"],
                ["wpctl", "status"],
                ["arecord", "-l"],
                ["ls", "-l", "/dev/snd"],
            ):
                sections.append(_run_diag_command(args))
        elif sys.platform == "darwin":
            sections.append(_run_diag_command(
                ["system_profiler", "SPAudioDataType"]
            ))
        else:
            sections.append(_run_diag_command(
                ["powershell", "-NoProfile", "-Command",
                 "Get-CimInstance Win32_SoundDevice | Format-List"]
            ))
        return "\n".join(sections)

    def _diagnostics_network_text(self):
        """Сетевые интерфейсы и маршруты (могут содержать локальные IP)."""
        sections = ["Сетевые интерфейсы (могут содержать локальные IP)", ""]
        if sys.platform.startswith("linux"):
            for args in (
                ["ip", "-brief", "addr"],
                ["ip", "-brief", "link"],
                ["ip", "route"],
            ):
                sections.append(_run_diag_command(args))
        elif sys.platform == "darwin":
            sections.append(_run_diag_command(["ifconfig"]))
            sections.append(_run_diag_command(["netstat", "-rn"]))
        else:
            sections.append(_run_diag_command(["ipconfig", "/all"]))
        return "\n".join(sections)

    def _diagnostics_portal_text(self):
        """Портал KDE и PipeWire — от них зависит демонстрация экрана."""
        if not sys.platform.startswith("linux"):
            return "Не Linux: портал не используется.\n"
        sections = []
        sections.append(_run_diag_command(
            ["sh", "-c",
             "busctl --user list 2>/dev/null | grep -i portal || true"]
        ))
        sections.append(_run_diag_command(
            ["sh", "-c",
             "systemctl --user --no-pager --plain status "
             "xdg-desktop-portal xdg-desktop-portal-kde 2>&1 | head -60"]
        ))
        sections.append(_run_diag_command(
            ["sh", "-c",
             "(rpm -q xdg-desktop-portal xdg-desktop-portal-kde pipewire "
             "2>/dev/null || dpkg-query -W xdg-desktop-portal "
             "xdg-desktop-portal-kde pipewire 2>/dev/null) || true"]
        ))
        return "\n".join(sections)

    def _write_diagnostics_archive(self, zip_path):
        """Собирает zip с журналом и сведениями о системе."""
        try:
            qt_version = qVersion()
        except Exception:
            qt_version = "unknown"

        environment = [
            "ChatHub — диагностика",
            f"Версия ChatHub: {read_app_version(self.app_dir)}",
            f"Дата сбора: {time.strftime('%Y-%m-%d %H:%M:%S %Z')}",
            f"Python: {platform.python_version()} ({platform.python_implementation()})",
            f"Qt: {qt_version}",
            f"Платформа: {platform.platform()}",
            f"Архитектура: {platform.machine()}",
            f"Каталог приложения: {self.app_dir}",
            f"Каталог профилей: {self.base_data_path}",
            f"Журнал: {getattr(self, 'log_path', None) or LOG_PATH or '(нет)'}",
        ]
        media_action = getattr(self, "media_checkbox", None)
        if media_action is not None and hasattr(media_action, "isChecked"):
            environment.append(
                f"Камера и микрофон: {'включено' if media_action.isChecked() else 'выключено'}"
            )
        environment.append(
            f"Обход VPN: {'включён' if getattr(self, 'vpn_bypass_active', False) else 'выключен'}"
        )
        environment.extend([
            "",
            "Окружение:",
        ])
        for key in (
            "XDG_CURRENT_DESKTOP", "XDG_SESSION_DESKTOP", "XDG_SESSION_TYPE",
            "KDE_FULL_SESSION", "QT_QPA_PLATFORM", "WAYLAND_DISPLAY",
            "QT_QTWEBENGINE_CHROMIUM_FLAGS", "QTWEBENGINE_CHROMIUM_FLAGS",
        ):
            value = os.environ.get(key)
            environment.append(f"  {key}={value if value is not None else '(нет)'}")
        environment.append("")
        environment.append("Версия Plasma:")
        environment.append(_run_diag_command(["plasmashell", "--version"]))
        environment.append("Флаги Chromium:")
        environment.append(os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", "(нет)"))

        sections = {
            "system.txt": "\n".join(environment) + "\n",
            "profiles.txt": self._diagnostics_profiles_text(),
            "media.txt": self._diagnostics_media_text(),
            "screen.txt": self._diagnostics_screen_text(),
            "network.txt": self._diagnostics_network_text(),
            "portal.txt": self._diagnostics_portal_text(),
            "page.txt": _run_page_diagnostics(self._diagnostics_page()),
            "log.txt": _log_tail(getattr(self, "log_path", None) or LOG_PATH),
        }

        try:
            with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as archive:
                for name, text in sections.items():
                    archive.writestr(name, text)
        except OSError as exc:
            return False, f"Не удалось сохранить архив:\n{exc}"
        return True, zip_path

    def collect_diagnostics(self):
        """Сохраняет архив диагностики и предлагает открыть его папку."""
        default_dir = os.path.expanduser("~/Downloads")
        if not os.path.isdir(default_dir):
            default_dir = os.path.expanduser("~")
        default_name = os.path.join(
            default_dir,
            "ChatHub-diagnostics-" + time.strftime("%Y%m%d-%H%M%S") + ".zip",
        )
        file_path, _ = QFileDialog.getSaveFileName(
            self, "Сохранить диагностику", default_name, "Архив ZIP (*.zip)"
        )
        if not file_path:
            return None
        if not file_path.lower().endswith(".zip"):
            file_path += ".zip"

        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            ok, message = self._write_diagnostics_archive(file_path)
        finally:
            QApplication.restoreOverrideCursor()

        if not ok:
            QMessageBox.warning(self, "Диагностика", message)
            return None

        log_line(f"Диагностика сохранена: {file_path}")
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Information)
        box.setWindowTitle("Диагностика собрана")
        box.setText("Архив диагностики сохранён.")
        box.setInformativeText(
            f"{file_path}\n\n"
            "Отправьте этот файл разработчику. Внутри — журнал, сведения о "
            "звуковых устройствах, портале и состоянии страницы, без cookies "
            "и содержимого чатов."
        )
        open_button = box.addButton(
            "Открыть папку", QMessageBox.ButtonRole.ActionRole
        )
        box.addButton("Закрыть", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is open_button:
            QDesktopServices.openUrl(QUrl.fromLocalFile(
                os.path.dirname(file_path)
            ))
        return file_path

    def closeEvent(self, event):
        if hasattr(self, 'tray_icon') and QSystemTrayIcon.isSystemTrayAvailable():
            event.ignore()
            self.hide()
            self.sync_window_active_state(False)
        else:
            event.accept()

    def on_tray_activated(self, reason):
        if reason in (QSystemTrayIcon.ActivationReason.DoubleClick, QSystemTrayIcon.ActivationReason.Trigger):
            self.show_window()

    def show_window(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()
        self.sync_window_active_state(True)
        # Сбрасываем счетчик на текущей открытой вкладке при разворачивании окна
        if self.current_tab_id and self.current_tab_id in self.tab_buttons:
            btn = self.tab_buttons[self.current_tab_id]
            btn.setText(btn.property("base_text"))
            self.tab_unread_counts[self.current_tab_id] = 0

    def quit_app(self):
        # При выходе убираем маршруты обхода VPN, чтобы не менять сеть пользователя.
        if getattr(self, "vpn_bypass_active", False):
            self.set_vpn_bypass(False, silent=True)
        QApplication.quit()



def run_codec_check():
    """Проверяет поддержку H.264/AAC/HEVC/VP9/AV1 в текущем QtWebEngine.

    Используется как ``app.py --codec-check`` (в т.ч. установщиками и
    агентами на Windows/macOS) и в диагностике.
    """
    script = r"""
(function () {
  var v = document.createElement('video');
  return JSON.stringify({
    h264_aac: v.canPlayType('video/mp4; codecs="avc1.42E01E, mp4a.40.2"'),
    h264: v.canPlayType('video/mp4; codecs="avc1.42E01E"'),
    hevc: v.canPlayType('video/mp4; codecs="hvc1.1.6.L93.B0"'),
    vp9_opus: v.canPlayType('video/webm; codecs="vp9, opus"'),
    av1: v.canPlayType('video/mp4; codecs="av01.0.05M.08"')
  });
})()
"""
    page = QWebEnginePage()
    result = {}
    loop = QEventLoop()

    def finish(value):
        result["value"] = value
        loop.quit()

    def loaded(_ok=True):
        page.runJavaScript(script, finish)

    page.loadFinished.connect(loaded)
    page.setHtml("<!doctype html><html><body></body></html>")
    QTimer.singleShot(6000, loop.quit)
    loop.exec()
    try:
        page.deleteLater()
    except Exception:
        pass
    return result.get("value") or ""


def apply_app_style(app):
    """Нативное оформление: Breeze на Linux, Windows 11 / macOS на десктопе."""
    native_ui.apply_style(app)


if __name__ == "__main__":
    # Задаем имя программы в argv[0] для корректного определения WM_CLASS в Linux (X11/Wayland)
    sys.argv[0] = "chathub"

    # Журнал включаем до создания QApplication, чтобы в него попали и
    # предупреждения Qt при инициализации WebEngine.
    app_dir = os.path.dirname(os.path.abspath(__file__))
    configure_logging(app_dir)

    app = QApplication(sys.argv)

    apply_app_style(app)

    if "--codec-check" in sys.argv:
        codec_json = run_codec_check()
        print("CODECS " + (codec_json or "{}"), flush=True)
        supported = '"h264_aac":"probably"' in (codec_json or "")
        sys.exit(0 if supported else 2)

    if sys.platform == "win32" or is_portable_install(app_dir):
        # Портативная версия: настройки храним в своей папке.
        config_dir = os.path.join(portable_data_root(app_dir), "config")
        try:
            os.makedirs(config_dir, exist_ok=True)
        except OSError:
            pass
        _SETTINGS_PATH = os.path.join(config_dir, "ChatHub.ini")

    app_icon = create_chat_icon(app_dir)
    
    # Если запущен режим установки для Windows из setup_windows.bat
    if "--setup-windows" in sys.argv:
        sys.exit(0 if setup_windows_integration(app_dir) else 1)
    
    # Задаем имя приложения и привязку к .desktop файлу для панели задач Linux (KDE Plasma / GNOME) и Windows
    app.setApplicationName("chathub")
    app.setApplicationDisplayName("Chat Hub")
    app.setDesktopFileName("chathub")
    app.setQuitOnLastWindowClosed(False)
    
    # Проверка на уже запущенную копию приложения (Single Instance)
    # ВАЖНО: не называем переменную socket — это перекрывает модуль socket,
    # который использует VpnBypassManager для разрешения адресов.
    socket_name = "ChatHub_SingleInstance_Server"
    instance_socket = QLocalSocket()
    instance_socket.connectToServer(socket_name)
    if instance_socket.waitForConnected(500):
        # Если программа уже запущена (например, свернута в трей), отправляем ей команду развернуться и закрываем дубликат
        instance_socket.write(b"SHOW")
        instance_socket.waitForBytesWritten(500)
        instance_socket.disconnectFromServer()
        sys.exit(0)
        
    # Если это первая копия — создаем локальный сервер для прослушивания повторных кликов по иконке
    local_server = QLocalServer()
    QLocalServer.removeServer(socket_name)
    local_server.listen(socket_name)
    
    app.setWindowIcon(app_icon)
    
    window = ChatHubApp(app_icon)

    if sys.platform == "darwin":
        access_check = getattr(native_ui, "macos_screen_capture_allowed", None)
        allowed = access_check() if access_check else None
        state = (
            "разрешено"
            if allowed is True
            else "нет доступа"
            if allowed is False
            else "неизвестно"
        )
        log_line(f"ChatHub macOS Screen Recording: {state}")
        if allowed is False:
            request_access = getattr(
                native_ui, "macos_request_screen_capture", None
            )
            granted = request_access() if request_access else False
            log_line(
                "ChatHub macOS Screen Recording: системный запрос — "
                f"{'выдан' if granted else 'не выдан'}"
            )
    
    def on_new_instance_connected():
        client_connection = local_server.nextPendingConnection()
        if client_connection:
            client_connection.waitForReadyRead(500)
            window.show_window()
            client_connection.disconnectFromServer()
            
    local_server.newConnection.connect(on_new_instance_connected)
    
    window.show()
    sys.exit(app.exec())
