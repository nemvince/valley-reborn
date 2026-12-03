"""Config file location and JSON persistence."""

import json
import os
import sys

from PyQt6.QtCore import QStandardPaths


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


def load():
    """Return the saved config dict, or None when no config file exists."""
    path = config_path()
    if not os.path.exists(path):
        return None
    with open(path) as config_file:
        return json.load(config_file)


def save(data):
    with open(config_path(), "w") as config_file:
        json.dump(data, config_file, indent=2, sort_keys=True)
