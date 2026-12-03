"""Windows inbound firewall rule check and creation."""

import ctypes
import re
import subprocess
import sys

from PyQt6.QtWidgets import QMessageBox


def check_firewall(parent, log):
    if sys.platform != "win32":
        log("Firewall check skipped (Windows only).")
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
        firewallMatches = re.search(f"{name_pattern}{re.escape('Inbound DNS')}", result.stdout)
        if firewallMatches and re.search(port_pattern, result.stdout):
            log("Firewall record present")
            return
        reply = QMessageBox.question(
            parent,
            "Firewall Rule Creation",
            "Inbound DNS firewall rule not found. The DNS server will likely not be accessible without this. If you choose not to create the rule, you will get a Windows Firewall popup every time you open Valley Reborn DNS. Creating the rule will take administrative privileges. Would you like to create it now?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            QMessageBox.information(
                parent,
                "Firewall Rule Creation",
                "Creating new firewall rule for DNS.\nThis will need administrative privileges.",
            )
            cmd = 'netsh advfirewall firewall add rule name="Inbound DNS" dir=in action=allow protocol=UDP localport=53'
            # ctypes is Windows-only; the module never reaches this line elsewhere.
            ctypes.windll.shell32.ShellExecuteW(None, "runas", "cmd.exe", f"/c {cmd}", None, 1)
            log("Firewall rule created for Inbound DNS.")
        else:
            log("User opted not to create firewall rule.")
    except subprocess.CalledProcessError:
        QMessageBox.critical(parent, "Firewall check failed", "Failed to check for existing firewall rule.")
    except Exception as e:
        QMessageBox.critical(
            parent, "Firewall check failed", f"Unexpected error while doing check for firewall rule!\n{e}"
        )
