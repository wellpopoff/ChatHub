"""Нативный интерфейс Chat Hub для Windows 11 и macOS.

Модуль не содержит бизнес-логики: он строит стандартные виджеты Qt, которым
система сама даёт родное оформление (Windows 11 / macOS). Linux использует
ui_kde.py со стилем Breeze.

Общие элементы вкладок, справки и индикатора VPN переиспользуются из ui_kde:
они не зависят от KDE и работают на любой платформе.
"""

from __future__ import annotations

import sys

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QAction, QActionGroup, QKeySequence
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMenu,
    QStackedWidget,
    QStyle,
    QStyleFactory,
    QTabBar,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

# Переиспользуем платформонезависимые части нативного интерфейса.
from ui_kde import (
    ZOOM_PRESETS,
    _build_welcome_page,
    _step_zoom,
    add_tab,
    choose_desktop_media,
    macos_open_screen_capture_settings,
    macos_request_screen_capture,
    macos_screen_capture_allowed,
    reset_tabs,
    set_vpn_status,
    show_guide,
    update_autostart_action,
    update_view_mode_action,
    update_zoom_menu,
)

__all__ = [
    "add_tab",
    "apply_style",
    "build_native_ui",
    "choose_desktop_media",
    "macos_open_screen_capture_settings",
    "macos_request_screen_capture",
    "macos_screen_capture_allowed",
    "reset_tabs",
]


def apply_style(app):
    """Включает системное оформление Windows 11 / macOS без QSS."""
    if sys.platform == "win32":
        available = QStyleFactory.keys()
        for name in ("windows11", "windowsvista"):
            if name in available:
                app.setStyle(name)
                return
    # На macOS Qt сам использует нативный стиль и системное меню.


def _style_icon(widget, standard_pixmap):
    """Иконка из системной темы Windows/macOS."""
    return widget.style().standardIcon(standard_pixmap)


def _make_zoom_menu(window):
    """Подменю масштаба, совместимое с update_zoom_menu() из ui_kde."""
    zoom_menu = QMenu("Масштаб: 100%", window)
    window._zoom_menu = zoom_menu
    window._zoom_actions = {}

    zoom_in_action = QAction("Увеличить", window)
    zoom_in_action.triggered.connect(lambda: _step_zoom(window, 1))
    zoom_menu.addAction(zoom_in_action)

    zoom_out_action = QAction("Уменьшить", window)
    zoom_out_action.triggered.connect(lambda: _step_zoom(window, -1))
    zoom_menu.addAction(zoom_out_action)

    zoom_reset_action = QAction("Сбросить", window)
    zoom_reset_action.triggered.connect(lambda: window.set_browser_zoom(100))
    zoom_menu.addAction(zoom_reset_action)
    zoom_menu.addSeparator()

    zoom_group = QActionGroup(window)
    zoom_group.setExclusive(True)
    for zoom_value in ZOOM_PRESETS:
        zoom_action = QAction(f"{zoom_value}%", window)
        zoom_action.setCheckable(True)
        zoom_action.triggered.connect(
            lambda checked=False, value=zoom_value: window.set_browser_zoom(value)
        )
        zoom_group.addAction(zoom_action)
        zoom_menu.addAction(zoom_action)
        window._zoom_actions[zoom_value] = zoom_action
    return zoom_menu


def build_native_ui(window):
    """Строит нативные меню, панель инструментов, вкладки и статусбар."""
    window.setWindowTitle("Chat Hub")
    window.setMinimumSize(800, 600)

    central = QWidget()
    window.setCentralWidget(central)
    root = QVBoxLayout(central)
    root.setContentsMargins(0, 0, 0, 0)
    root.setSpacing(0)

    window.stacked_widget = QStackedWidget()
    window.empty_page = _build_welcome_page(window)
    window.stacked_widget.addWidget(window.empty_page)

    # --- Действия ---------------------------------------------------------
    # Без иконки: в строке меню Windows/macOS пункт показывается текстом,
    # иначе стиль оставляет только пиктограмму и подпись не видна.
    window.action_home = QAction("&Вернуться в чат", window)
    window.action_home.setToolTip("Вернуться на стартовую страницу текущего мессенджера")
    window.action_home.triggered.connect(window.go_home)

    window.action_new_profile = QAction(
        _style_icon(window, QStyle.StandardPixmap.SP_FileIcon),
        "Новый профиль", window
    )
    window.action_new_profile.setShortcut(QKeySequence.StandardKey.New)
    window.action_new_profile.setToolTip("Создать новый профиль")
    window.action_new_profile.triggered.connect(window.add_profile)

    window.action_delete_profile = QAction(
        _style_icon(window, QStyle.StandardPixmap.SP_TrashIcon),
        "Удалить профиль", window
    )
    window.action_delete_profile.setToolTip("Удалить профиль")
    window.action_delete_profile.triggered.connect(window.delete_profile)

    window.media_checkbox = QAction("Камера и микрофон", window)
    window.media_checkbox.setCheckable(True)
    window.media_checkbox.setChecked(False)
    window.media_checkbox.setToolTip(
        "Если включено — доступ к микрофону и камере разрешён. "
        "Если выключено — заблокирован."
    )
    window.media_checkbox.toggled.connect(window.on_media_toggled)

    window.notif_checkbox = QAction("Уведомления", window)
    window.notif_checkbox.setCheckable(True)
    window.notif_checkbox.setChecked(True)
    window.notif_checkbox.setToolTip(
        "Включить или отключить системные уведомления и звуковые индикаторы"
    )

    window.vpn_checkbox = QAction("Обход VPN", window)
    window.vpn_checkbox.setCheckable(True)
    window.vpn_checkbox.setChecked(False)
    window.vpn_checkbox.setToolTip(
        "Добавить маршруты в обход TUN/VPN для Яндекс Телемоста, MAX и VK.\n"
        "Потребуются права администратора (UAC / пароль macOS).\n"
        "Маршруты удаляются при выходе из приложения."
    )
    window.vpn_checkbox.toggled.connect(window.on_vpn_bypass_toggled)

    # --- Меню -------------------------------------------------------------
    menu_bar = window.menuBar()

    profile_menu = menu_bar.addMenu("&Профиль")
    profile_menu.addAction(window.action_new_profile)
    profile_menu.addAction(window.action_delete_profile)
    profile_menu.addSeparator()

    quit_action = QAction("Выход", window)
    quit_action.setShortcut(QKeySequence.StandardKey.Quit)
    quit_action.triggered.connect(window.quit_app)
    profile_menu.addAction(quit_action)

    # Отдельный пункт строки меню (как «Вернуться в чат» в ui_kde).
    # На macOS нативная строка меню показывает только выпадающие меню,
    # поэтому QAction добавляем внутрь отдельного верхнего меню.
    if sys.platform == "darwin":
        home_menu = menu_bar.addMenu("Вернуться в чат")
        home_menu.addAction(window.action_home)
    else:
        menu_bar.addAction(window.action_home)

    view_menu = menu_bar.addMenu("&Вид")

    window.action_desktop_view = QAction("Версия для &ПК", window)
    window.action_desktop_view.setCheckable(True)
    window.action_desktop_view.setChecked(
        bool(getattr(window, "desktop_view_mode", True))
    )
    window.action_desktop_view.triggered.connect(
        lambda checked=False: window.set_browser_view_mode(True)
    )
    view_menu.addAction(window.action_desktop_view)

    window.action_mobile_view = QAction("&Мобильная версия", window)
    window.action_mobile_view.setCheckable(True)
    window.action_mobile_view.setChecked(
        not bool(getattr(window, "desktop_view_mode", True))
    )
    window.action_mobile_view.triggered.connect(
        lambda checked=False: window.set_browser_view_mode(False)
    )
    view_menu.addAction(window.action_mobile_view)

    view_mode_group = QActionGroup(window)
    view_mode_group.setExclusive(True)
    view_mode_group.addAction(window.action_desktop_view)
    view_mode_group.addAction(window.action_mobile_view)

    view_menu.addSeparator()
    view_menu.addMenu(_make_zoom_menu(window))
    update_view_mode_action(window)
    update_zoom_menu(window)

    security_menu = menu_bar.addMenu("&Безопасность")
    security_menu.addAction(window.media_checkbox)
    security_menu.addAction(window.notif_checkbox)
    security_menu.addAction(window.vpn_checkbox)

    system_menu = menu_bar.addMenu("&Система")

    window.action_guide = QAction("&Справка", window)
    window.action_guide.setToolTip(
        "Подробная справка по Chat Hub для текущей операционной системы"
    )
    window.action_guide.triggered.connect(lambda: show_guide(window))
    system_menu.addAction(window.action_guide)

    system_menu.addSeparator()

    window.action_diagnostics = QAction(
        _style_icon(window, QStyle.StandardPixmap.SP_MessageBoxInformation),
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
        _style_icon(window, QStyle.StandardPixmap.SP_FileDialogDetailedView),
        "Открыть журнал", window
    )
    window.action_open_log.setToolTip("Открыть chathub.log в системном просмотрщике")
    window.action_open_log.triggered.connect(lambda *_: window.open_log_file())
    system_menu.addAction(window.action_open_log)

    window.action_open_user_folder = QAction(
        _style_icon(window, QStyle.StandardPixmap.SP_DirOpenIcon),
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
        "Запуск вместе с системой", window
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
        _style_icon(window, QStyle.StandardPixmap.SP_BrowserReload),
        "Проверить обновления…", window
    )
    window.action_check_updates.setToolTip(
        "Проверить новые версии Chat Hub в GitHub Releases"
    )
    window.action_check_updates.triggered.connect(
        lambda *_: window.check_updates(manual=True)
    )
    system_menu.addAction(window.action_check_updates)

    # Пункт обновления Chromium скрыт на Windows и macOS: сборки используют
    # зафиксированный QtWebEngine 6.7.2 с патчем кодеков H.264/AAC, а
    # pip-обновление заменило бы его на официальное колесо без кодеков.
    # Обновления Chromium выходят вместе с новой версией Chat Hub.

    # --- Панель инструментов ---------------------------------------------
    toolbar = QToolBar("Основная панель", window)
    toolbar.setObjectName("mainToolBar")
    toolbar.setIconSize(QSize(20, 20))
    toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
    toolbar.setMovable(False)
    window.addToolBar(Qt.ToolBarArea.TopToolBarArea, toolbar)

    toolbar.addAction(window.action_home)
    toolbar.addSeparator()
    toolbar.addAction(window.action_new_profile)
    toolbar.addAction(window.action_delete_profile)
    toolbar.addSeparator()
    toolbar.addAction(window.media_checkbox)
    toolbar.addAction(window.notif_checkbox)
    toolbar.addAction(window.vpn_checkbox)

    # При запуске панель скрыта: все действия доступны в меню.
    toolbar.setVisible(False)

    # --- Вкладки ----------------------------------------------------------
    tab_row = QWidget()
    tab_row_layout = QHBoxLayout(tab_row)
    tab_row_layout.setContentsMargins(8, 6, 8, 0)
    tab_row_layout.setSpacing(0)

    window._kde_tabbar = QTabBar()
    window._kde_tabbar.setExpanding(False)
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

    # --- Строка состояния и индикатор VPN ---------------------------------
    status_bar = window.statusBar()
    window.status_left = QLabel("Готово")
    status_bar.addWidget(window.status_left, 1)

    corner = QWidget()
    corner_layout = QHBoxLayout(corner)
    corner_layout.setContentsMargins(0, 0, 6, 0)
    corner_layout.setSpacing(4)

    window._vpn_status_icon = QLabel()
    window.vpn_status_label = QLabel("выкл")
    corner_layout.addWidget(window._vpn_status_icon)
    corner_layout.addWidget(window.vpn_status_label)

    status_bar.addPermanentWidget(corner)
    window._vpn_status_widget = corner
    set_vpn_status(window, "Обход VPN: выкл", "")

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
