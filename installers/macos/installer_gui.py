"""Графический установщик Chat Hub для macOS на PyQt6/Qt Widgets.

Использует ядро installer_macos.py. Мастер повторяет Linux-версию:
проверка системы, режим и каталог, первый профиль, установка, готово.
Встроенное руководство — docs/guides/MACOS.md (GUIDE.md).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from PyQt6.QtCore import QThread, Qt, QUrl, pyqtSignal
from PyQt6.QtGui import QColor, QDesktopServices, QFont, QIcon, QPixmap
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QTableWidget,
    QTableWidgetItem,
    QTextBrowser,
    QVBoxLayout,
    QWizard,
    QWizardPage,
)

import installer_macos as core


STATUS_COLORS = {
    "ok": QColor("#2e7d32"),
    "missing": QColor("#c62828"),
    "warn": QColor("#ef6c00"),
    "info": QColor("#546e7a"),
    "unknown": QColor("#546e7a"),
}

STATUS_TEXT = {
    "ok": "Готово",
    "missing": "Не найдено",
    "warn": "Внимание",
    "info": "Информация",
    "unknown": "Проверка…",
}

SERVICES = [
    ("Телемост и MAX", "both"),
    ("Только Телемост", "yandex"),
    ("Только MAX", "max"),
]


class CheckWorker(QThread):
    result = pyqtSignal(object)

    def __init__(self, target: Path, parent=None):
        super().__init__(parent)
        self.target = target

    def run(self) -> None:  # noqa: D401
        self.result.emit(core.run_checks(self.target))


class InstallWorker(QThread):
    log = pyqtSignal(str)
    progress = pyqtSignal(int, str)
    done = pyqtSignal(bool, str)

    def __init__(self, options: core.InstallOptions, parent=None):
        super().__init__(parent)
        self.options = options

    def run(self) -> None:  # noqa: D401
        try:
            version = core.perform_install(
                self.options,
                self.log.emit,
                self.progress.emit,
            )
        except Exception as exc:  # noqa: BLE001
            self.log.emit(f"ОШИБКА: {exc}")
            self.done.emit(False, str(exc))
        else:
            self.done.emit(True, version)


class WelcomePage(QWizardPage):
    def __init__(self, version: str, parent=None):
        super().__init__(parent)
        self.setTitle(f"Добро пожаловать в {core.APP_NAME}")
        self.setSubTitle(
            "Мастер проверит систему, установит или обновит Chat Hub и "
            "создаст первый профиль."
        )

        layout = QVBoxLayout(self)
        layout.setSpacing(14)

        logo = QLabel()
        icon_path = core.asset_path("chathub.png")
        if icon_path.exists():
            pixmap = QPixmap(str(icon_path))
            if not pixmap.isNull():
                logo.setPixmap(
                    pixmap.scaled(
                        96,
                        96,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
        logo.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(logo)

        heading = QLabel(f"{core.APP_NAME} {version}")
        font = QFont(heading.font())
        font.setBold(True)
        font.setPointSize(font.pointSize() + 8)
        heading.setFont(font)
        heading.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(heading)

        info = QLabel(
            f"<b>Система:</b> macOS {core.macos_version()}<br>"
            f"<b>Архитектура:</b> {core.sys_platform_machine()}<br>"
            f"<b>Свободное место:</b> {core.disk_free_text(Path.home())}"
        )
        info.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(info)

        note = QLabel(
            "Установщик работает от имени обычного пользователя и не требует "
            "Python или Homebrew: всё уже внутри приложения.<br><br>"
            "Профили и настройки в <code>~/Library/Application Support/ChatHub</code> "
            "при обновлении сохраняются."
        )
        note.setWordWrap(True)
        note.setEnabled(False)
        layout.addWidget(note)
        layout.addStretch(1)


class CheckPage(QWizardPage):
    def __init__(self, deps: list[core.Dependency], parent=None):
        super().__init__(parent)
        self.setTitle("Проверка системы")
        self.setSubTitle(
            "Проверяются macOS, Apple Silicon, файлы приложения, подпись, "
            "свободное место и кодеки видео H.264/AAC. "
            "Запущенный Chat Hub нужно закрыть."
        )

        self._deps = list(deps)
        self._checking = False
        self._worker: CheckWorker | None = None

        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Компонент", "Состояние", "Подробности"])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.table, 1)

        row = QHBoxLayout()
        self.recheck_button = QPushButton("Проверить снова")
        self.recheck_button.clicked.connect(self.recheck)
        row.addWidget(self.recheck_button)
        self.status_label = QLabel()
        row.addWidget(self.status_label, 1)
        layout.addLayout(row)

        self._fill(self._deps)

    def initializePage(self) -> None:
        self.recheck()

    def recheck(self) -> None:
        if self._checking:
            return
        self._checking = True
        self.recheck_button.setEnabled(False)
        self.status_label.setText("Проверка…")
        wizard = self.wizard()
        if wizard is not None:
            wizard.button(QWizard.WizardButton.NextButton).setEnabled(False)
        target = Path.home()
        if wizard is not None and hasattr(wizard, "location_page"):
            target = wizard.location_page.target()
        self._worker = CheckWorker(target, self)
        self._worker.result.connect(self._on_result)
        self._worker.finished.connect(self._worker.deleteLater)
        self._worker.start()

    def _on_result(self, deps: list[core.Dependency]) -> None:
        self._worker = None
        self._checking = False
        self._deps = list(deps)
        self._fill(self._deps)
        self.recheck_button.setEnabled(True)
        missing = core.missing_required(self._deps)
        if missing:
            self.status_label.setText(
                f"Не пройдено обязательных проверок: {len(missing)}"
            )
        else:
            self.status_label.setText("Все обязательные проверки пройдены.")
        self.completeChanged.emit()
        wizard = self.wizard()
        if wizard is not None:
            wizard.button(QWizard.WizardButton.NextButton).setEnabled(
                not missing and self.isComplete()
            )

    def _fill(self, deps: list[core.Dependency]) -> None:
        self.table.setRowCount(len(deps))
        for row, dep in enumerate(deps):
            title = QTableWidgetItem(dep.title)
            status = QTableWidgetItem(STATUS_TEXT.get(dep.status, dep.status))
            status.setForeground(STATUS_COLORS.get(dep.status, QColor("#000000")))
            details = QTableWidgetItem(dep.details)
            if dep.hint:
                details.setToolTip(dep.hint)
            self.table.setItem(row, 0, title)
            self.table.setItem(row, 1, status)
            self.table.setItem(row, 2, details)

    def isComplete(self) -> bool:
        if self._checking:
            return False
        return not core.missing_required(self._deps)


class LocationPage(QWizardPage):
    def __init__(self, portable_default: bool = False, parent=None):
        super().__init__(parent)
        self.setTitle("Режим и каталог")
        self.setSubTitle(
            "Интеграция — Chat Hub.app в Applications. Портативная версия — "
            "всё в одной папке, данные внутри, переносится целиком."
        )

        self._portable = portable_default
        self._updating = False

        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        self.integrated_radio = QRadioButton("С интеграцией в систему")
        layout.addWidget(self.integrated_radio)

        self.integrated_hint = QLabel()
        self.integrated_hint.setWordWrap(True)
        self.integrated_hint.setEnabled(False)
        layout.addWidget(self.integrated_hint)

        self.portable_radio = QRadioButton("Портативная версия")
        layout.addWidget(self.portable_radio)

        self.portable_hint = QLabel(
            "В выбранной папке будут <code>Chat Hub.app</code>, "
            "<code>Portable.command</code> и <code>data/</code>. "
            "Записей в /Applications и LaunchServices нет."
        )
        self.portable_hint.setWordWrap(True)
        self.portable_hint.setEnabled(False)
        layout.addWidget(self.portable_hint)

        form = QFormLayout()
        self.path_edit = QLineEdit()
        self.path_edit.setReadOnly(True)
        form.addRow("Папка:", self.path_edit)
        layout.addLayout(form)

        buttons = QHBoxLayout()
        self.choose_button = QPushButton("Выбрать папку…")
        self.choose_button.clicked.connect(self._choose_folder)
        buttons.addWidget(self.choose_button)
        buttons.addStretch(1)
        layout.addLayout(buttons)

        self.mode_note = QLabel()
        self.mode_note.setWordWrap(True)
        layout.addWidget(self.mode_note)
        layout.addStretch(1)

        self.integrated_radio.toggled.connect(self._on_mode_changed)
        self.portable_radio.toggled.connect(self._on_mode_changed)

        integration_dir = core.default_integration_dir()
        self._integrated_dir = (
            integration_dir
            if self._dir_writable(integration_dir)
            else core.integration_fallback_dir()
        )
        self._portable_dir = core.DEFAULT_PORTABLE_DIR

        if portable_default:
            self.portable_radio.setChecked(True)
        else:
            self.integrated_radio.setChecked(True)
        self._on_mode_changed()

    @staticmethod
    def _dir_writable(path: Path) -> bool:
        probe = path if path.exists() else path.parent
        return probe.exists() and os.access(probe, os.W_OK)

    def _on_mode_changed(self) -> None:
        if self._updating:
            return
        self._updating = True
        self._portable = self.portable_radio.isChecked()
        self.choose_button.setEnabled(self._portable)
        self.path_edit.setText(str(self.target()))
        self.mode_note.setText(self._note_text())
        self._updating = False
        self.completeChanged.emit()

    def _note_text(self) -> str:
        target = self.target()
        profiles = core.existing_profiles(self._portable, target)
        app = core.installed_app_path(target)
        version = core.read_app_version(app) if app.exists() else ""
        parts = []
        if version:
            parts.append(f"Найдена установленная версия {version} — будет обновлена.")
        if profiles:
            parts.append(
                "Профили сохранятся: " + ", ".join(profiles[:6]) +
                ("…" if len(profiles) > 6 else "")
            )
        if self._portable:
            parts.append(f"Данные: {target / 'data' / 'UserData'}")
        else:
            parts.append("Данные: ~/Library/Application Support/ChatHub/UserData")
        parts.append(f"Свободно: {core.disk_free_text(target)}")
        return "<br>".join(parts)

    def _choose_folder(self) -> None:
        start = str(self._portable_dir)
        selected = QFileDialog.getExistingDirectory(
            self, "Папка для портативного Chat Hub", start
        )
        if selected:
            self._portable_dir = Path(selected)
            self.path_edit.setText(str(self.target()))
            self.mode_note.setText(self._note_text())
            self.completeChanged.emit()

    def target(self) -> Path:
        if self._portable:
            return Path(self._portable_dir).expanduser()
        return Path(self._integrated_dir).expanduser()

    def is_portable(self) -> bool:
        return self._portable

    def validatePage(self) -> bool:
        ok, message = core.validate_target(self.target(), self.is_portable())
        if not ok:
            QMessageBox.warning(self, "Каталог не подходит", message)
            return False
        return True


class ProfilePage(QWizardPage):
    def __init__(self, location_page: LocationPage, parent=None):
        super().__init__(parent)
        self._location = location_page
        self.setTitle("Первый профиль")
        self.setSubTitle(
            "Профиль изолирует cookies, localStorage, IndexedDB и кэш. "
            "Можно пропустить и создать профиль при первом запуске."
        )

        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        self.create_check = QCheckBox("Создать профиль сейчас")
        self.create_check.toggled.connect(self._update_enabled)
        layout.addWidget(self.create_check)

        form = QFormLayout()
        self.name_edit = QLineEdit("Main")
        form.addRow("Имя профиля:", self.name_edit)
        self.services_combo = QComboBox()
        for title, _value in SERVICES:
            self.services_combo.addItem(title)
        form.addRow("Мессенджеры:", self.services_combo)
        layout.addLayout(form)

        self.note = QLabel()
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        layout.addStretch(1)

    def initializePage(self) -> None:
        target = self._location.target()
        profiles = core.existing_profiles(
            self._location.is_portable(), target
        )
        if profiles:
            self.create_check.setChecked(False)
            self.note.setText(
                "Уже есть профили: " + ", ".join(profiles) +
                ". Новый профиль создавать не обязательно."
            )
        else:
            self.create_check.setChecked(True)
            self.note.setText("Профилей пока нет — мастер создаст первый.")
        self._update_enabled()

    def _update_enabled(self) -> None:
        enabled = self.create_check.isChecked()
        self.name_edit.setEnabled(enabled)
        self.services_combo.setEnabled(enabled)

    def profile_name(self) -> str:
        return self.name_edit.text().strip() or "Main"

    def services(self) -> str:
        index = self.services_combo.currentIndex()
        if 0 <= index < len(SERVICES):
            return SERVICES[index][1]
        return "both"

    def wants_profile(self) -> bool:
        return self.create_check.isChecked()


class InstallPage(QWizardPage):
    def __init__(
        self,
        location_page: LocationPage,
        profile_page: ProfilePage,
        parent=None,
    ):
        super().__init__(parent)
        self._location = location_page
        self._profile = profile_page
        self._worker: InstallWorker | None = None
        self._started = False
        self._ok = False
        self.installed_version = ""

        self.setTitle("Установка")
        self.setSubTitle("Копирование Chat Hub.app, проверка подписи и данных.")

        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        self.status_label = QLabel("Подготовка…")
        layout.addWidget(self.status_label)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        layout.addWidget(self.progress)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        layout.addWidget(self.log, 1)
        self.retry_button = QPushButton("Повторить установку")
        self.retry_button.setVisible(False)
        self.retry_button.clicked.connect(self._retry)
        layout.addWidget(self.retry_button)

    def isComplete(self) -> bool:
        return self._ok

    def initializePage(self) -> None:
        if self._started:
            return
        self._started = True
        self._begin()

    def _options(self) -> core.InstallOptions:
        return core.InstallOptions(
            target=self._location.target(),
            portable=self._location.is_portable(),
            create_profile=self._profile.wants_profile(),
            profile_name=self._profile.profile_name(),
            profile_services=self._profile.services(),
        )

    def _begin(self) -> None:
        self._ok = False
        self.retry_button.setVisible(False)
        self.completeChanged.emit()
        self.progress.setValue(0)
        self.log.clear()
        self.status_label.setText("Установка…")
        wizard = self.wizard()
        if wizard is not None:
            wizard.button(QWizard.WizardButton.BackButton).setEnabled(False)
            wizard.button(QWizard.WizardButton.NextButton).setEnabled(False)
        self._worker = InstallWorker(self._options(), self)
        self._worker.log.connect(self.log.appendPlainText)
        self._worker.progress.connect(self._on_progress)
        self._worker.done.connect(self._on_done)
        self._worker.finished.connect(self._worker.deleteLater)
        self._worker.start()

    def _retry(self) -> None:
        if self._worker is not None:
            return
        self._started = True
        self._begin()

    def _on_progress(self, value: int, text: str) -> None:
        self.progress.setValue(value)
        self.status_label.setText(text)

    def _on_done(self, ok: bool, detail: str) -> None:
        self._worker = None
        wizard = self.wizard()
        if ok:
            self._ok = True
            self.installed_version = detail
            self.status_label.setText(f"Chat Hub {detail} установлен.")
            self.progress.setValue(100)
            self.completeChanged.emit()
            if wizard is not None:
                wizard.button(QWizard.WizardButton.NextButton).setEnabled(True)
        else:
            self.status_label.setText("Установка не завершена.")
            self.log.appendPlainText("ОШИБКА: " + detail)
            self.retry_button.setVisible(True)
            self._started = False
            if wizard is not None:
                wizard.button(QWizard.WizardButton.BackButton).setEnabled(True)
            QMessageBox.critical(self, "Ошибка установки", detail)


class FinishPage(QWizardPage):
    def __init__(
        self,
        location_page: LocationPage,
        install_page: InstallPage,
        parent=None,
    ):
        super().__init__(parent)
        self._location = location_page
        self._install = install_page
        self.setTitle("Готово")

        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        self.summary.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        layout.addWidget(self.summary)

        buttons = QHBoxLayout()
        self.launch_button = QPushButton("Запустить Chat Hub")
        self.launch_button.clicked.connect(self._launch)
        buttons.addWidget(self.launch_button)
        self.open_button = QPushButton("Открыть папку установки")
        self.open_button.clicked.connect(self._open_folder)
        buttons.addWidget(self.open_button)
        buttons.addStretch(1)
        layout.addLayout(buttons)

        self.codec_status = QLabel()
        self.codec_status.setWordWrap(True)
        self.codec_status.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        layout.addWidget(self.codec_status)

        self.tcc = QLabel(
            "<b>Разрешения macOS.</b> При первом звонке разрешите микрофон, "
            "камеру и запись экрана: <b>System Settings → Privacy &amp; "
            "Security</b>. После изменения разрешений перезапустите Chat Hub."
        )
        self.tcc.setWordWrap(True)
        layout.addWidget(self.tcc)
        layout.addStretch(1)

    def initializePage(self) -> None:
        target = self._location.target()
        portable = self._location.is_portable()
        version = self._install.installed_version or core.read_app_version(
            core.installed_app_path(target)
        )
        if portable:
            mode = (
                "Запуск: <code>Portable.command</code> в этой папке. "
                "Папку можно перенести целиком."
            )
        else:
            mode = (
                "Запуск: Launchpad/Spotlight → <b>Chat Hub</b> или "
                f"<code>open \"{core.installed_app_path(target)}\"</code>."
            )
        data_root = core.default_data_root(portable, target)
        self.summary.setText(
            f"<b>Chat Hub {version}</b> установлен в:<br>"
            f"<code>{target}</code><br><br>"
            f"{mode}<br>"
            f"Профили и настройки: <code>{data_root}</code> — сохраняются "
            "при обновлении."
        )
        installed_app = core.installed_app_path(target)
        if installed_app.exists():
            codec_result = core.run_app_codec_check(installed_app)
            if codec_result.supported:
                self.codec_status.setText(
                    "<b>Кодеки видео:</b> H.264/AAC поддерживаются — "
                    "видео MP4 в MAX/Телемосте будет воспроизводиться."
                )
            else:
                self.codec_status.setText(
                    "<b>Внимание: кодеки H.264/AAC не поддерживаются.</b> "
                    "Видео MP4 в MAX/Телемосте может не воспроизводиться. "
                    "Проверьте сборку с патчем кодеков Qt 6.7.2."
                )
        else:
            self.codec_status.setText("")
        self.launch_button.setEnabled(
            installed_app.exists()
            or (portable and (target / "Portable.command").exists())
        )
        wizard = self.wizard()
        if wizard is not None:
            wizard.setButtonText(QWizard.WizardButton.FinishButton, "Готово")

    def _launch(self) -> None:
        target = self._location.target()
        if core.launch_app(target, self._location.is_portable()):
            self.launch_button.setEnabled(False)
            self.launch_button.setText("Chat Hub запущен")

    def _open_folder(self) -> None:
        target = self._location.target()
        path = target if self._location.is_portable() else target
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))


class _InstallerGuideDialog(QDialog):
    """Подробное руководство по программе, встроенное в установщик."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Справка — Chat Hub")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.setMinimumSize(680, 520)
        self.resize(920, 760)

        layout = QVBoxLayout(self)
        browser = QTextBrowser(self)
        browser.setOpenExternalLinks(True)
        browser.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        browser.document().setDocumentMargin(18)
        text = core.guide_text()
        if text:
            try:
                browser.setMarkdown(text)
            except Exception:
                browser.setPlainText(text)
        else:
            browser.setPlainText(
                "Файл руководства не найден в установщике.\n\n"
                "Он должен лежать в Resources/Setup.app или рядом с "
                "installer_gui.py как GUIDE.md."
            )
        layout.addWidget(browser, 1)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Close, parent=self
        )
        buttons.button(QDialogButtonBox.StandardButton.Close).setText("Закрыть")
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)


class ChatHubWizard(QWizard):
    def __init__(self, version: str, portable_default: bool = False):
        super().__init__()
        self._guide_dialog = None
        self.setWindowTitle(f"Установка {core.APP_NAME}")
        icon_path = core.asset_path("chathub.png")
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))
        self.setWizardStyle(QWizard.WizardStyle.ModernStyle)
        self.setOption(QWizard.WizardOption.NoBackButtonOnStartPage, True)
        self.setButtonText(QWizard.WizardButton.NextButton, "Далее")
        self.setButtonText(QWizard.WizardButton.BackButton, "Назад")
        self.setButtonText(QWizard.WizardButton.CancelButton, "Отмена")
        self.setButtonText(QWizard.WizardButton.FinishButton, "Готово")
        self.setOption(QWizard.WizardOption.HaveHelpButton, True)
        self.setButtonText(QWizard.WizardButton.HelpButton, "Справка")
        self.helpRequested.connect(self._show_guide)
        self.resize(900, 640)

        self.welcome_page = WelcomePage(version)
        # Кодеки проверяются в фоновом CheckWorker (initializePage -> recheck),
        # чтобы запуск окна мастера не задерживался на несколько секунд.
        self.check_page = CheckPage(core.run_checks(include_codecs=False))
        self.location_page = LocationPage(portable_default)
        self.profile_page = ProfilePage(self.location_page)
        self.install_page = InstallPage(self.location_page, self.profile_page)
        self.finish_page = FinishPage(self.location_page, self.install_page)

        for page in (
            self.welcome_page,
            self.check_page,
            self.location_page,
            self.profile_page,
            self.install_page,
            self.finish_page,
        ):
            self.addPage(page)

    def _show_guide(self) -> None:
        if self._guide_dialog is not None:
            try:
                self._guide_dialog.show()
                self._guide_dialog.raise_()
                self._guide_dialog.activateWindow()
                return
            except RuntimeError:
                self._guide_dialog = None
        self._guide_dialog = _InstallerGuideDialog(self)
        self._guide_dialog.finished.connect(
            lambda *_: setattr(self, "_guide_dialog", None)
        )
        self._guide_dialog.show()


def run_wizard(version: str, portable_default: bool = False) -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("ChatHubSetup")
    app.setApplicationDisplayName(f"Установка {core.APP_NAME}")
    wizard = ChatHubWizard(version, portable_default)
    wizard.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(run_wizard(core.read_app_version(core.find_payload_app())))
