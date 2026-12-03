"""ValleyReborn DNS.

Behaviourally reconstructed from the Nuitka ``--onefile`` build
``ValleyReborn.exe``; see the README for provenance.
"""

import ctypes
import json
import os
import re
import socket
import subprocess
import sys
import threading

from PyQt6.QtCore import QStandardPaths, Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QApplication,
    QFormLayout,
    QGroupBox,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QSplitter,
    QStatusBar,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)
from dnslib import A, AAAA, DNSHeader, DNSRecord, QTYPE, RR

from .theme import stylesheet


def config_path():
    """Return the per-user config file path, creating its directory."""
    if sys.platform == "win32":
        # Keep the location used by the original Windows build.
        base = os.getenv("APPDATA") or os.path.expanduser("~")
    else:
        base = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppConfigLocation)
        base = base or os.path.join(os.path.expanduser("~"), ".config", "ValleyReborn")
    os.makedirs(base, exist_ok=True)
    return os.path.join(base, "valleyreborn.json")

IPv4_REGEX = r"((25[0-5]|(2[0-4]|1{0,1}[0-9]){0,1}[0-9])\.){3,3}(25[0-5]|(2[0-4]|1{0,1}[0-9]){0,1}[0-9])"
IPv6_REGEX = r"([0-9a-fA-F]{1,4}:){7,7}[0-9a-fA-F]{1,4}|([0-9a-fA-F]{1,4}:){1,7}:|([0-9a-fA-F]{1,4}:){1,6}:[0-9a-fA-F]{1,4}|([0-9a-fA-F]{1,4}:){1,5}(:[0-9a-fA-F]{1,4}){1,2}|([0-9a-fA-F]{1,4}:){1,4}(:[0-9a-fA-F]{1,4}){1,3}|([0-9a-fA-F]{1,4}:){1,3}(:[0-9a-fA-F]{1,4}){1,4}|([0-9a-fA-F]{1,4}:){1,2}(:[0-9a-fA-F]{1,4}){1,5}|[0-9a-fA-F]{1,4}:((:[0-9a-fA-F]{1,4}){1,6})|:((:[0-9a-fA-F]{1,4}){1,7}|:)|fe80:(:[0-9a-fA-F]{0,4}){0,4}%[0-9a-zA-Z]{1,}|::(ffff(:0{1,4}){0,1}:){0,1}((25[0-5]|(2[0-4]|1{0,1}[0-9]){0,1}[0-9])\.){3,3}(25[0-5]|(2[0-4]|1{0,1}[0-9]){0,1}[0-9])|([0-9a-fA-F]{1,4}:){1,4}:((25[0-5]|(2[0-4]|1{0,1}[0-9]){0,1}[0-9])\.){3,3}(25[0-5]|(2[0-4]|1{0,1}[0-9]){0,1}[0-9])"
DOMAIN_REGEX = r"^(?!-)(?!.*-$)(?!.*\.\.)(?!\.\.)([A-Za-z0-9-]{1,63}\.)+[A-Za-z]{2,}$"


class DNSServer:
    def __init__(self, ui_callback, state_callback=None):
        self.records = []
        self.ui_callback = ui_callback
        self.state_callback = state_callback or (lambda running: None)
        self.running = False
        self.socket = None
        self.thread = None

    def start(self):
        """Starts the DNS server in a separate thread and listens on port 53"""
        self.running = True
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.socket.bind(("0.0.0.0", 53))
            # A timeout lets stop() interrupt recvfrom on every platform.
            self.socket.settimeout(1.0)
            self.state_callback(True)
            self.ui_callback("DNS Server started on port 53...")
            while self.running:
                try:
                    data, addr = self.socket.recvfrom(512)
                except socket.timeout:
                    continue
                response = self.handleQuery(data)
                self.socket.sendto(response, addr)
        except Exception as e:
            if self.running:
                hint = " (port 53 requires root/administrator privileges)" if isinstance(e, PermissionError) else ""
                self.ui_callback(f"Error: {e}{hint}")
        finally:
            self.stop()

    def stop(self):
        """Stops the DNS server"""
        was_running = self.running
        self.running = False
        if self.socket:
            self.socket.close()
            self.socket = None
        if was_running:
            self.state_callback(False)
            self.ui_callback("DNS Server stopped...")

    def handleQuery(self, query):
        """Process incoming DNS queries and respond accordingly"""
        try:
            dns_query = DNSRecord.parse(query)
            qname = dns_query.q.qname
            qtype = dns_query.q.qtype
            response = dns_query.reply()
            response.header = DNSHeader(id=dns_query.header.id, qr=1, aa=1, ra=1)
            for record in self.records:
                if record["domain"] == str(qname)[:-1] and record["type"] == QTYPE[qtype]:
                    ip_address = record["ip_address"]
                    if qtype == QTYPE.A:
                        answer = RR(qname, QTYPE.A, rdata=A(ip_address), ttl=60)
                    elif qtype == QTYPE.AAAA:
                        answer = RR(qname, QTYPE.AAAA, rdata=AAAA(ip_address), ttl=60)
                    else:
                        break
                    response.add_answer(answer)
                    self.ui_callback(f'Got {QTYPE[qtype]} query for {qname}, resolved to {ip_address}')
                    break
            else:
                response.header.rcode = 3
            return response.pack()
        except Exception as e:
            self.ui_callback(f"Error processing query: {e}")
            return b""

    def addRecord(self, domain, ip_address, record_type):
        """Add a record to the DNS server"""
        self.records.append({"domain": domain, "ip_address": ip_address, "type": record_type})


class DNSServerUI(QMainWindow):
    # The DNS server reports from a worker thread, so updates go through
    # queued signals instead of touching widgets directly.
    status_message = pyqtSignal(str)
    server_state_changed = pyqtSignal(bool)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("ValleyReborn by @nemvince")
        self.setGeometry(100, 100, 800, 600)
        self.status_message.connect(self.updateStatus)
        self.server_state_changed.connect(self.setServerRunning)
        self.initUI()
        QMessageBox.information(
            self,
            "Made by @nemvince",
            "This wonderful piece of software, otherwise known as Valley Reborn DNS was made by a student here, specifically for Völgyi Iván.",
        )
        self.doFirewallCheck()
        self.dns_server = DNSServer(self.status_message.emit, self.server_state_changed.emit)
        self.loadConfig()
        self.startServer()

    def doFirewallCheck(self):
        if sys.platform != "win32":
            self.log_list_widget.addItem("Firewall check skipped (Windows only).")
            return
        try:
            result = subprocess.run(
                ["netsh", "advfirewall", "firewall", "show", "rule", "name=all"],
                capture_output=True,
                text=True,
                check=True,
                encoding="utf-8",
                errors="replace",
            )
            name_pattern = r"Rule Name\s*:\s*"
            port_pattern = r"LocalPort\s*:\s*53"
            firewallMatches = re.search(f'{name_pattern}{re.escape("Inbound DNS")}', result.stdout)
            if firewallMatches and re.search(port_pattern, result.stdout):
                self.log_list_widget.addItem("Firewall record present")
                return
            reply = QMessageBox.question(
                self,
                "Firewall Rule Creation",
                "Inbound DNS firewall rule not found. The DNS server will likely not be accessible without this. If you choose not to create the rule, you will get a Windows Firewall popup every time you open Valley Reborn DNS. Creating the rule will take administrative privileges. Would you like to create it now?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if reply == QMessageBox.StandardButton.Yes:
                QMessageBox.information(
                    self,
                    "Firewall Rule Creation",
                    "Creating new firewall rule for DNS.\nThis will need administrative privileges.",
                )
                cmd = 'netsh advfirewall firewall add rule name="Inbound DNS" dir=in action=allow protocol=UDP localport=53'
                ctypes.windll.shell32.ShellExecuteW(None, "runas", "cmd.exe", f"/c {cmd}", None, 1)
                self.log_list_widget.addItem("Firewall rule created for Inbound DNS.")
            else:
                self.log_list_widget.addItem("User opted not to create firewall rule.")
        except subprocess.CalledProcessError:
            QMessageBox.critical(self, "Firewall check failed", "Failed to check for existing firewall rule.")
        except Exception as e:
            QMessageBox.critical(
                self, "Firewall check failed", f"Unexpected error while doing check for firewall rule!\n{e}"
            )

    def loadConfig(self):
        """Load DNS records and server settings from the config file."""
        if not os.path.exists(config_path()):
            self.updateStatus("No config found.")
            return
        try:
            with open(config_path(), "r") as config_file:
                config = json.load(config_file)
            self.records_table.blockSignals(True)
            for record in config["records"]:
                domain = record["domain"]
                ip_address = record["ip_address"]
                rtype = record["type"]
                self.dns_server.addRecord(domain, ip_address, rtype)
                row_position = self.records_table.rowCount()
                self.records_table.insertRow(row_position)
                self.records_table.setItem(row_position, 0, QTableWidgetItem(domain))
                self.records_table.setItem(row_position, 1, QTableWidgetItem(ip_address))
                self.records_table.setItem(row_position, 2, QTableWidgetItem(rtype))
                self.records_table.item(row_position, 2).setFlags(
                    self.records_table.item(row_position, 2).flags() & ~Qt.ItemFlag.ItemIsEditable
                )
            self.records_table.blockSignals(False)
            self.updateStatus(f'Loaded {len(config["records"])} records from config.')
            self.record_count_label.setText(f"Records: {self.records_table.rowCount()}")
        except Exception:
            self.records_table.blockSignals(False)
            QMessageBox.warning(self, "Config Error", "Invalid or corrupt config. Couldn't load!")

    def saveConfig(self):
        """Save DNS records to the config file."""
        config = {"records": self.dns_server.records}
        with open(config_path(), "w") as configfile:
            json.dump(config, configfile, indent=2, sort_keys=True)
        self.updateStatus("DNS records saved to config file.")

    def closeEvent(self, event):
        if self.dns_server.running:
            reply = QMessageBox.question(
                self,
                "Confirm Exit",
                "The DNS server is running. Are you sure you want to exit?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if reply == QMessageBox.StandardButton.Yes:
                self.dns_server.stop()
                if self.dns_thread.is_alive():
                    self.dns_thread.join()
                event.accept()
            else:
                event.ignore()
        else:
            event.accept()

    def initUI(self):
        splitter = QSplitter(Qt.Orientation.Horizontal)

        left_widget = QWidget()
        left_layout = QVBoxLayout()

        form_layout = QFormLayout()
        self.domain_name_input = QLineEdit()
        self.ip_address_input = QLineEdit()
        form_layout.addRow("Domain Name:", self.domain_name_input)
        form_layout.addRow("IP Address:", self.ip_address_input)

        right_widget = QGroupBox("Type")
        radio_layout = QVBoxLayout()
        self.record_type_group = right_widget
        self.radio_ipv4 = QRadioButton("A (IPv4)")
        self.radio_ipv6 = QRadioButton("AAAA (IPv6)")
        self.radio_ipv4.setChecked(True)
        radio_layout.addWidget(self.radio_ipv4)
        radio_layout.addWidget(self.radio_ipv6)
        right_widget.setLayout(radio_layout)
        form_layout.addRow(self.record_type_group)

        add_button = QPushButton("Add Record")
        add_button.clicked.connect(self.addRecord)
        left_layout.addLayout(form_layout)
        left_layout.addWidget(add_button)

        self.records_table = QTableWidget(0, 3)
        self.records_table.setHorizontalHeaderLabels(["Domain", "IP Address", "  Type  "])
        self.records_table.cellChanged.connect(self.onCellChanged)
        left_layout.addWidget(self.records_table)
        self.records_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.records_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)

        delete_button = QPushButton("Delete Selected")
        delete_button.clicked.connect(self.deleteSelectedRecords)
        left_layout.addWidget(delete_button)
        left_widget.setLayout(left_layout)

        right_widget = QWidget()
        right_layout = QVBoxLayout()
        self.log_list_widget = QListWidget()
        right_layout.addWidget(self.log_list_widget)
        right_widget.setLayout(right_layout)

        splitter.addWidget(left_widget)
        splitter.addWidget(right_widget)
        self.setCentralWidget(splitter)

        self.statusBar = QStatusBar()
        self.setStatusBar(self.statusBar)
        self.server_status_label = QLabel("Server Status: Stopped")
        self.server_status_label.setStyleSheet("color: red;")
        self.record_count_label = QLabel("Records: 0")
        self.statusBar.addPermanentWidget(self.server_status_label)
        self.statusBar.addPermanentWidget(self.record_count_label)

        start_button = QPushButton("Start Server")
        start_button.clicked.connect(self.startServer)
        stop_button = QPushButton("Stop Server")
        stop_button.clicked.connect(self.stopServer)
        clear_log_button = QPushButton("Clear Log")
        clear_log_button.clicked.connect(self.clearLog)
        self.statusBar.addWidget(start_button)
        self.statusBar.addWidget(stop_button)
        self.statusBar.addWidget(clear_log_button)

        self.domain_name_input.returnPressed.connect(self.addRecord)
        self.setStyleSheet(stylesheet)

    def updateStatus(self, message):
        self.log_list_widget.addItem(message)

    def deleteSelectedRecords(self):
        if not self.records_table.selectedItems():
            QMessageBox.warning(self, "Selection Error", "No records selected.")
            return
        selected = self.records_table.selectedItems()
        rows = set(item.row() for item in selected)
        for row in sorted(rows, reverse=True):
            self.records_table.removeRow(row)
            del self.dns_server.records[row]
        self.saveConfig()
        self.updateStatus(f"Deleted {len(rows)} records.")
        self.record_count_label.setText(f"Records: {self.records_table.rowCount()}")

    def addRecord(self):
        self.records_table.blockSignals(True)
        domain = self.domain_name_input.text().strip()
        ip_address = self.ip_address_input.text().strip()
        record_type = "A" if self.radio_ipv4.isChecked() else "AAAA"

        if not domain or not ip_address:
            QMessageBox.warning(self, "Input Error", "Please provide both domain name and IP address.")
            self.records_table.blockSignals(False)
            return
        if not re.match(DOMAIN_REGEX, domain):
            QMessageBox.warning(self, "Input Error", "Invalid domain name format.")
            self.records_table.blockSignals(False)
            return
        if record_type == "A" and not re.match(IPv4_REGEX, ip_address):
            QMessageBox.warning(self, "Input Error", "Invalid IPv4 address format.")
            self.records_table.blockSignals(False)
            return
        if record_type == "AAAA" and not re.match(IPv6_REGEX, ip_address):
            QMessageBox.warning(self, "Input Error", "Invalid IPv6 address format.")
            self.records_table.blockSignals(False)
            return
        existing = any(
            record["domain"] == domain and record["type"] == record_type for record in self.dns_server.records
        )
        if existing:
            QMessageBox.warning(self, "Duplicate Entry", "A record with this domain and type already exists.")
            self.records_table.blockSignals(False)
            return

        self.dns_server.addRecord(domain, ip_address, record_type)
        row_position = self.records_table.rowCount()
        self.records_table.insertRow(row_position)
        self.records_table.setItem(row_position, 0, QTableWidgetItem(domain))
        self.records_table.setItem(row_position, 1, QTableWidgetItem(ip_address))
        self.records_table.setItem(row_position, 2, QTableWidgetItem(record_type))
        self.records_table.item(row_position, 2).setFlags(
            self.records_table.item(row_position, 2).flags() & ~Qt.ItemFlag.ItemIsEditable
        )
        self.updateStatus(f"Added record: {domain} -> {ip_address}")
        self.saveConfig()
        self.record_count_label.setText(f"Records: {self.records_table.rowCount()}")
        self.records_table.blockSignals(False)
        self.domain_name_input.clear()
        self.ip_address_input.clear()

    def onCellChanged(self, row, column):
        if self.signalsBlocked():
            return
        self.records_table.blockSignals(True)
        try:
            domain = self.records_table.item(row, 0).text().strip()
            ip_address = self.records_table.item(row, 1).text().strip()
            record_type = self.records_table.item(row, 2).text()
            original_domain = self.dns_server.records[row]["domain"]
            original_ip = self.dns_server.records[row]["ip_address"]

            if not re.match(DOMAIN_REGEX, domain):
                QMessageBox.warning(self, "Input Error", "Invalid domain format.")
                self.records_table.item(row, 0).setText(original_domain)
                return
            if record_type == "A" and not re.match(IPv4_REGEX, ip_address):
                QMessageBox.warning(self, "Input Error", "Invalid IPv4 address format.")
                self.records_table.item(row, 1).setText(original_ip)
                return
            if record_type == "AAAA" and not re.match(IPv6_REGEX, ip_address):
                QMessageBox.warning(self, "Input Error", "Invalid IPv6 address format.")
                self.records_table.item(row, 1).setText(original_ip)
                return
            for i in range(self.records_table.rowCount()):
                if i == row:
                    continue
                other_domain = self.records_table.item(i, 0).text()
                other_type = self.records_table.item(i, 2).text()
                if other_domain == domain and other_type == record_type:
                    QMessageBox.warning(self, "Duplicate Entry", "A record with this domain and type already exists.")
                    self.records_table.item(row, 0).setText(original_domain)
                    self.records_table.item(row, 1).setText(original_ip)
                    return

            self.dns_server.records[row]["domain"] = domain
            self.dns_server.records[row]["ip_address"] = ip_address
            self.saveConfig()
            self.updateStatus(f"Edited {record_type} record: {domain} -> {ip_address}")
        finally:
            self.records_table.blockSignals(False)

    def startServer(self):
        if self.dns_server.running:
            return
        self.dns_thread = threading.Thread(target=self.dns_server.start, daemon=True)
        self.dns_thread.start()

    def stopServer(self):
        self.dns_server.stop()

    def setServerRunning(self, running):
        self.server_status_label.setText(f"Server Status: {'Running' if running else 'Stopped'}")
        self.server_status_label.setStyleSheet(f"color: {'green' if running else 'red'};")

    def clearLog(self):
        self.log_list_widget.clear()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("ValleyReborn")
    window = DNSServerUI()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
