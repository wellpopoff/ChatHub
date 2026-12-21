"""Нативный интерфейс Chat Hub для KDE Plasma 6 (только Linux).

Модуль не содержит бизнес-логики: он строит стандартные виджеты Qt/Breeze,
а всю работу выполняет ChatHubApp из app.py.
"""

from __future__ import annotations

import os
import subprocess
import sys

from PyQt6.QtCore import QIdentityProxyModel, QModelIndex, QSize, Qt
from PyQt6.QtGui import (QAction, QActionGroup, QFont, QIcon, QKeySequence,
                         QPalette, QTextCursor)
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QListView,
    QMenu,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QSizePolicy,
    QStackedWidget,
    QStyleFactory,
    QTabBar,
    QTabWidget,
    QTextBrowser,
    QToolBar,
    QVBoxLayout,
    QWidget,
)


def macos_screen_capture_allowed():
    """True/False — есть ли у приложения доступ к записи экрана; None — не macOS."""
    if sys.platform != "darwin":
        return None
    try:
        import ctypes

        cg = ctypes.CDLL(
            "/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics"
        )
        func = cg.CGPreflightScreenCaptureAccess
        func.restype = ctypes.c_bool
        return bool(func())
    except Exception:  # noqa: BLE001
        return None


def macos_request_screen_capture():
    """Показывает системный запрос доступа к записи экрана (macOS)."""
    if sys.platform != "darwin":
        return False
    try:
        import ctypes

        cg = ctypes.CDLL(
            "/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics"
        )
        func = cg.CGRequestScreenCaptureAccess
        func.restype = ctypes.c_bool
        return bool(func())
    except Exception:  # noqa: BLE001
        return False


def macos_open_screen_capture_settings():
    """Открывает System Settings → Privacy & Security → Screen Recording."""
    if sys.platform != "darwin":
        return False
    try:
        subprocess.Popen(
            [
                "open",
                "x-apple.systempreferences:com.apple.preference.security"
                "?Privacy_ScreenCapture",
            ]
        )
        return True
    except OSError:
        return False


def _macos_screen_capture_hint():
    return (
        "Нет доступа к записи экрана.\n\n"
        "Откройте System Settings → Privacy & Security → "
        "Screen & System Audio Recording, включите Chat Hub и полностью "
        "перезапустите приложение (Cmd+Q)."
    )

# Уровни масштаба браузера: 100% — базовый масштаб выбранного режима.
ZOOM_PRESETS = (50, 67, 75, 80, 90, 100, 110, 125, 150, 175, 200)


def _ensure_icon_theme():
    """Гарантирует наличие темы иконок Breeze даже вне сеанса Plasma."""
    if QIcon.themeName():
        return

    paths = list(QIcon.themeSearchPaths())
    for path in (
        os.path.expanduser("~/.local/share/icons"),
        os.path.expanduser("~/.icons"),
        "/usr/local/share/icons",
        "/usr/share/icons",
    ):
        if path not in paths:
            paths.append(path)
    QIcon.setThemeSearchPaths(paths)

    window_color = QApplication.palette().color(QPalette.ColorRole.Window)
    QIcon.setThemeName("breeze-dark" if window_color.lightness() < 128 else "breeze")


def _icon(*names):
    """Возвращает первую доступную иконку Breeze из списка имён."""
    for name in names:
        icon = QIcon.fromTheme(name)
        if not icon.isNull():
            return icon
    return QIcon()


def apply_style(app):
    """Нативная настройка стиля: Breeze, системный шрифт и палитра KDE."""
    _ensure_icon_theme()
    # Не навязываем стиль, если Plasma уже выбрала его сама (например, Kvantum).
    current_style = app.style().objectName().lower()
    if current_style in ("", "fusion") and "Breeze" in QStyleFactory.keys():
        app.setStyle("Breeze")
    # Никаких QSS и принудительных шрифтов: всё берётся из настроек Plasma.


def _strip_service_prefix(text):
    """Убирает эмодзи из подписи вкладки: их заменяют иконки Breeze."""
    for prefix in ("🎥 ", "💬 ", "🛡 ", "🔔 ", "🎤 "):
        text = text.replace(prefix, "")
    return text


class KdeTabHandle:
    """Адаптер вкладки QTabBar под интерфейс, который ожидает ChatHubApp.

    Логика приложения работает с объектом вкладки как с кнопкой:
    setText(), setChecked() и property(). Здесь эти вызовы переносятся
    на нативный QTabBar.
    """

    def __init__(self, window, tab_id, base_text, profile, messenger, messenger_name):
        self._window = window
        self._tabbar = window._kde_tabbar
        self._tab_id = tab_id
        self._base_text = base_text
        self._profile = profile
        self._messenger = messenger
        self._messenger_name = messenger_name
        self._checked = False

    def _index(self):
        for index in range(self._tabbar.count()):
            if self._tabbar.tabData(index) == self._tab_id:
                return index
        return -1

    def setText(self, text):
        index = self._index()
        if index >= 0:
            self._tabbar.setTabText(index, text)

    def text(self):
        index = self._index()
        return self._tabbar.tabText(index) if index >= 0 else ""

    def property(self, name):
        return {
            "base_text": self._base_text,
            "tab_id": self._tab_id,
            "profile_name": self._profile,
            "messenger_name": self._messenger_name,
        }.get(name)

    def setChecked(self, checked):
        self._checked = bool(checked)
        if not checked:
            return
        index = self._index()
        if index < 0 or index == self._tabbar.currentIndex():
            return
        was_blocked = self._tabbar.blockSignals(True)
        self._tabbar.setCurrentIndex(index)
        self._tabbar.blockSignals(was_blocked)

    def isChecked(self):
        return self._checked


def reset_tabs(window):
    """Очищает нативный список вкладок перед перестройкой профилей."""
    tabbar = window._kde_tabbar
    was_blocked = tabbar.blockSignals(True)
    while tabbar.count():
        tabbar.removeTab(0)
    tabbar.blockSignals(was_blocked)
    window.tab_buttons.clear()


def add_tab(window, tab_id, text, profile, messenger, messenger_name):
    """Добавляет вкладку в QTabBar и возвращает адаптер для логики приложения."""
    display_text = _strip_service_prefix(text)
    icon = _icon("camera-web") if messenger == "yandex" else _icon("internet-web-browser")

    index = window._kde_tabbar.addTab(icon, display_text)
    window._kde_tabbar.setTabData(index, tab_id)
    window._kde_tabbar.setTabToolTip(
        index, f"{messenger_name} — профиль «{profile}»"
    )

    handle = KdeTabHandle(
        window, tab_id, display_text, profile, messenger, messenger_name
    )
    window.tab_buttons[tab_id] = handle
    return handle


def _vpn_status_short(text):
    """Короткая подпись для правого угла строки меню."""
    if "ошибка" in text:
        return "ошибка"
    if (
        "не найдены" in text
        or "не применены" in text
        or "сеть изменилась" in text
    ):
        return "внимание"
    if "включ" in text:
        return "вкл"
    if "Настройка" in text or "⏳" in text:
        return "настройка"
    return "выкл"


def set_vpn_status(window, text, color):
    """Обновляет индикатор VPN справа в строке меню."""
    clean_text = text
    for prefix in ("🛡 ", "⚠ ", "⏳ "):
        clean_text = clean_text.replace(prefix, "")
    short_text = _vpn_status_short(text)

    icon_name = "security-low"
    if color == "#22c55e":
        icon_name = "security-high"
    elif color == "#f59e0b":
        icon_name = "dialog-warning"
    elif color == "#ef4444":
        icon_name = "dialog-error"

    icon_label = getattr(window, "_vpn_status_icon", None)
    text_label = getattr(window, "vpn_status_label", None)
    if icon_label is not None:
        icon_label.setPixmap(_icon(icon_name).pixmap(16, 16))
        icon_label.setToolTip(clean_text)
    if text_label is not None:
        text_label.setText(short_text)
        text_label.setToolTip(clean_text)
    corner = getattr(window, "_vpn_status_widget", None)
    if corner is not None:
        corner.setToolTip(clean_text)


def _build_welcome_page(window):
    page = QWidget()
    page.setObjectName("emptyPage")

    outer = QVBoxLayout(page)
    outer.setContentsMargins(40, 40, 40, 40)
    outer.addStretch(1)

    content = QVBoxLayout()
    content.setSpacing(12)
    content.setAlignment(Qt.AlignmentFlag.AlignCenter)

    icon_label = QLabel()
    icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    icon_label.setPixmap(_icon("internet-web-browser", "applications-internet").pixmap(64, 64))
    content.addWidget(icon_label)

    title = QLabel("Добро пожаловать в Chat Hub")
    title.setAlignment(Qt.AlignmentFlag.AlignCenter)
    title_font = QFont(title.font())
    title_font.setPointSize(title_font.pointSize() + 6)
    title_font.setBold(True)
    title.setFont(title_font)
    content.addWidget(title)

    subtitle = QLabel(
        "Добавьте профиль, чтобы открыть Яндекс Телемост и MAX в одном окне."
    )
    subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
    subtitle.setWordWrap(True)
    content.addWidget(subtitle)

    action = QPushButton(_icon("list-add"), "Создать профиль")
    action.clicked.connect(window.add_profile)
    content.addWidget(action, 0, Qt.AlignmentFlag.AlignCenter)

    outer.addLayout(content)
    outer.addStretch(1)
    return page


class _DesktopMediaProxy(QIdentityProxyModel):
    """Добавляет иконки источника к модели Qt WebEngine."""

    def __init__(self, icon, parent=None):
        super().__init__(parent)
        self._icon = icon

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        if role == Qt.ItemDataRole.DecorationRole:
            return self._icon
        value = super().data(index, role)
        if role == Qt.ItemDataRole.DisplayRole and not str(value or "").strip():
            return "(без названия)"
        return value


class _DesktopMediaDialog(QDialog):
    """Нативный выбор экрана или окна для демонстрации в звонке."""

    def __init__(self, window, request):
        super().__init__(window)
        self._request = request
        self.setWindowTitle("Поделиться экраном")
        self.setModal(True)
        self.setMinimumSize(640, 420)
        self.resize(760, 520)

        layout = QVBoxLayout(self)

        heading = QLabel("Выберите, что демонстрировать")
        heading_font = QFont(heading.font())
        heading_font.setBold(True)
        heading_font.setPointSize(heading_font.pointSize() + 2)
        heading.setFont(heading_font)
        layout.addWidget(heading)

        if sys.platform == "darwin":
            hint_text = _macos_screen_capture_hint()
        else:
            hint_text = (
                "Не удалось получить список экранов и окон.\n\n"
                "На Wayland проверьте, что установлены и работают "
                "xdg-desktop-portal, xdg-desktop-portal-kde и PipeWire. "
                "После установки перезайдите в сеанс KDE. "
                "Также можно временно попробовать сеанс X11."
            )
        self._empty_hint = QLabel(hint_text)
        self._empty_hint.setWordWrap(True)
        self._empty_hint.setEnabled(False)
        self._empty_hint.setVisible(False)
        self._empty_hint_logged = False
        layout.addWidget(self._empty_hint)

        self._settings_button = QPushButton("Открыть настройки…")
        self._settings_button.setVisible(False)
        self._settings_button.clicked.connect(macos_open_screen_capture_settings)
        layout.addWidget(self._settings_button)

        self._tabs = QTabWidget()
        layout.addWidget(self._tabs, 1)

        self._screen_view = self._add_source_tab(
            "Экраны",
            request.screensModel(),
            _icon("video-display", "computer"),
        )
        self._window_view = self._add_source_tab(
            "Окна",
            request.windowsModel(),
            _icon("window", "preferences-system-windows"),
        )
        for source_model in (request.screensModel(), request.windowsModel()):
            source_model.rowsInserted.connect(lambda *_: self._update_empty_hint())
            source_model.rowsRemoved.connect(lambda *_: self._update_empty_hint())
            source_model.modelReset.connect(self._update_empty_hint)
            source_model.layoutChanged.connect(self._update_empty_hint)
        self._update_empty_hint()
        self._tabs.currentChanged.connect(self._on_tab_changed)
        if (
            request.screensModel().rowCount() == 0
            and request.windowsModel().rowCount() > 0
        ):
            self._tabs.setCurrentIndex(1)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel,
            parent=self,
        )
        self._share_button = buttons.button(QDialogButtonBox.StandardButton.Ok)
        self._share_button.setText("Поделиться")
        self._share_button.setDefault(True)
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Отмена")
        buttons.accepted.connect(self._accept_selection)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self._update_share_button()

    def _update_empty_hint(self):
        empty = (
            self._request.screensModel().rowCount() == 0
            and self._request.windowsModel().rowCount() == 0
        )
        self._empty_hint.setVisible(empty)
        self._settings_button.setVisible(empty and sys.platform == "darwin")
        if empty and not self._empty_hint_logged:
            session_type = os.environ.get("XDG_SESSION_TYPE", "unknown")
            allowed = macos_screen_capture_allowed()
            print(
                "ChatHub: Qt WebEngine вернул пустой список источников экрана "
                f"(session={session_type}, screen_access={allowed})",
                flush=True,
            )
            self._empty_hint_logged = True
        elif not empty:
            self._empty_hint_logged = False

    def _add_source_tab(self, title, model, icon):
        container = QWidget()
        container_layout = QVBoxLayout(container)
        container_layout.setContentsMargins(0, 0, 0, 0)
        container_layout.setSpacing(0)

        view = QListView()
        view.setViewMode(QListView.ViewMode.IconMode)
        view.setIconSize(QSize(48, 48))
        view.setGridSize(QSize(220, 110))
        view.setResizeMode(QListView.ResizeMode.Adjust)
        view.setMovement(QListView.Movement.Static)
        view.setWordWrap(True)
        view.setUniformItemSizes(False)
        view.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        view.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        view.doubleClicked.connect(self._accept_selection)

        proxy = _DesktopMediaProxy(icon, view)
        proxy.setSourceModel(model)
        view.setModel(proxy)
        view.selectionModel().currentChanged.connect(
            lambda *args: self._update_share_button()
        )
        container_layout.addWidget(view, 1)

        empty_label = QLabel("Нет доступных источников")
        empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_label.setEnabled(False)
        container_layout.addWidget(empty_label)

        self._tabs.addTab(container, title)

        def refresh():
            count = model.rowCount()
            tab_index = self._tabs.indexOf(container)
            if tab_index >= 0:
                self._tabs.setTabText(tab_index, f"{title} ({count})")
            view.setVisible(count > 0)
            empty_label.setVisible(count == 0)
            if count and not view.currentIndex().isValid():
                view.setCurrentIndex(proxy.index(0, 0))
            self._update_share_button()

        model.rowsInserted.connect(lambda *args: refresh())
        model.rowsRemoved.connect(lambda *args: refresh())
        model.modelReset.connect(refresh)
        model.layoutChanged.connect(refresh)
        refresh()
        return view

    def _active_view(self):
        if self._tabs.currentIndex() == 1:
            return self._window_view
        return self._screen_view

    def _current_source_index(self):
        view = self._active_view()
        index = view.currentIndex()
        if not index.isValid():
            return QModelIndex()
        return view.model().mapToSource(index)

    def _update_share_button(self):
        if not hasattr(self, "_share_button"):
            return
        self._share_button.setEnabled(self._current_source_index().isValid())

    def _on_tab_changed(self, _index):
        self._update_share_button()
        self._active_view().setFocus()

    def _accept_selection(self, *_args):
        if self._current_source_index().isValid():
            self.accept()

    def selection(self):
        index = self._current_source_index()
        if not index.isValid():
            return None
        if self._tabs.currentIndex() == 1:
            return ("window", index)
        return ("screen", index)


def _is_wayland_portal_request(request):
    """True, если источник выбирает xdg-desktop-portal, а не сам Qt.

    На Wayland Qt WebEngine не перечисляет реальные экраны и окна: Chromium
    отдаёт ровно по одному фиктивному источнику каждого типа, а конкретный
    экран/окно пользователь выбирает в системном диалоге портала
    (см. QTBUG-140239 и BaseCapturerPipeWire::GetSourceList). Показывать
    такой список в собственном диалоге бессмысленно.
    """
    if (
        os.environ.get("XDG_SESSION_TYPE", "").lower() != "wayland"
        and not os.environ.get("WAYLAND_DISPLAY")
    ):
        return False
    return (
        request.screensModel().rowCount() <= 1
        and request.windowsModel().rowCount() <= 1
    )


class _WaylandMediaTypeDialog(QDialog):
    """Выбор «экран или окно» перед системным диалогом портала KDE."""

    def __init__(self, window):
        super().__init__(window)
        self.setWindowTitle("Поделиться экраном")
        self.setModal(True)
        self.setMinimumWidth(460)

        layout = QVBoxLayout(self)

        heading = QLabel("Что нужно показать?")
        heading_font = QFont(heading.font())
        heading_font.setBold(True)
        heading_font.setPointSize(heading_font.pointSize() + 2)
        heading.setFont(heading_font)
        layout.addWidget(heading)

        self._screen_radio = QRadioButton("Весь экран")
        self._window_radio = QRadioButton("Отдельное окно")
        self._screen_radio.setChecked(True)
        layout.addWidget(self._screen_radio)
        layout.addWidget(self._window_radio)

        hint = QLabel(
            "В сеансе Wayland конкретный экран или окно выбирается "
            "в системном диалоге KDE — он откроется следующим шагом."
        )
        hint.setWordWrap(True)
        hint.setEnabled(False)
        layout.addWidget(hint)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel,
            parent=self,
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Далее")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Отмена")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def selection(self):
        return "screen" if self._screen_radio.isChecked() else "window"


def choose_desktop_media(window, request):
    """Показывает выбор источника вместо автоматической демонстрации экрана 0."""
    existing = getattr(window, "_desktop_media_dialog", None)
    if existing is not None:
        try:
            if existing.isVisible():
                existing.raise_()
                existing.activateWindow()
                request.cancel()
                return
        except RuntimeError:
            pass

    if sys.platform == "darwin" and macos_screen_capture_allowed() is False:
        print("ChatHub: нет доступа macOS к записи экрана", flush=True)
        box = QMessageBox(window)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle("Нет доступа к экрану")
        box.setText(_macos_screen_capture_hint())
        settings_button = box.addButton(
            "Открыть настройки", QMessageBox.ButtonRole.ActionRole
        )
        box.addButton("Отмена", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is settings_button:
            macos_open_screen_capture_settings()
        request.cancel()
        return

    try:
        print(
            "ChatHub desktop media: "
            f"screens={request.screensModel().rowCount()} "
            f"windows={request.windowsModel().rowCount()}",
            flush=True,
        )
    except Exception:  # noqa: BLE001
        pass

    if _is_wayland_portal_request(request):
        # Списки Qt на Wayland фиктивные: сначала уточняем тип источника,
        # затем портал сам покажет реальные экраны или окна.
        dialog = _WaylandMediaTypeDialog(window)
        window._desktop_media_dialog = dialog
        try:
            accepted = dialog.exec() == QDialog.DialogCode.Accepted
            kind = dialog.selection() if accepted else None
        finally:
            window._desktop_media_dialog = None

        if kind is None:
            request.cancel()
            return

        if kind == "screen":
            index = request.screensModel().index(0, 0)
            if index.isValid():
                request.selectScreen(index)
            else:
                request.cancel()
        else:
            index = request.windowsModel().index(0, 0)
            if index.isValid():
                request.selectWindow(index)
            else:
                request.cancel()
        return

    dialog = _DesktopMediaDialog(window, request)
    window._desktop_media_dialog = dialog
    try:
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        selection = dialog.selection() if accepted else None
    finally:
        window._desktop_media_dialog = None

    if selection is None:
        request.cancel()
        return

    kind, index = selection
    if not index.isValid():
        request.cancel()
    elif kind == "screen":
        request.selectScreen(index)
    else:
        request.selectWindow(index)


def _guide_candidates(window):
    """Где искать GUIDE.md (установленное приложение, .app, исходники)."""
    app_dir = getattr(window, "app_dir", None)
    if not app_dir:
        app_dir = os.path.dirname(os.path.abspath(__file__))
    candidates = [
        os.path.join(app_dir, "GUIDE.md"),
        os.path.join(app_dir, "USER_GUIDE.md"),
    ]
    if getattr(sys, "frozen", False):
        base = getattr(sys, "_MEIPASS", None)
        if base:
            candidates.insert(0, os.path.join(base, "GUIDE.md"))
        exe_dir = os.path.dirname(sys.executable)
        candidates.extend([
            os.path.join(exe_dir, "..", "Resources", "GUIDE.md"),
            os.path.join(exe_dir, "..", "Resources", "USER_GUIDE.md"),
        ])
    return candidates


def guide_text(window):
    """Читает платформенное руководство; пустая строка, если файла нет."""
    for path in _guide_candidates(window):
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as handle:
                text = handle.read().strip()
        except OSError:
            continue
        if text:
            return text
    return ""


class _GuideDialog(QDialog):
    """Немодальное полное руководство по программе для текущей ОС."""

    def __init__(self, window):
        super().__init__(window)
        self.setWindowTitle("Справка — Chat Hub")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.setMinimumSize(680, 520)
        self.resize(920, 760)

        layout = QVBoxLayout(self)
        browser = QTextBrowser(self)
        browser.setOpenExternalLinks(True)
        browser.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        browser.document().setDocumentMargin(18)
        text = guide_text(window)
        if text:
            try:
                browser.setMarkdown(text)
            except Exception:
                browser.setPlainText(text)
        else:
            browser.setPlainText(
                "Файл руководства GUIDE.md не найден.\n\n"
                "Он устанавливается вместе с приложением; при необходимости "
                "переустановите Chat Hub или обратитесь к USER_GUIDE.md."
            )
        browser.moveCursor(QTextCursor.MoveOperation.Start)
        layout.addWidget(browser, 1)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Close, parent=self
        )
        buttons.button(QDialogButtonBox.StandardButton.Close).setText("Закрыть")
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)


def show_guide(window):
    """Открывает полное руководство или поднимает уже открытое окно."""
    existing = getattr(window, "_guide_dialog", None)
    if existing is not None:
        try:
            existing.show()
            existing.raise_()
            existing.activateWindow()
            return
        except RuntimeError:
            pass
    dialog = _GuideDialog(window)
    window._guide_dialog = dialog
    dialog.finished.connect(lambda *_: setattr(window, "_guide_dialog", None))
    dialog.show()


def update_autostart_action(window):
    """Обновляет галочку «Запуск вместе с системой» по фактическому состоянию."""
    action = getattr(window, "action_autostart", None)
    if action is None:
        return
    state_fn = getattr(window, "is_autostart_enabled", None)
    enabled = bool(state_fn()) if callable(state_fn) else False
    action.blockSignals(True)
    action.setChecked(enabled)
    action.blockSignals(False)


def update_view_mode_action(window):
    """Обновляет галочки «Версия для ПК» / «Мобильная версия»."""
    desktop_action = getattr(window, "action_desktop_view", None)
    mobile_action = getattr(window, "action_mobile_view", None)
    if desktop_action is None or mobile_action is None:
        return
    desktop = bool(getattr(window, "desktop_view_mode", True))
    desktop_action.setChecked(desktop)
    mobile_action.setChecked(not desktop)


def update_zoom_menu(window):
    """Обновляет заголовок меню масштаба и отметку текущего уровня."""
    percent = int(round(float(getattr(window, "browser_zoom", 1.0)) * 100))
    menu = getattr(window, "_zoom_menu", None)
    if menu is not None:
        menu.setTitle(f"Масштаб: {percent}%")
    for value, action in getattr(window, "_zoom_actions", {}).items():
        action.setChecked(value == percent)


def _step_zoom(window, direction):
    current = float(getattr(window, "browser_zoom", 1.0)) * 100.0
    if direction > 0:
        candidates = [value for value in ZOOM_PRESETS if value > current + 0.01]
        target = candidates[0] if candidates else ZOOM_PRESETS[-1]
    else:
        candidates = [value for value in ZOOM_PRESETS if value < current - 0.01]
        target = candidates[-1] if candidates else ZOOM_PRESETS[0]
    window.set_browser_zoom(target)


def build_native_ui(window):
    """Строит нативные меню, панель инструментов, вкладки и индикатор VPN."""
    _ensure_icon_theme()
    window.setWindowTitle("Chat Hub")
    window.setMinimumSize(800, 600)

    central = QWidget()
    central.setObjectName("centralWidget")
    window.setCentralWidget(central)

    root = QVBoxLayout(central)
    root.setContentsMargins(0, 0, 0, 0)
    root.setSpacing(0)

    window.stacked_widget = QStackedWidget()
    window.empty_page = _build_welcome_page(window)
    window.stacked_widget.addWidget(window.empty_page)

    # --- Действия ---------------------------------------------------------
    window.action_home = QAction(_icon("go-home"), "&Вернуться в чат", window)
    window.action_home.setToolTip("Вернуться на стартовую страницу текущего мессенджера")
    window.action_home.triggered.connect(window.go_home)

    window.action_return_chat = QAction("&Вернуться в чат", window)
    window.action_return_chat.setToolTip(
        "Вернуться на стартовую страницу текущего мессенджера"
    )
    window.action_return_chat.triggered.connect(window.go_home)

    window.action_new_profile = QAction(_icon("list-add"), "Новый профиль", window)
    window.action_new_profile.setToolTip("Создать новый профиль")
    window.action_new_profile.triggered.connect(window.add_profile)

    window.action_delete_profile = QAction(_icon("edit-delete"), "Удалить профиль", window)
    window.action_delete_profile.setToolTip("Удалить профиль")
    window.action_delete_profile.triggered.connect(window.delete_profile)

    # Совместимость с остальным кодом приложения.
    window.btn_home = window.action_home
    window.btn_add_profile = window.action_new_profile
    window.btn_del_profile = window.action_delete_profile

    window.media_checkbox = QAction(
        _icon("audio-input-microphone"), "Камера и микрофон", window
    )
    window.media_checkbox.setCheckable(True)
    window.media_checkbox.setChecked(False)
    window.media_checkbox.setToolTip(
        "Если включено — доступ к микрофону и камере разрешён. "
        "Если выключено — заблокирован."
    )
    window.media_checkbox.toggled.connect(window.on_media_toggled)

    window.notif_checkbox = QAction(_icon("notifications"), "Уведомления", window)
    window.notif_checkbox.setCheckable(True)
    window.notif_checkbox.setChecked(True)
    window.notif_checkbox.setToolTip(
        "Включить или отключить системные уведомления и звуковые индикаторы"
    )

    window.vpn_checkbox = QAction(_icon("security-high"), "Обход VPN", window)
    window.vpn_checkbox.setCheckable(True)
    window.vpn_checkbox.setChecked(False)
    window.vpn_checkbox.setToolTip(
        "Добавить маршруты в обход TUN/VPN для Яндекс Телемоста, MAX и VK.\n"
        "Потребуются права администратора (pkexec/sudo на Linux).\n"
        "Маршруты удаляются при выходе из приложения."
    )
    window.vpn_checkbox.toggled.connect(window.on_vpn_bypass_toggled)

    # --- Меню -------------------------------------------------------------
    menu_bar = window.menuBar()

    profile_menu = menu_bar.addMenu("&Настройки профиля")
    profile_menu.addAction(window.action_new_profile)
    profile_menu.addAction(window.action_delete_profile)
    profile_menu.addSeparator()

    quit_action = QAction(_icon("application-exit"), "Выход", window)
    quit_action.setShortcut(QKeySequence.StandardKey.Quit)
    quit_action.triggered.connect(window.quit_app)
    profile_menu.addAction(quit_action)

    # Кликабельный пункт строки меню, без выпадающего списка.
    menu_bar.addAction(window.action_return_chat)

    display_menu = menu_bar.addMenu("Настройки &отображения")
    display_menu.setToolTip("Режим и масштаб активного профиля")

    window.action_desktop_view = QAction("Версия для &ПК", window)
    window.action_desktop_view.setCheckable(True)
    window.action_desktop_view.setChecked(
        bool(getattr(window, "desktop_view_mode", True))
    )
    window.action_desktop_view.triggered.connect(
        lambda checked=False: window.set_browser_view_mode(True)
    )
    display_menu.addAction(window.action_desktop_view)

    window.action_mobile_view = QAction("&Мобильная версия", window)
    window.action_mobile_view.setCheckable(True)
    window.action_mobile_view.setChecked(
        not bool(getattr(window, "desktop_view_mode", True))
    )
    window.action_mobile_view.triggered.connect(
        lambda checked=False: window.set_browser_view_mode(False)
    )
    display_menu.addAction(window.action_mobile_view)

    view_mode_group = QActionGroup(window)
    view_mode_group.setExclusive(True)
    view_mode_group.addAction(window.action_desktop_view)
    view_mode_group.addAction(window.action_mobile_view)

    display_menu.addSeparator()

    window._zoom_menu = QMenu("Масштаб: 100%", window)
    window._zoom_actions = {}

    zoom_in_action = QAction("Увеличить", window)
    zoom_in_action.triggered.connect(lambda: _step_zoom(window, 1))
    window._zoom_menu.addAction(zoom_in_action)

    zoom_out_action = QAction("Уменьшить", window)
    zoom_out_action.triggered.connect(lambda: _step_zoom(window, -1))
    window._zoom_menu.addAction(zoom_out_action)

    zoom_reset_action = QAction("Сбросить", window)
    zoom_reset_action.triggered.connect(lambda: window.set_browser_zoom(100))
    window._zoom_menu.addAction(zoom_reset_action)
    window._zoom_menu.addSeparator()

    zoom_group = QActionGroup(window)
    zoom_group.setExclusive(True)
    for zoom_value in ZOOM_PRESETS:
        zoom_action = QAction(f"{zoom_value}%", window)
        zoom_action.setCheckable(True)
        zoom_action.triggered.connect(
            lambda checked=False, value=zoom_value: window.set_browser_zoom(value)
        )
        zoom_group.addAction(zoom_action)
        window._zoom_menu.addAction(zoom_action)
        window._zoom_actions[zoom_value] = zoom_action

    display_menu.addMenu(window._zoom_menu)
    update_view_mode_action(window)
    update_zoom_menu(window)

    security_menu = menu_bar.addMenu("Настройки &безопасности")
    security_menu.addAction(window.media_checkbox)
    security_menu.addAction(window.notif_checkbox)
    security_menu.addAction(window.vpn_checkbox)

    system_menu = menu_bar.addMenu("&Система")
    system_menu.setToolTip("Справка, диагностика и обслуживание приложения")

    window.action_guide = QAction("&Справка", window)
    window.action_guide.setToolTip(
        "Подробная справка по Chat Hub для текущей операционной системы"
    )
    window.action_guide.triggered.connect(lambda: show_guide(window))
    system_menu.addAction(window.action_guide)

    system_menu.addSeparator()

    window.action_diagnostics = QAction(
        _icon("tools-report-bug", "help-diagnostic", "help-about"),
        "Собрать диагностику…", window
    )
    window.action_diagnostics.setShortcut(QKeySequence("Ctrl+Shift+D"))
    window.action_diagnostics.setToolTip(
        "Сохранить ZIP с журналом, сведениями о звуке, сети, портале "
        "и состоянии активной страницы"
    )
    window.action_diagnostics.triggered.connect(
        lambda *_: window.collect_diagnostics()
    )
    system_menu.addAction(window.action_diagnostics)

    window.action_open_log = QAction(
        _icon("text-x-generic", "document-open"), "Открыть журнал", window
    )
    window.action_open_log.setToolTip("Открыть chathub.log в системном просмотрщике")
    window.action_open_log.triggered.connect(lambda *_: window.open_log_file())
    system_menu.addAction(window.action_open_log)

    window.action_open_user_folder = QAction(
        _icon("folder-open", "document-open-folder", "document-open"),
        "Открыть папку пользователя", window
    )
    window.action_open_user_folder.setToolTip(
        "Открыть папку с данными профилей (UserData) в файловом менеджере"
    )
    window.action_open_user_folder.triggered.connect(
        lambda *_: window.open_user_folder()
    )
    system_menu.addAction(window.action_open_user_folder)

    system_menu.addSeparator()
    window.action_autostart = QAction(
        _icon("system-run", "preferences-system"), "Запуск вместе с системой", window
    )
    window.action_autostart.setCheckable(True)
    window.action_autostart.setToolTip(
        "Запускать Chat Hub при входе в систему (автозагрузка)"
    )
    window.action_autostart.triggered.connect(
        lambda checked=False: window.set_autostart(bool(checked))
    )
    system_menu.addAction(window.action_autostart)
    system_menu.aboutToShow.connect(
        lambda: update_autostart_action(window)
    )
    update_autostart_action(window)
    system_menu.addSeparator()
    window.action_check_updates = QAction(
        _icon("system-software-update", "software-update-available"),
        "Проверить обновления…", window
    )
    window.action_check_updates.setToolTip(
        "Проверить новые версии Chat Hub в GitHub Releases"
    )
    window.action_check_updates.triggered.connect(
        lambda *_: window.check_updates(manual=True)
    )
    system_menu.addAction(window.action_check_updates)
    # Пункт обновления Chromium на Linux скрыт: PySide6/QtWebEngine системный.

    # --- Панель инструментов ---------------------------------------------
    toolbar = QToolBar("Основная панель", window)
    toolbar.setObjectName("mainToolBar")
    toolbar.setIconSize(QSize(22, 22))
    toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
    window.addToolBar(Qt.ToolBarArea.TopToolBarArea, toolbar)

    toolbar.addAction(window.action_home)
    toolbar.addSeparator()
    toolbar.addAction(window.action_new_profile)
    toolbar.addAction(window.action_delete_profile)
    toolbar.addSeparator()

    spacer = QWidget(toolbar)
    spacer.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
    toolbar.addWidget(spacer)

    toolbar.addAction(window.media_checkbox)
    toolbar.addAction(window.notif_checkbox)
    toolbar.addAction(window.vpn_checkbox)

    # При запуске панель скрыта: все её действия уже есть в меню.
    toolbar.setVisible(False)

    # --- Вкладки ----------------------------------------------------------
    tab_row = QWidget()
    tab_row_layout = QHBoxLayout(tab_row)
    tab_row_layout.setContentsMargins(8, 6, 8, 0)
    tab_row_layout.setSpacing(0)

    window._kde_tabbar = QTabBar()
    window._kde_tabbar.setExpanding(False)
    window._kde_tabbar.setDrawBase(False)
    window._kde_tabbar.setElideMode(Qt.TextElideMode.ElideRight)
    window._kde_tabbar.setUsesScrollButtons(True)
    window._kde_tabbar.setMovable(False)
    window._kde_tabbar.setTabsClosable(False)
    window._kde_tabbar.currentChanged.connect(
        lambda index: _on_current_tab_changed(window, index)
    )

    tab_row_layout.addWidget(window._kde_tabbar)
    tab_row_layout.addStretch(1)
    root.addWidget(tab_row)
    root.addWidget(window.stacked_widget, 1)

    # --- Индикатор VPN справа в строке меню -------------------------------
    corner = QWidget()
    corner_layout = QHBoxLayout(corner)
    bar_height = menu_bar.sizeHint().height() or 30
    vertical_margin = max(0, (bar_height - 16) // 2)
    corner_layout.setContentsMargins(2, vertical_margin, 6, vertical_margin)
    corner_layout.setSpacing(3)

    window._vpn_status_icon = QLabel()
    window.vpn_status_label = QLabel("выкл")
    corner_layout.addWidget(window._vpn_status_icon)
    corner_layout.addWidget(window.vpn_status_label)

    menu_bar.setCornerWidget(corner, Qt.Corner.TopRightCorner)
    window._vpn_status_widget = corner
    set_vpn_status(window, "🛡 Обход VPN: выкл", "#94a3b8")

    # На этой ветке QButtonGroup/горизонтальный layout не используются.
    window.profile_button_group = None
    window.profiles_layout = None


def _on_current_tab_changed(window, index):
    if index < 0:
        return
    tab_id = window._kde_tabbar.tabData(index)
    if not tab_id or "_" not in tab_id:
        return
    messenger, profile = tab_id.split("_", 1)
    window.switch_tab(messenger, profile)
