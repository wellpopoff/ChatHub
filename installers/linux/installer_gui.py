"""Графический установщик Chat Hub для Linux на PySide6/Qt Widgets."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QThread, Signal, Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QFont, QIcon, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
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

import installer_linux as core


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
    result = Signal(object)

    def run(self) -> None:  # noqa: D401
        self.result.emit(core.run_checks())


class DepsWorker(QThread):
    log = Signal(str)
    done = Signal(bool)

    def __init__(self, packages: list[str], parent=None):
        super().__init__(parent)
        self.packages = packages

    def run(self) -> None:  # noqa: D401
        ok = core.install_packages(self.packages, self.log.emit)
        self.done.emit(ok)


class InstallWorker(QThread):
    log = Signal(str)
    progress = Signal(int, str)
    done = Signal(bool, str)

    def __init__(self, payload: Path, options: core.InstallOptions, parent=None):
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


class WelcomePage(QWizardPage):
    def __init__(self, payload: Path, version: str, parent=None):
        super().__init__(parent)
        self.setTitle(f"Добро пожаловать в {core.APP_NAME}")
        self.setSubTitle(
            "Мастер проверит систему, при необходимости установит зависимости, "
            "обновит или установит приложение и создаст первый профиль."
        )

        layout = QVBoxLayout(self)
        layout.setSpacing(14)

        logo = QLabel()
        pixmap_path = core.asset_path("chathub.png")
        if pixmap_path.exists():
            pixmap = QPixmap(str(pixmap_path))
            if not pixmap.isNull():
                logo.setPixmap(pixmap.scaled(96, 96, Qt.AspectRatioMode.KeepAspectRatio,
                                             Qt.TransformationMode.SmoothTransformation))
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
            f"<b>Система:</b> {core.os_title()}<br>"
            f"<b>Сеанс:</b> {core.session_type()}<br>"
            f"<b>Пакетный менеджер:</b> {core.package_manager() or 'не найден'}"
        )
        info.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(info)

        note = QLabel(
            "Установщик работает от имени обычного пользователя. Приложение "
            "ставится в домашний каталог, системные пакеты при необходимости "
            "ставятся через pkexec (графический запрос пароля).<br><br>"
            "Профили в <code>UserData</code> при обновлении сохраняются."
        )
        note.setWordWrap(True)
        note.setEnabled(False)
        layout.addWidget(note)
        layout.addStretch(1)


class CheckPage(QWizardPage):
    def __init__(self, payload: Path, deps: list[core.Dependency], parent=None):
        super().__init__(parent)
        self.setTitle("Проверка системы")
        self.setSubTitle(
            "Установщик проверяет Python, PySide6/Qt WebEngine, venv, портал KDE "
            "и PipeWire. Недостающие пакеты можно поставить здесь же."
        )

        self._deps = list(deps)
        self._checked = False
        self._required_ok = False
        self._worker: CheckWorker | None = None
        self._deps_worker: DepsWorker | None = None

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

        buttons = QHBoxLayout()
        self.recheck_button = QPushButton("Проверить снова")
        self.recheck_button.clicked.connect(self.recheck)
        buttons.addWidget(self.recheck_button)
        self.fix_button = QPushButton("Установить недостающие пакеты")
        self.fix_button.clicked.connect(self.install_missing)
        buttons.addWidget(self.fix_button)
        buttons.addStretch(1)
        layout.addLayout(buttons)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumHeight(140)
        self.log.setPlaceholderText("Здесь будет вывод установки пакетов.")
        layout.addWidget(self.log)

        self._fill_table()
        self._update_fix_button()

    def initializePage(self) -> None:
        if not self._checked:
            self.recheck()
        else:
            self._update_complete()

    def isComplete(self) -> bool:
        return self._required_ok

    def _fill_table(self) -> None:
        self.table.setRowCount(len(self._deps))
        for row, dep in enumerate(self._deps):
            name = QTableWidgetItem(dep.title)
            status = QTableWidgetItem(STATUS_TEXT.get(dep.status, dep.status))
            details_text = dep.details
            if dep.hint:
                details_text = f"{details_text}. {dep.hint}" if details_text else dep.hint
            details = QTableWidgetItem(details_text)
            color = STATUS_COLORS.get(dep.status, STATUS_COLORS["unknown"])
            for item in (name, status, details):
                item.setForeground(color)
            name.setToolTip(dep.title)
            details.setToolTip(details_text)
            self.table.setItem(row, 0, name)
            self.table.setItem(row, 1, status)
            self.table.setItem(row, 2, details)
        self.table.resizeRowsToContents()

    def _update_fix_button(self) -> None:
        packages = core.missing_packages(self._deps)
        self.fix_button.setEnabled(bool(packages))
        if packages:
            self.fix_button.setToolTip("Будет установлено: " + " ".join(packages))
        else:
            self.fix_button.setToolTip("Все обязательные компоненты уже на месте.")

    def _update_complete(self) -> None:
        self._required_ok = not core.missing_packages(self._deps)
        self.completeChanged.emit()
        self._update_fix_button()

    def recheck(self) -> None:
        if self._worker is not None:
            return
        self.recheck_button.setEnabled(False)
        self.fix_button.setEnabled(False)
        self.log.appendPlainText("Проверка системы…")
        self._worker = CheckWorker(self)
        self._worker.result.connect(self._on_checked)
        self._worker.finished.connect(self._worker.deleteLater)
        self._worker.start()

    def _on_checked(self, deps: list[core.Dependency]) -> None:
        self._deps = list(deps)
        self._checked = True
        self._worker = None
        self.recheck_button.setEnabled(True)
        self._fill_table()
        self._update_complete()
        missing = core.missing_packages(self._deps)
        if missing:
            self.log.appendPlainText(
                "Не хватает: " + " ".join(missing)
                + ". Нажмите «Установить недостающие пакеты»."
            )
        else:
            self.log.appendPlainText("Все обязательные компоненты на месте.")

    def install_missing(self) -> None:
        if self._deps_worker is not None:
            return
        packages = core.missing_packages(self._deps)
        if not packages:
            return
        if not core.package_manager():
            QMessageBox.warning(
                self,
                "Пакетный менеджер не найден",
                "Не удалось определить dnf/apt/zypper/pacman. Установите пакеты "
                "вручную:\n\n" + " ".join(packages),
            )
            return
        self.recheck_button.setEnabled(False)
        self.fix_button.setEnabled(False)
        self.log.appendPlainText("Установка пакетов: " + " ".join(packages))
        self._deps_worker = DepsWorker(packages, self)
        self._deps_worker.log.connect(self.log.appendPlainText)
        self._deps_worker.done.connect(self._on_deps_done)
        self._deps_worker.finished.connect(self._deps_worker.deleteLater)
        self._deps_worker.start()

    def _on_deps_done(self, ok: bool) -> None:
        self._deps_worker = None
        self.recheck_button.setEnabled(True)
        if not ok:
            self.log.appendPlainText(
                "Не удалось установить пакеты автоматически. "
                "Установите их вручную и нажмите «Проверить снова»."
            )
            self._update_fix_button()
            return
        self.log.appendPlainText("Пакеты установлены. Повторная проверка…")
        self.recheck()


class LocationPage(QWizardPage):
    def __init__(self, default_target: Path, parent=None):
        super().__init__(parent)
        self.setTitle("Каталог установки")
        self.setSubTitle(
            "Выберите папку, доступную на запись обычному пользователю. "
            "При обновлении профили и настройки сохраняются."
        )

        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        row = QHBoxLayout()
        self.path_edit = QLineEdit(str(default_target))
        self.path_edit.textChanged.connect(self._on_path_changed)
        row.addWidget(self.path_edit, 1)
        browse = QPushButton("Обзор…")
        browse.clicked.connect(self._browse)
        row.addWidget(browse)
        default_button = QPushButton("По умолчанию")
        default_button.clicked.connect(
            lambda: self.path_edit.setText(str(core.DEFAULT_TARGET))
        )
        row.addWidget(default_button)
        layout.addLayout(row)

        self.existing_label = QLabel()
        self.existing_label.setWordWrap(True)
        layout.addWidget(self.existing_label)

        self.space_label = QLabel()
        self.space_label.setEnabled(False)
        layout.addWidget(self.space_label)

        self.error_label = QLabel()
        self.error_label.setWordWrap(True)
        self.error_label.setStyleSheet("color: #c62828;")
        layout.addWidget(self.error_label)
        layout.addStretch(1)

        self._on_path_changed(self.path_edit.text())

    def target(self) -> Path:
        return Path(self.path_edit.text()).expanduser()

    def _browse(self) -> None:
        directory = QFileDialog.getExistingDirectory(
            self, "Выберите каталог установки", str(self.target())
        )
        if directory:
            self.path_edit.setText(directory)

    def _on_path_changed(self, _text: str) -> None:
        target = self.target()
        ok, message = core.validate_target(target)
        self.error_label.setText("" if ok else message)
        self.path_edit.setProperty("valid", ok)

        try:
            installed_version = (target / "VERSION").read_text(
                encoding="utf-8"
            ).strip()
        except OSError:
            installed_version = ""
        if installed_version:
            profiles = core.existing_profiles(target)
            text = f"Найдена версия {installed_version} — будет обновлена."
            if profiles:
                text += " Профили: " + ", ".join(profiles) + "."
            self.existing_label.setText(text)
            self.existing_label.setStyleSheet("")
        else:
            try:
                non_empty = target.exists() and any(target.iterdir())
            except OSError:
                non_empty = False
            if non_empty:
                self.existing_label.setText("Каталог существует и будет использован.")
            else:
                self.existing_label.setText("Будет выполнена новая установка.")
        self.space_label.setText("Свободное место: " + core.disk_free_text(target))
        self.completeChanged.emit()

    def isComplete(self) -> bool:
        ok, _ = core.validate_target(self.target())
        return ok


class OptionsPage(QWizardPage):
    def __init__(self, target_page: LocationPage, parent=None):
        super().__init__(parent)
        self._target_page = target_page
        self.setTitle("Режим, ярлыки и первый профиль")
        self.setSubTitle(
            "Выберите установку с интеграцией в систему или полностью "
            "портативную версию, затем настройте ярлыки и профиль."
        )

        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        mode_group = QGroupBox("Режим установки")
        mode_layout = QVBoxLayout(mode_group)
        self.integrated_radio = QRadioButton(
            "С интеграцией в систему: ярлык в меню, команда chathub, иконка"
        )
        self.integrated_radio.setChecked(True)
        self.portable_radio = QRadioButton(
            "Портативная версия: только папка приложения, без ярлыков и записей"
        )
        mode_layout.addWidget(self.integrated_radio)
        mode_layout.addWidget(self.portable_radio)
        self.mode_hint = QLabel()
        self.mode_hint.setWordWrap(True)
        self.mode_hint.setEnabled(False)
        mode_layout.addWidget(self.mode_hint)
        self.integrated_radio.toggled.connect(self._update_mode)
        layout.addWidget(mode_group)

        shortcuts = QGroupBox("Ярлыки")
        shortcuts_layout = QVBoxLayout(shortcuts)
        self.desktop_check = QCheckBox("Создать ярлык в меню приложений")
        self.desktop_check.setChecked(True)
        shortcuts_layout.addWidget(self.desktop_check)
        self.launcher_check = QCheckBox("Добавить команду ~/.local/bin/chathub")
        self.launcher_check.setChecked(True)
        shortcuts_layout.addWidget(self.launcher_check)
        self.run_check = QCheckBox("Запустить Chat Hub после установки")
        self.run_check.setChecked(True)
        shortcuts_layout.addWidget(self.run_check)
        layout.addWidget(shortcuts)

        profile_group = QGroupBox("Первый профиль")
        profile_layout = QVBoxLayout(profile_group)
        self.profile_check = QCheckBox("Создать профиль")
        self.profile_check.setChecked(True)
        self.profile_check.toggled.connect(self._update_profile_enabled)
        profile_layout.addWidget(self.profile_check)

        form = QFormLayout()
        self.name_edit = QLineEdit("Main")
        self.name_edit.textChanged.connect(lambda *_: self.completeChanged.emit())
        form.addRow("Имя профиля:", self.name_edit)
        self.services_combo = QComboBox()
        self.services_combo.addItem("Яндекс Телемост и MAX", "both")
        self.services_combo.addItem("Только Яндекс Телемост", "yandex")
        self.services_combo.addItem("Только MAX", "max")
        form.addRow("Мессенджеры:", self.services_combo)
        profile_layout.addLayout(form)

        self.profile_hint = QLabel()
        self.profile_hint.setWordWrap(True)
        self.profile_hint.setEnabled(False)
        profile_layout.addWidget(self.profile_hint)
        layout.addWidget(profile_group)
        layout.addStretch(1)
        self._update_mode()

    def _update_mode(self) -> None:
        integrated = self.integrated_radio.isChecked()
        self.desktop_check.setEnabled(integrated)
        self.launcher_check.setEnabled(integrated)
        if integrated:
            self.mode_hint.setText(
                "Приложение появится в меню приложений и в ~/.local/bin; "
                "данные профилей останутся в каталоге установки."
            )
        else:
            self.mode_hint.setText(
                "Портативная версия не создаёт ярлыков и записей вне своей "
                "папки. Папку можно перенести целиком, данные профилей — в "
                "UserData внутри неё."
            )
        self.completeChanged.emit()

    def initializePage(self) -> None:
        target = self._target_page.target()
        profiles = core.existing_profiles(target)
        if profiles:
            self.profile_check.setChecked(False)
            self.profile_check.setEnabled(False)
            self.profile_hint.setText(
                "В выбранном каталоге уже есть профили: "
                + ", ".join(profiles)
                + ". Они сохранятся, создание нового профиля пропущено."
            )
        else:
            self.profile_check.setEnabled(True)
            self.profile_hint.setText(
                "Профиль создаётся сразу, чтобы после запуска не настраивать "
                "его вручную."
            )
        self._update_profile_enabled()

    def _update_profile_enabled(self) -> None:
        enabled = self.profile_check.isEnabled() and self.profile_check.isChecked()
        self.name_edit.setEnabled(enabled)
        self.services_combo.setEnabled(enabled)
        self.completeChanged.emit()

    def isComplete(self) -> bool:
        if not self.profile_check.isEnabled() or not self.profile_check.isChecked():
            return True
        return bool(core._sanitize_profile_name(self.name_edit.text()))

    def options(self) -> core.InstallOptions:
        create = self.profile_check.isEnabled() and self.profile_check.isChecked()
        integrated = self.integrated_radio.isChecked()
        return core.InstallOptions(
            target=self._target_page.target(),
            desktop_shortcut=integrated and self.desktop_check.isChecked(),
            bin_launcher=integrated and self.launcher_check.isChecked(),
            create_profile=create,
            profile_name=self.name_edit.text().strip() or "Main",
            profile_services=self.services_combo.currentData(),
            portable=not integrated,
        )


class InstallPage(QWizardPage):
    def __init__(self, payload: Path, options_page: OptionsPage, parent=None):
        super().__init__(parent)
        self._payload = payload
        self._options_page = options_page
        self._worker: InstallWorker | None = None
        self._started = False
        self._ok = False
        self.installed_version = ""

        self.setTitle("Установка")
        self.setSubTitle("Копирование файлов, создание .venv и ярлыков.")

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
        self._worker = InstallWorker(
            self._payload, self._options_page.options(), self
        )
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
    def __init__(self, location_page: LocationPage, options_page: OptionsPage,
                 install_page: InstallPage, parent=None):
        super().__init__(parent)
        self._location = location_page
        self._options = options_page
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
        layout.addStretch(1)

    def initializePage(self) -> None:
        target = self._location.target()
        version = self._install.installed_version or core.read_version(target)
        if self._options.integrated_radio.isChecked():
            mode = (
                "Запуск: меню приложений → «Chat Hub» или команда "
                "<code>~/.local/bin/chathub</code>."
            )
        else:
            mode = (
                "Портативная версия: запускайте <code>run_linux.sh</code> "
                "из папки; ярлыки не создавались, папку можно перенести."
            )
        self.summary.setText(
            f"<b>Chat Hub {version}</b> установлен в:<br>"
            f"<code>{target}</code><br><br>"
            f"{mode}<br>"
            "Профили и настройки находятся в "
            f"<code>{target / 'UserData'}</code> и сохраняются при обновлении."
        )
        self.launch_button.setEnabled((target / "run_linux.sh").exists())
        wizard = self.wizard()
        if wizard is not None:
            wizard.setButtonText(QWizard.WizardButton.FinishButton, "Готово")

    def _launch(self) -> None:
        if core.launch_app(self._location.target()):
            self.launch_button.setEnabled(False)
            self.launch_button.setText("Chat Hub запущен")

    def _open_folder(self) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._location.target())))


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
                "Он должен лежать рядом с installer_gui.py как GUIDE.md."
            )
        layout.addWidget(browser, 1)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Close, parent=self
        )
        buttons.button(QDialogButtonBox.StandardButton.Close).setText("Закрыть")
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)


class ChatHubWizard(QWizard):
    def __init__(self, payload: Path, version: str, deps: list[core.Dependency]):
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

        self.welcome_page = WelcomePage(payload, version)
        self.check_page = CheckPage(payload, deps)
        self.location_page = LocationPage(core.DEFAULT_TARGET)
        self.options_page = OptionsPage(self.location_page)
        self.install_page = InstallPage(payload, self.options_page)
        self.finish_page = FinishPage(
            self.location_page, self.options_page, self.install_page
        )

        for page in (
            self.welcome_page,
            self.check_page,
            self.location_page,
            self.options_page,
            self.install_page,
            self.finish_page,
        ):
            self.addPage(page)

        self.accepted.connect(self._on_accepted)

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

    def _on_accepted(self) -> None:
        if (
            self.install_page._ok
            and self.options_page.run_check.isChecked()
        ):
            core.launch_app(self.location_page.target())


def run_wizard(payload_dir: Path, version: str,
               deps: list[core.Dependency]) -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("ChatHubInstaller")
    app.setApplicationDisplayName(f"Установка {core.APP_NAME}")
    if "Breeze" in QStyleFactory.keys():
        app.setStyle("Breeze")
    wizard = ChatHubWizard(payload_dir, version, deps)
    wizard.show()
    return app.exec()
