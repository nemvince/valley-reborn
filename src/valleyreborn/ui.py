"""Main window: record table, activity log and server controls."""

import threading
from datetime import datetime

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QAction, QIcon, QKeySequence
from PyQt6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QSplitter,
    QStackedWidget,
    QStatusBar,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from . import __version__, config
from .firewall import check_firewall
from .server import RECORD_TYPES, DNSServer, record_details, record_value
from .theme import stylesheet
from .validation import validate_domain, validate_record

MODE_CHOICES = [("System", "auto"), ("Light", "light"), ("Dark", "dark")]
VALUE_PLACEHOLDERS = {
    "A": "IPv4 address (e.g. 192.168.1.20)",
    "AAAA": "IPv6 address (e.g. 2001:db8::1)",
    "CNAME": "Target hostname (e.g. other.example.com)",
    "TXT": "Text value",
    "MX": "Mail server hostname",
    "NS": "Nameserver hostname (e.g. ns1.example.com)",
    "SRV": "Service target hostname",
    "CAA": "Certificate authority or report URL",
    "PTR": "Target hostname (e.g. host.example.com)",
}
MULTI_VALUE_TYPES = ("A", "AAAA", "TXT", "MX", "NS", "SRV", "CAA")


def detect_mode():
    """Follow the OS colour scheme."""
    app = QApplication.instance()
    dark = app.palette().color(app.palette().ColorRole.Window).lightness() < 128
    return "dark" if dark else "light"


class SettingsDialog(QDialog):
    def __init__(self, parent, theme, upstream, port, ttl):
        super().__init__(parent)
        self.setWindowTitle("Settings - Valley Reborn DNS")
        self.setMinimumWidth(440)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 16)
        layout.setSpacing(14)

        title = QLabel("Settings")
        title.setObjectName("dialogTitle")
        layout.addWidget(title)
        subtitle = QLabel("Changes are saved when you press OK.")
        subtitle.setObjectName("subtitle")
        layout.addWidget(subtitle)

        appearance = QGroupBox("Appearance")
        appearance_form = QFormLayout(appearance)
        appearance_form.setContentsMargins(12, 8, 12, 12)
        appearance_form.setSpacing(10)
        self.theme_box = QComboBox()
        for label, value in MODE_CHOICES:
            self.theme_box.addItem(label, value)
        self.theme_box.setCurrentIndex(max(0, self.theme_box.findData(theme)))
        appearance_form.addRow("Theme", self.theme_box)
        layout.addWidget(appearance)

        server = QGroupBox("Server")
        server_form = QFormLayout(server)
        server_form.setContentsMargins(12, 8, 12, 12)
        server_form.setSpacing(10)
        self.upstream_input = QLineEdit(upstream)
        self.upstream_input.setPlaceholderText("Optional, e.g. 1.1.1.1 or 9.9.9.9:53")
        server_form.addRow("Forward to", self.upstream_input)
        self.port_input = QSpinBox()
        self.port_input.setRange(1, 65535)
        self.port_input.setValue(port)
        server_form.addRow("Listen port", self.port_input)
        self.ttl_input = QSpinBox()
        self.ttl_input.setRange(0, 86400)
        self.ttl_input.setSuffix(" s")
        self.ttl_input.setValue(ttl)
        server_form.addRow("Answer TTL", self.ttl_input)
        layout.addWidget(server)

        hint = QLabel(
            "Unknown names are forwarded upstream when a resolver is set. Changing the port restarts the server."
        )
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setObjectName("secondary")
        for button in buttons.buttons():
            button.setIcon(QIcon())
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def values(self):
        return {
            "theme": self.theme_box.currentData(),
            "upstream": self.upstream_input.text().strip(),
            "port": self.port_input.value(),
            "ttl": self.ttl_input.value(),
        }


def field_label(text):
    label = QLabel(text)
    label.setObjectName("fieldLabel")
    return label


def labeled_field(text, widget):
    wrapper = QWidget()
    wrapper_layout = QVBoxLayout(wrapper)
    wrapper_layout.setContentsMargins(0, 0, 0, 0)
    wrapper_layout.setSpacing(4)
    wrapper_layout.addWidget(field_label(text))
    wrapper_layout.addWidget(widget)
    return wrapper


class AddRecordDialog(QDialog):
    def __init__(self, parent, records):
        super().__init__(parent)
        self.records = records
        self.setWindowTitle("Add record - Valley Reborn DNS")
        self.setMinimumWidth(520)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 16)
        layout.setSpacing(12)

        title = QLabel("Add a record")
        title.setObjectName("dialogTitle")
        layout.addWidget(title)
        subtitle = QLabel("Saved automatically once you add it.")
        subtitle.setObjectName("subtitle")
        layout.addWidget(subtitle)

        form = QFormLayout()
        form.setContentsMargins(0, 4, 0, 0)
        form.setSpacing(10)
        self.domain_name_input = QLineEdit()
        self.domain_name_input.setPlaceholderText("nas.home.lan")
        form.addRow(field_label("Domain"), self.domain_name_input)

        self.type_box = QComboBox()
        for record_type in RECORD_TYPES:
            self.type_box.addItem(record_type)
        self.type_box.currentTextChanged.connect(self.onTypeChanged)
        form.addRow(field_label("Type"), self.type_box)

        self.value_input = QLineEdit()
        self.value_input.setPlaceholderText(VALUE_PLACEHOLDERS["A"])
        form.addRow(field_label("Value"), self.value_input)
        layout.addLayout(form)

        self.extra_row = QWidget()
        extra_layout = QHBoxLayout(self.extra_row)
        extra_layout.setContentsMargins(0, 0, 0, 0)
        extra_layout.setSpacing(10)

        self.options_label = field_label("Options")
        self.options_label.setMinimumWidth(64)
        extra_layout.addWidget(self.options_label, 0, Qt.AlignmentFlag.AlignTop)

        self.priority_input = QSpinBox()
        self.priority_input.setRange(0, 65535)
        self.priority_input.setValue(10)
        self.priority_field = labeled_field("Priority", self.priority_input)
        extra_layout.addWidget(self.priority_field)

        self.weight_input = QSpinBox()
        self.weight_input.setRange(0, 65535)
        self.weight_field = labeled_field("Weight", self.weight_input)
        extra_layout.addWidget(self.weight_field)

        self.port_input = QSpinBox()
        self.port_input.setRange(0, 65535)
        self.port_input.setValue(443)
        self.port_field = labeled_field("Port", self.port_input)
        extra_layout.addWidget(self.port_field)

        self.flags_input = QSpinBox()
        self.flags_input.setRange(0, 255)
        self.flags_field = labeled_field("Flags", self.flags_input)
        extra_layout.addWidget(self.flags_field)

        self.tag_box = QComboBox()
        for tag in ("issue", "issuewild", "iodef"):
            self.tag_box.addItem(tag)
        self.tag_field = labeled_field("Tag", self.tag_box)
        extra_layout.addWidget(self.tag_field)

        for widget in (self.priority_input, self.weight_input, self.port_input, self.flags_input, self.tag_box):
            widget.setMinimumWidth(110)

        extra_layout.addStretch()
        self.extra_row.setVisible(False)
        layout.addWidget(self.extra_row)

        self.form_error = QLabel()
        self.form_error.setObjectName("errorLabel")
        self.form_error.setWordWrap(True)
        self.form_error.setVisible(False)
        layout.addWidget(self.form_error)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Add record")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setObjectName("secondary")
        for button in buttons.buttons():
            button.setIcon(QIcon())
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self.domain_name_input.returnPressed.connect(self.accept)
        self.value_input.returnPressed.connect(self.accept)
        self.onTypeChanged(self.type_box.currentText())

    def onTypeChanged(self, record_type):
        self.value_input.setPlaceholderText(VALUE_PLACEHOLDERS.get(record_type, "Value"))
        self.priority_field.setVisible(record_type in ("MX", "SRV"))
        self.weight_field.setVisible(record_type == "SRV")
        self.port_field.setVisible(record_type == "SRV")
        self.flags_field.setVisible(record_type == "CAA")
        self.tag_field.setVisible(record_type == "CAA")
        self.options_label.setText(f"{record_type} options")
        self.extra_row.setVisible(record_type in ("MX", "SRV", "CAA"))
        self.setError("")

    def setError(self, message):
        self.form_error.setText(message)
        self.form_error.setVisible(bool(message))

    def values(self):
        record_type = self.type_box.currentText()
        value = self.value_input.text().strip()
        if record_type != "TXT":
            value = value.rstrip(".")
        return {
            "domain": self.domain_name_input.text().strip().rstrip("."),
            "value": value,
            "record_type": record_type,
            "priority": self.priority_input.value(),
            "weight": self.weight_input.value(),
            "port": self.port_input.value(),
            "flags": self.flags_input.value(),
            "tag": self.tag_box.currentText(),
        }

    def accept(self):
        values = self.values()
        if not values["domain"]:
            self.setError("Please provide a domain name.")
            self.domain_name_input.setFocus()
            return
        if not validate_domain(values["domain"], values["record_type"]):
            self.setError("Invalid domain name format.")
            self.domain_name_input.setFocus()
            return
        error = validate_record(
            values["record_type"],
            values["value"],
            values["priority"],
            values["weight"],
            values["port"],
            values["flags"],
            values["tag"],
        )
        if error:
            self.setError(error)
            self.value_input.setFocus()
            return
        if values["record_type"] not in MULTI_VALUE_TYPES and any(
            record["domain"] == values["domain"] and record["type"] == values["record_type"] for record in self.records
        ):
            self.setError("A record with this domain and type already exists.")
            return
        super().accept()


class DNSServerUI(QMainWindow):
    # The DNS server reports from a worker thread, so updates go through
    # queued signals instead of touching widgets directly.
    status_message = pyqtSignal(str)
    server_state_changed = pyqtSignal(bool)

    def __init__(self):
        super().__init__()
        self.mode = "auto"
        self.dns_thread = None
        self.setWindowTitle(f"Valley Reborn DNS {__version__}")
        self.setMinimumSize(880, 560)
        self.resize(1040, 680)
        self.status_message.connect(self.updateStatus)
        self.server_state_changed.connect(self.setServerRunning)
        self.buildUI()
        check_firewall(self, self.updateStatus)
        self.dns_server = DNSServer(self.status_message.emit, self.server_state_changed.emit)
        self.loadConfig()
        self.startServer()

    def buildMenu(self):
        file_menu = self.menuBar().addMenu("&File")
        quit_action = QAction("&Quit", self)
        quit_action.setShortcut(QKeySequence.StandardKey.Quit)
        quit_action.triggered.connect(self.close)
        file_menu.addAction(quit_action)

        settings_menu = self.menuBar().addMenu("&Settings")
        preferences_action = QAction("&Preferences...", self)
        preferences_action.setShortcut(QKeySequence("Ctrl+,"))
        preferences_action.triggered.connect(self.openSettings)
        settings_menu.addAction(preferences_action)

        help_menu = self.menuBar().addMenu("&Help")
        about_action = QAction("&About Valley Reborn DNS", self)
        about_action.triggered.connect(self.showAbout)
        help_menu.addAction(about_action)

    def buildUI(self):
        self.buildMenu()

        toolbar = self.addToolBar("Main")
        toolbar.setMovable(False)
        toolbar.setContextMenuPolicy(Qt.ContextMenuPolicy.PreventContextMenu)

        brand = QWidget()
        brand_layout = QVBoxLayout(brand)
        brand_layout.setContentsMargins(0, 0, 0, 0)
        brand_layout.setSpacing(0)
        title = QLabel("Valley Reborn DNS")
        title.setObjectName("appTitle")
        subtitle = QLabel("Local DNS for your network")
        subtitle.setObjectName("appSubtitle")
        brand_layout.addWidget(title)
        brand_layout.addWidget(subtitle)
        toolbar.addWidget(brand)

        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        toolbar.addWidget(spacer)

        self.server_status_label = QLabel("Stopped")
        self.server_status_label.setObjectName("statusPill")
        self.server_status_label.setProperty("state", "stopped")
        toolbar.addWidget(self.server_status_label)

        self.server_button = QPushButton("Start server")
        self.server_button.clicked.connect(self.toggleServer)
        toolbar.addWidget(self.server_button)

        settings_button = QPushButton("Settings")
        settings_button.setObjectName("secondary")
        settings_button.clicked.connect(self.openSettings)
        toolbar.addWidget(settings_button)

        page = QWidget()
        page.setObjectName("page")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(20, 16, 20, 12)
        layout.setSpacing(14)

        layout.addWidget(self.buildMainPanels(), 1)

        self.setCentralWidget(page)
        # Without this the central widget keeps the palette colour behind #page.
        page.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        self.statusBar = QStatusBar()
        self.statusBar.setContentsMargins(8, 4, 8, 4)
        self.setStatusBar(self.statusBar)
        self.record_count_label = QLabel("0 records")
        version_label = QLabel(f"v{__version__}")
        version_label.setObjectName("hint")
        version_label.setContentsMargins(0, 0, 10, 0)
        self.statusBar.addPermanentWidget(version_label)
        self.statusBar.addPermanentWidget(self.record_count_label)
        config_label = QLabel(f"Config: {config.config_path()}")
        config_label.setObjectName("hint")
        self.statusBar.addWidget(config_label)
        self.updateRecordViews()

    def buildMainPanels(self):
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)
        splitter.setHandleWidth(8)

        records_panel = QWidget()
        records_layout = QVBoxLayout(records_panel)
        records_layout.setContentsMargins(0, 0, 6, 0)
        records_layout.setSpacing(8)
        records_header = QHBoxLayout()
        records_heading = QLabel("Records")
        records_heading.setObjectName("sectionTitle")
        records_header.addWidget(records_heading)
        records_header.addStretch()
        self.filter_input = QLineEdit()
        self.filter_input.setPlaceholderText("Filter records")
        self.filter_input.setMaximumWidth(220)
        self.filter_input.textChanged.connect(self.applyFilter)
        records_header.addWidget(self.filter_input)
        self.add_record_button = QPushButton("+")
        self.add_record_button.setObjectName("iconButton")
        self.add_record_button.setToolTip("Add record")
        self.add_record_button.setAccessibleName("Add record")
        self.add_record_button.setFixedSize(34, 34)
        self.add_record_button.clicked.connect(self.openAddRecord)
        records_header.addWidget(self.add_record_button)
        records_layout.addLayout(records_header)

        self.records_table = QTableWidget(0, 4)
        self.records_table.setHorizontalHeaderLabels(["Domain", "Type", "Value", "Details"])
        self.records_table.verticalHeader().setVisible(False)
        self.records_table.setAlternatingRowColors(True)
        self.records_table.setShowGrid(False)
        self.records_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.records_table.setSelectionMode(QTableWidget.SelectionMode.ExtendedSelection)
        self.records_table.cellChanged.connect(self.onCellChanged)
        self.records_table.itemSelectionChanged.connect(self.updateButtons)
        header = self.records_table.horizontalHeader()
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)

        empty_state = QFrame()
        empty_state.setObjectName("emptyCard")
        empty_layout = QVBoxLayout(empty_state)
        empty_layout.setContentsMargins(24, 24, 24, 24)
        empty_label = QLabel("No records yet.\nUse the + button to add your first record.")
        empty_label.setObjectName("emptyState")
        empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_layout.addStretch()
        empty_layout.addWidget(empty_label)
        empty_layout.addStretch()

        self.records_stack = QStackedWidget()
        self.records_stack.addWidget(self.records_table)
        self.records_stack.addWidget(empty_state)
        records_layout.addWidget(self.records_stack, 1)

        self.delete_button = QPushButton("Delete selected")
        self.delete_button.setObjectName("danger")
        self.delete_button.setEnabled(False)
        self.delete_button.clicked.connect(self.deleteSelectedRecords)
        records_layout.addWidget(self.delete_button, 0, Qt.AlignmentFlag.AlignRight)
        splitter.addWidget(records_panel)

        log_panel = QWidget()
        log_layout = QVBoxLayout(log_panel)
        log_layout.setContentsMargins(6, 0, 0, 0)
        log_layout.setSpacing(8)
        log_header = QHBoxLayout()
        log_heading = QLabel("Activity")
        log_heading.setObjectName("sectionTitle")
        log_header.addWidget(log_heading)
        log_header.addStretch()
        self.clear_log_button = QPushButton("Clear")
        self.clear_log_button.setObjectName("secondary")
        self.clear_log_button.clicked.connect(self.clearLog)
        log_header.addWidget(self.clear_log_button)
        log_layout.addLayout(log_header)
        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumBlockCount(500)
        self.log_view.setPlaceholderText("Server activity appears here.")
        log_layout.addWidget(self.log_view)
        splitter.addWidget(log_panel)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        return splitter

    def applyMode(self, mode):
        """Apply "auto", "light" or "dark" and remember the choice."""
        self.mode = mode
        palette_name = detect_mode() if mode == "auto" else mode
        self.setStyleSheet(stylesheet(palette_name))
        if hasattr(self, "dns_server"):
            self.setServerRunning(self.dns_server.running)
        self.updateButtons()

    def updateButtons(self):
        self.delete_button.setEnabled(bool(self.records_table.selectedItems()))

    def updateStatus(self, message):
        self.log_view.appendPlainText(f"{datetime.now():%H:%M:%S}  {message}")

    def appendRecordRow(self, record):
        previous = self.records_table.blockSignals(True)
        try:
            row = self.records_table.rowCount()
            self.records_table.insertRow(row)
            self.records_table.setItem(row, 0, QTableWidgetItem(record["domain"]))
            self.records_table.setItem(row, 1, QTableWidgetItem(record["type"]))
            self.records_table.setItem(row, 2, QTableWidgetItem(record_value(record)))
            details = QTableWidgetItem(record_details(record))
            if record["type"] != "MX":
                details.setFlags(details.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.records_table.setItem(row, 3, details)
            type_item = self.records_table.item(row, 1)
            type_item.setFlags(type_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        finally:
            self.records_table.blockSignals(previous)
        self.updateRecordViews()

    def updateRecordViews(self):
        count = self.records_table.rowCount()
        self.records_stack.setCurrentIndex(0 if count else 1)
        self.record_count_label.setText(f"{count} record{'s' if count != 1 else ''}")

    def applyFilter(self, text):
        text = text.strip().lower()
        for row in range(self.records_table.rowCount()):
            matches = not text or any(
                text in self.records_table.item(row, column).text().lower()
                for column in range(self.records_table.columnCount())
            )
            self.records_table.setRowHidden(row, not matches)

    def loadConfig(self):
        """Load DNS records and server settings from the config file."""
        try:
            data = config.load()
        except Exception:
            self.updateStatus("Config is invalid or corrupt. Starting with defaults.")
            data = None
        if data is None:
            self.updateStatus("No config found. Starting with defaults.")
            self.applyMode("auto")
            return

        previous = self.records_table.blockSignals(True)
        try:
            for record in data.get("records", []):
                try:
                    record_type = record["type"]
                    if record_type not in RECORD_TYPES:
                        continue
                    added = self.dns_server.addRecord(
                        record["domain"].rstrip("."),
                        record_value(record),
                        record_type,
                        record.get("priority", 10),
                        record.get("weight", 0),
                        record.get("port", 0),
                        record.get("flags", 0),
                        record.get("tag", "issue"),
                    )
                    self.appendRecordRow(added)
                except (AttributeError, KeyError, TypeError, ValueError):
                    self.updateStatus(f"Skipped invalid record in config: {record!r}")
        finally:
            self.records_table.blockSignals(previous)

        self.dns_server.upstream = data.get("upstream", "")
        try:
            self.dns_server.port = int(data.get("port", 53))
            self.dns_server.ttl = int(data.get("ttl", 60))
        except (TypeError, ValueError):
            self.updateStatus("Invalid port or TTL in config. Using defaults.")
            self.dns_server.port = 53
            self.dns_server.ttl = 60
        self.applyMode(data.get("theme", "auto"))
        self.updateRecordViews()
        self.updateStatus(f"Loaded {self.records_table.rowCount()} records from config.")

    def saveConfig(self):
        """Save DNS records and the app settings to the config file."""
        try:
            config.save(
                {
                    "records": self.dns_server.records,
                    "theme": self.mode,
                    "upstream": self.dns_server.upstream,
                    "port": self.dns_server.port,
                    "ttl": self.dns_server.ttl,
                }
            )
        except OSError as error:
            self.updateStatus(f"Could not save config: {error}")
            return False
        return True

    def openSettings(self):
        dialog = SettingsDialog(
            self,
            self.mode,
            self.dns_server.upstream,
            self.dns_server.port,
            self.dns_server.ttl,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        values = dialog.values()
        old_port = self.dns_server.port
        self.applyMode(values["theme"])
        self.dns_server.upstream = values["upstream"]
        self.dns_server.port = values["port"]
        self.dns_server.ttl = values["ttl"]
        if self.saveConfig():
            self.updateStatus("Settings saved.")
        if self.dns_server.running and self.dns_server.port != old_port:
            self.restartServer()

    def showAbout(self):
        QMessageBox.about(
            self,
            "About Valley Reborn DNS",
            f"Valley Reborn DNS {__version__}\n\n"
            "A small local DNS server for your own records, made by @nemvince "
            "for Völgyi Iván.\n\n"
            "Add A, AAAA, CNAME, TXT, MX, NS, SRV, CAA and PTR records. Unknown "
            "names can be forwarded to an upstream resolver.",
        )

    def closeEvent(self, event):
        if self.dns_server.running:
            reply = QMessageBox.question(
                self,
                "Confirm Exit",
                "The DNS server is running. Are you sure you want to exit?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
            self.dns_server.stop()
            if self.dns_thread and self.dns_thread.is_alive():
                self.dns_thread.join(timeout=2)
        event.accept()

    def deleteSelectedRecords(self):
        rows = sorted({index.row() for index in self.records_table.selectionModel().selectedRows()}, reverse=True)
        if not rows:
            return
        previous = self.records_table.blockSignals(True)
        try:
            for row in rows:
                self.records_table.removeRow(row)
                del self.dns_server.records[row]
        finally:
            self.records_table.blockSignals(previous)
        if self.saveConfig():
            self.updateStatus(f"Deleted {len(rows)} record{'s' if len(rows) != 1 else ''}.")
        self.updateRecordViews()
        self.updateButtons()

    def openAddRecord(self):
        dialog = AddRecordDialog(self, self.dns_server.records)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        values = dialog.values()
        record = self.dns_server.addRecord(**values)
        self.appendRecordRow(record)
        self.updateStatus(f"Added {values['record_type']} record: {values['domain']} -> {values['value']}")
        self.saveConfig()

    def onCellChanged(self, row, column):
        if self.records_table.signalsBlocked():
            return
        original = self.dns_server.records[row]
        record_type = original["type"]
        domain_item = self.records_table.item(row, 0)
        value_item = self.records_table.item(row, 2)
        details_item = self.records_table.item(row, 3)
        domain = domain_item.text().strip().rstrip(".")
        value = value_item.text().strip()
        if record_type != "TXT":
            value = value.rstrip(".")

        priority = original.get("priority", 10)
        if record_type == "MX":
            try:
                priority = int(details_item.text().strip())
            except ValueError:
                self.restoreRow(row, original)
                self.updateStatus("MX priority must be a number.")
                return

        if not validate_domain(domain, record_type):
            self.restoreRow(row, original)
            self.updateStatus("Domain format is invalid; the edit was reverted.")
            return
        error = validate_record(
            record_type,
            value,
            priority,
            original.get("weight", 0),
            original.get("port", 0),
            original.get("flags", 0),
            original.get("tag", "issue"),
        )
        if error:
            self.restoreRow(row, original)
            self.updateStatus(f"{error} The edit was reverted.")
            return
        if record_type not in MULTI_VALUE_TYPES:
            for other in range(self.records_table.rowCount()):
                if other == row:
                    continue
                if (
                    self.records_table.item(other, 0).text().rstrip(".") == domain
                    and self.records_table.item(other, 1).text() == record_type
                ):
                    self.restoreRow(row, original)
                    self.updateStatus("A record with this domain and type already exists; the edit was reverted.")
                    return

        original["domain"] = domain
        original["value"] = value
        if record_type == "MX":
            original["priority"] = priority
        self.saveConfig()
        self.updateStatus(f"Edited {record_type} record: {domain} -> {value}")

    def restoreRow(self, row, original):
        previous = self.records_table.blockSignals(True)
        try:
            self.records_table.item(row, 0).setText(original["domain"])
            self.records_table.item(row, 2).setText(record_value(original))
            self.records_table.item(row, 3).setText(record_details(original))
        finally:
            self.records_table.blockSignals(previous)

    def toggleServer(self):
        if self.dns_server.running:
            self.dns_server.stop()
        else:
            self.startServer()

    def startServer(self):
        if self.dns_server.running:
            return
        self.dns_thread = threading.Thread(target=self.dns_server.start, daemon=True)
        self.dns_thread.start()

    def restartServer(self):
        if self.dns_server.running:
            self.dns_server.stop()
            if self.dns_thread and self.dns_thread.is_alive():
                self.dns_thread.join(timeout=2)
        self.startServer()

    def setServerRunning(self, running):
        self.server_status_label.setText("Running" if running else "Stopped")
        self.server_status_label.setProperty("state", "running" if running else "stopped")
        self.server_status_label.style().unpolish(self.server_status_label)
        self.server_status_label.style().polish(self.server_status_label)
        self.server_button.setText("Stop server" if running else "Start server")
        self.updateButtons()

    def clearLog(self):
        self.log_view.clear()
