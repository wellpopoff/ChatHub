"""Графический установщик Chat Hub для Windows на PyQt6/Qt Widgets."""

from __future__ import annotations

import platform
import sys
from pathlib import Path

# Python embeddable использует изолированный sys.path (python312._pth),
# поэтому каталог скрипта не попадает туда автоматически.
_here = str(Path(__file__).resolve().parent)
if _here not in sys.path:
    sys.path.insert(0, _here)

from PyQt6.QtCore import QThread, QUrl, Qt, pyqtSignal
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QDesktopServices,
    QFont,
    QIcon,
    QKeySequence,
    QPixmap,
    QShortcut,
)
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QStyleFactory,
    QTableWidget,
    QTableWidgetItem,
    QTextBrowser,
    QVBoxLayout,
    QWizard,
    QWizardPage,
)

import installer_windows as core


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


class CheckWorker(QThread):
    result = pyqtSignal(object)
    error = pyqtSignal(str)

    def __init__(self, target: Path, parent=None):
        super().__init__(parent)
        self.target = target

    def run(self) -> None:  # noqa: D401
        try:
            self.result.emit(core.run_checks(self.target))
        except Exception as exc:  # noqa: BLE001
            self.error.emit(str(exc))


class DepsWorker(QThread):
    log = pyqtSignal(str)
    done = pyqtSignal(bool, str)

    def __init__(self, target: Path, parent=None):
        super().__init__(parent)
        self.target = target

    def run(self) -> None:  # noqa: D401
        try:
            core.install_dependencies(self.target, self.log.emit)
        except Exception as exc:  # noqa: BLE001
            self.log.emit(f"ОШИБКА: {exc}")
            self.done.emit(False, str(exc))
        else:
            self.done.emit(True, "")


class InstallWorker(QThread):
    log = pyqtSignal(str)
    progress = pyqtSignal(int, str)
    done = pyqtSignal(bool, str)

    def __init__(self, payload: Path, options: core.InstallOptions,
                 parent=None):
        super().__init__(parent)
        self.payload = payload
        self.options = options

    def run(self) -> None:  # noqa: D401
        try:
            version = core.perform_install(
                self.payload,
                self.options,
                self.log.emit,
                self.progress.emit,
            )
        except Exception as exc:  # noqa: BLE001
            self.log.emit(f"ОШИБКА: {exc}")
            self.done.emit(False, str(exc))
        else:
            self.done.emit(True, version)


class GuideDialog(QDialog):
    """Немодальное окно со встроенным руководством."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Справка — Chat Hub")
        self.resize(900, 700)
        layout = QVBoxLayout(self)
        browser = QTextBrowser(self)
        text = core.guide_text()
        if not text:
            text = (
                "# Справка не найдена\n\n"
                "В установщик не попал `GUIDE.md`. "
                "Пересоберите установщик из корня проекта."
            )
        try:
            browser.setMarkdown(text)
        except AttributeError:  # Qt < 5.14
            browser.setPlainText(text)
        layout.addWidget(browser)
        close = QPushButton("Закрыть", self)
        close.clicked.connect(self.close)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(close)
        layout.addLayout(row)


class WelcomePage(QWizardPage):
    def __init__(self, version: str, parent=None):
        super().__init__(parent)
        self.setTitle(f"Добро пожаловать в {core.APP_NAME}")
        self.setSubTitle(
            "Мастер установит или обновит Chat Hub, подготовит портативное "
            "окружение Python и создаст первый профиль."
        )
        layout = QVBoxLayout(self)
        layout.setSpacing(14)

        logo = QLabel()
        pixmap_path = core.assets_dir() / "chathub.png"
        if pixmap_path.exists():
            pixmap = QPixmap(str(pixmap_path))
            if not pixmap.isNull():
                logo.setPixmap(
                    pixmap.scaled(
                        96, 96,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
        logo.setAlignment(Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(logo)

        if core.runtime_bundle_path() is not None:
            runtime_text = (
                "Системный Python не требуется: Python 3.12, PyQt6/QtWebEngine "
                "и кодеки H.264/AAC уже включены в установщик — интернет при "
                "установке не нужен. Окружение будет распаковано в "
                "<code>runtime\\</code>."
            )
        else:
            runtime_text = (
                "Системный Python не требуется: установщик скачает Python 3.12 "
                "embeddable и PyQt6/QtWebEngine в папку <code>runtime\\</code> "
                "(нужен интернет)."
            )
        text = QLabel(
            f"<b>Версия:</b> {version}<br>"
            f"<b>Система:</b> {core.windows_title()}<br>"
            f"<b>Архитектура:</b> {platform.machine()}<br><br>"
            f"{runtime_text}<br><br>"
            "Можно выбрать режим с интеграцией в систему (ярлыки и запись "
            "удаления) или полностью портативный режим."
        )
        text.setWordWrap(True)
        layout.addWidget(text)
        layout.addStretch(1)


class LocationPage(QWizardPage):
    def __init__(self, default_target: Path, parent=None):
        super().__init__(parent)
        self.setTitle("Каталог установки")
        self.setSubTitle("Выберите папку, в которой будут программа, runtime "
                         "и данные профилей.")
        layout = QVBoxLayout(self)

        row = QHBoxLayout()
        self.path_edit = QLineEdit(str(default_target))
        self.path_edit.setMinimumWidth(420)
        browse = QPushButton("Обзор…")
        browse.clicked.connect(self._browse)
        row.addWidget(self.path_edit, 1)
        row.addWidget(browse)
        layout.addLayout(row)

        self.info = QLabel()
        self.info.setWordWrap(True)
        layout.addWidget(self.info)

        note = QLabel(
            "По умолчанию используется <code>%LOCALAPPDATA%\\ChatHub</code> — "
            "установка не требует прав администратора. Каталог в "
            "<code>C:\\Program Files</code> потребует UAC."
        )
        note.setWordWrap(True)
        layout.addWidget(note)
        layout.addStretch(1)

        self.path_edit.textChanged.connect(self._refresh_info)
        self._refresh_info()

    def _browse(self) -> None:
        start = str(self._target()) if self.path_edit.text().strip() else str(core.DEFAULT_TARGET)
        directory = QFileDialog.getExistingDirectory(
            self, "Каталог установки", start
        )
        if directory:
            self.path_edit.setText(directory)

    def _target(self) -> Path:
        text = self.path_edit.text().strip()
        return Path(text).expanduser() if text else Path()

    def _refresh_info(self) -> None:
        if not self.path_edit.text().strip():
            self.info.setText("Укажите каталог установки.")
            return
        target = self._target()
        if (target / "VERSION").exists():
            self.info.setText(
                f"Найдена установленная версия {core.read_version(target)} — "
                "файлы программы будут обновлены, профили сохранятся."
            )
        else:
            self.info.setText("Новая установка.")

    def validatePage(self) -> bool:  # noqa: N802
        if not self.path_edit.text().strip():
            QMessageBox.warning(self, "Каталог", "Укажите каталог установки.")
            return False
        target = self._target()
        if core.chathub_running(target):
            QMessageBox.warning(
                self, "Chat Hub запущен",
                "Закройте Chat Hub через меню трея → «Выход» и повторите.",
            )
            return False
        ok, message = core.validate_target(target)
        if not ok:
            QMessageBox.warning(self, "Каталог", message)
            return False
        wizard = self.wizard()
        if wizard is not None:
            wizard.target = target
        return True


class CheckPage(QWizardPage):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setTitle("Проверка системы")
        if core.runtime_bundle_path() is not None:
            subtitle = (
                "Установщик проверит Windows, PowerShell, место на диске и "
                "портативное окружение. Зависимости и кодеки уже в "
                "установщике — интернет не требуется."
            )
        else:
            subtitle = (
                "Установщик проверит Windows, PowerShell, интернет, место на "
                "диске и портативное окружение."
            )
        self.setSubTitle(subtitle)
        self._deps: list[core.Dependency] = []
        self._worker = None
        self._deps_worker = None
        self._checked_target: Path | None = None

        layout = QVBoxLayout(self)
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Компонент", "Состояние"])
        self.table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )
        self.table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionMode(
            QTableWidget.SelectionMode.NoSelection
        )
        layout.addWidget(self.table, 1)

        self.hint = QLabel()
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)

        row = QHBoxLayout()
        self.recheck_button = QPushButton("Проверить снова")
        self.recheck_button.clicked.connect(self.start_check)
        self.deps_button = QPushButton("Подготовить окружение")
        if core.runtime_bundle_path() is not None:
            self.deps_button.setToolTip(
                "Распаковать встроенные Python 3.12, PyQt6/QtWebEngine и "
                "кодеки в выбранный каталог (офлайн)"
            )
        else:
            self.deps_button.setToolTip(
                "Скачать Python 3.12 и PyQt6/QtWebEngine в выбранный каталог"
            )
        self.deps_button.clicked.connect(self.install_deps)
        row.addWidget(self.recheck_button)
        row.addWidget(self.deps_button)
        row.addStretch(1)
        layout.addLayout(row)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumHeight(120)
        self.log.setVisible(False)
        layout.addWidget(self.log)

    def initializePage(self) -> None:  # noqa: N802
        wizard = self.wizard()
        target = getattr(wizard, "target", core.DEFAULT_TARGET)
        if self._checked_target != target:
            self.start_check()

    def start_check(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        wizard = self.wizard()
        target = getattr(wizard, "target", core.DEFAULT_TARGET)
        self._checked_target = target
        self.recheck_button.setEnabled(False)
        self.hint.setText("Проверка…")
        self._worker = CheckWorker(target, self)
        self._worker.result.connect(self._show_deps)
        self._worker.error.connect(self._show_check_error)
        self._worker.finished.connect(
            lambda: self.recheck_button.setEnabled(True)
        )
        self._worker.start()

    def stop_workers(self) -> None:
        """Дожидается фоновых проверок перед закрытием мастера."""
        for worker in (self._worker, self._deps_worker):
            if worker is not None and worker.isRunning():
                worker.wait(30000)

    def deps_running(self) -> bool:
        return (
            self._deps_worker is not None and self._deps_worker.isRunning()
        )

    def _show_deps(self, deps) -> None:
        self._deps = deps or []
        self.table.setRowCount(len(self._deps))
        for row, dep in enumerate(self._deps):
            title = QTableWidgetItem(dep.title)
            title.setToolTip(dep.hint or dep.details)
            status = QTableWidgetItem(
                STATUS_TEXT.get(dep.status, dep.status)
            )
            status.setForeground(
                QBrush(STATUS_COLORS.get(dep.status, QColor("#546e7a")))
            )
            status.setToolTip(dep.details)
            self.table.setItem(row, 0, title)
            self.table.setItem(row, 1, status)
        missing = core.missing_required(self._deps)
        if missing:
            self.hint.setText(
                "Не готово: " + ", ".join(dep.title for dep in missing)
                + ". Нажмите «Подготовить окружение», если не хватает "
                  "Python/PyQt6."
            )
        else:
            self.hint.setText("Все обязательные компоненты на месте.")
        runtime = next(
            (dep for dep in self._deps if dep.key == "runtime"), None
        )
        self.deps_button.setEnabled(
            bool(runtime and runtime.status != "ok")
        )

    def _show_check_error(self, message: str) -> None:
        self._deps = []
        self.table.setRowCount(0)
        self.hint.setText(
            "Не удалось выполнить проверку системы: " + message
        )
        self.deps_button.setEnabled(False)

    def install_deps(self) -> None:
        if self._deps_worker is not None and self._deps_worker.isRunning():
            return
        wizard = self.wizard()
        target = getattr(wizard, "target", core.DEFAULT_TARGET)
        self.log.setVisible(True)
        self.log.clear()
        self.log.appendPlainText(f"Каталог: {target}")
        self.deps_button.setEnabled(False)
        self.recheck_button.setEnabled(False)
        self.hint.setText("Подготовка окружения…")
        self._deps_worker = DepsWorker(target, self)
        self._deps_worker.log.connect(self.log.appendPlainText)
        self._deps_worker.done.connect(self._deps_done)
        self._deps_worker.start()

    def _deps_done(self, ok: bool, error: str) -> None:
        self.deps_button.setEnabled(True)
        self.recheck_button.setEnabled(True)
        if not ok:
            self.hint.setText("Не удалось подготовить окружение: " + error)
        self.start_check()


class OptionsPage(QWizardPage):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setTitle("Режим, ярлыки и первый профиль")
        self.setSubTitle(
            "Интеграция добавляет ярлыки и запись удаления. Портативный "
            "режим не оставляет следов вне папки."
        )
        layout = QVBoxLayout(self)

        mode_group = QGroupBox("Режим установки")
        mode_layout = QVBoxLayout(mode_group)
        self.integrated = QRadioButton(
            "С интеграцией в систему — ярлыки на Рабочем столе и в меню Пуск, "
            "запись в «Программы и компоненты»"
        )
        self.portable = QRadioButton(
            "Портативная версия — только папка, без ярлыков и реестра"
        )
        self.integrated.setChecked(True)
        mode_layout.addWidget(self.integrated)
        mode_layout.addWidget(self.portable)
        layout.addWidget(mode_group)

        shortcuts_group = QGroupBox("Ярлыки")
        shortcuts_layout = QVBoxLayout(shortcuts_group)
        self.desktop_check = QCheckBox("Ярлык на Рабочем столе")
        self.desktop_check.setChecked(True)
        self.start_menu_check = QCheckBox("Ярлык в меню Пуск")
        self.start_menu_check.setChecked(True)
        shortcuts_layout.addWidget(self.desktop_check)
        shortcuts_layout.addWidget(self.start_menu_check)
        layout.addWidget(shortcuts_group)

        profile_group = QGroupBox("Первый профиль")
        profile_layout = QFormLayout(profile_group)
        self.profile_check = QCheckBox("Создать профиль при установке")
        self.profile_check.setChecked(True)
        self.profile_name = QLineEdit("Main")
        self.profile_services = QComboBox()
        self.profile_services.addItem("Телемост и MAX", "both")
        self.profile_services.addItem("Только Телемост", "yandex")
        self.profile_services.addItem("Только MAX", "max")
        profile_layout.addRow(self.profile_check)
        profile_layout.addRow("Имя профиля:", self.profile_name)
        profile_layout.addRow("Мессенджеры:", self.profile_services)
        layout.addWidget(profile_group)
        layout.addStretch(1)

        self.portable.toggled.connect(self._update_mode)
        self.profile_check.toggled.connect(self._update_mode)
        self._update_mode()

    def _update_mode(self) -> None:
        integrated = self.integrated.isChecked()
        self.desktop_check.setEnabled(integrated)
        self.start_menu_check.setEnabled(integrated)
        self.profile_name.setEnabled(self.profile_check.isChecked())
        self.profile_services.setEnabled(self.profile_check.isChecked())


class InstallPage(QWizardPage):
    def __init__(self, payload: Path, parent=None):
        super().__init__(parent)
        self.setTitle("Установка")
        self.setSubTitle("Установщик копирует файлы, готовит runtime и "
                         "создаёт ярлыки.")
        self.payload = payload
        self._worker = None
        self._started = False
        self._done = False
        self._version = ""

        layout = QVBoxLayout(self)
        self.status = QLabel("Ожидание…")
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        layout.addWidget(self.status)
        layout.addWidget(self.progress)
        layout.addWidget(self.log, 1)

    def isComplete(self) -> bool:  # noqa: N802
        return self._done

    def is_running(self) -> bool:
        return self._worker is not None and self._worker.isRunning()

    def initializePage(self) -> None:  # noqa: N802
        if self._started:
            return
        self._started = True
        wizard = self.wizard()
        target = getattr(wizard, "target", core.DEFAULT_TARGET)
        options_page = getattr(wizard, "options_page", None)
        portable = bool(
            options_page and options_page.portable.isChecked()
        )
        create_profile = bool(
            options_page and options_page.profile_check.isChecked()
        )
        options = core.InstallOptions(
            target=target,
            portable=portable,
            desktop_shortcut=bool(
                options_page and options_page.desktop_check.isChecked()
            ),
            start_menu_shortcut=bool(
                options_page and options_page.start_menu_check.isChecked()
            ),
            create_profile=create_profile,
            profile_name=(
                options_page.profile_name.text().strip()
                if options_page else "Main"
            ) or "Main",
            profile_services=(
                options_page.profile_services.currentData()
                if options_page else "both"
            ) or "both",
        )
        self.log.appendPlainText(f"Каталог: {target}")
        self._worker = InstallWorker(self.payload, options, self)
        self._worker.log.connect(self.log.appendPlainText)
        self._worker.progress.connect(self._on_progress)
        self._worker.done.connect(self._on_done)
        self._worker.start()

    def _on_progress(self, value: int, text: str) -> None:
        self.progress.setValue(value)
        self.status.setText(text)

    def _on_done(self, ok: bool, message: str) -> None:
        self._done = True
        self._version = message if ok else ""
        if ok:
            self.progress.setValue(100)
            self.status.setText(f"Готово: Chat Hub {message} установлен.")
        else:
            self.status.setText("Установка не завершена: " + message)
        self.completeChanged.emit()
        wizard = self.wizard()
        if wizard is not None:
            wizard.install_succeeded = ok
            wizard.install_error = "" if ok else message


class FinishPage(QWizardPage):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setTitle("Готово")
        self.setSubTitle("Установка завершена.")
        layout = QVBoxLayout(self)
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)
        self.launch_check = QCheckBox("Запустить Chat Hub")
        self.launch_check.setChecked(True)
        layout.addWidget(self.launch_check)
        self.open_folder_check = QCheckBox("Открыть папку установки")
        layout.addWidget(self.open_folder_check)
        layout.addStretch(1)

    def isComplete(self) -> bool:  # noqa: N802
        return True

    def initializePage(self) -> None:  # noqa: N802
        wizard = self.wizard()
        target = getattr(wizard, "target", core.DEFAULT_TARGET)
        ok = getattr(wizard, "install_succeeded", False)
        error = getattr(wizard, "install_error", "")
        if ok:
            self.summary.setText(
                f"Chat Hub {core.read_version(target)} установлен в:<br>"
                f"<b>{target}</b><br><br>"
                "Профили и настройки находятся в подпапке "
                "<code>UserData</code> и сохраняются при обновлении."
            )
            self.launch_check.setEnabled(True)
        else:
            self.summary.setText(
                "Установка не завершена.<br><br>" + (error or "")
            )
            self.launch_check.setEnabled(False)
        self.completeChanged.emit()


class ChatHubWizard(QWizard):
    def __init__(self, payload: Path, target: Path, parent=None):
        super().__init__(parent)
        self.payload = payload
        self.target = target
        self.install_succeeded = False
        self.install_error = ""
        self._guide = None

        self.setWindowTitle(f"{core.APP_NAME} — установка {core.read_version()}")
        self.setWizardStyle(QWizard.WizardStyle.ModernStyle)
        self.setOption(QWizard.WizardOption.NoBackButtonOnStartPage, True)
        self.setOption(QWizard.WizardOption.HaveHelpButton, True)
        self.resize(780, 620)

        icon_path = core.assets_dir() / "chathub.ico"
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))
        pixmap_path = core.assets_dir() / "chathub.png"
        if pixmap_path.exists():
            pixmap = QPixmap(str(pixmap_path))
            if not pixmap.isNull():
                self.setPixmap(
                    QWizard.WizardPixmap.LogoPixmap,
                    pixmap.scaled(
                        96,
                        96,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    ),
                )

        self.setButtonText(QWizard.WizardButton.NextButton, "Далее")
        self.setButtonText(QWizard.WizardButton.BackButton, "Назад")
        self.setButtonText(QWizard.WizardButton.CancelButton, "Отмена")
        self.setButtonText(QWizard.WizardButton.FinishButton, "Готово")
        self.setButtonText(QWizard.WizardButton.HelpButton, "Справка")
        self.helpRequested.connect(self.show_guide)
        QShortcut(
            QKeySequence.StandardKey.HelpContents, self,
            activated=self.show_guide,
        )

        self.welcome_page = WelcomePage(core.read_version())
        self.location_page = LocationPage(target)
        self.check_page = CheckPage()
        self.options_page = OptionsPage()
        self.install_page = InstallPage(payload)
        self.finish_page = FinishPage()

        self.setPage(0, self.welcome_page)
        self.setPage(1, self.location_page)
        self.setPage(2, self.check_page)
        self.setPage(3, self.options_page)
        self.setPage(4, self.install_page)
        self.setPage(5, self.finish_page)

    def show_guide(self) -> None:
        if self._guide is not None:
            self._guide.close()
        self._guide = GuideDialog(self)
        self._guide.finished.connect(
            lambda *_: setattr(self, "_guide", None)
        )
        self._guide.show()
        self._guide.raise_()
        self._guide.activateWindow()

    def accept(self) -> None:  # noqa: D401
        target = self.target
        launch = self.finish_page.launch_check.isChecked()
        open_folder = self.finish_page.open_folder_check.isChecked()
        super().accept()
        if launch and self.install_succeeded:
            core.launch_app(target)
        if open_folder and Path(target).exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(target)))

    def _install_running(self) -> bool:
        return self.install_page.is_running() or self.check_page.deps_running()

    def reject(self) -> None:  # noqa: D401
        if self._install_running():
            QMessageBox.information(
                self, "Установка",
                "Дождитесь завершения установки или подготовки окружения, "
                "чтобы не оставить половину файлов.",
            )
            return
        self.check_page.stop_workers()
        super().reject()

    def closeEvent(self, event) -> None:  # noqa: N802
        if self._install_running():
            QMessageBox.information(
                self, "Установка",
                "Дождитесь завершения установки или подготовки окружения, "
                "чтобы не оставить половину файлов.",
            )
            event.ignore()
            return
        self.check_page.stop_workers()
        super().closeEvent(event)


def run_wizard(payload_dir: Path, target: Path) -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    if sys.platform == "win32":
        available = QStyleFactory.keys()
        for name in ("windows11", "windowsvista"):
            if name in available:
                app.setStyle(name)
                break
    font = QFont()
    font.setPointSize(10)
    app.setFont(font)

    wizard = ChatHubWizard(Path(payload_dir), Path(target))
    wizard.show()
    return int(wizard.exec())


if __name__ == "__main__":
    # Собранный установщик должен поддерживать CLI-режимы
    # (--check, --auto) так же, как installer_windows.py.
    if len(sys.argv) > 1:
        sys.exit(core.main())
    sys.exit(
        run_wizard(
            payload_dir=core.payload_dir(),
            target=core.DEFAULT_TARGET,
        )
    )
