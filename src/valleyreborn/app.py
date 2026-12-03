"""ValleyReborn DNS.

Behaviourally reconstructed from the Nuitka ``--onefile`` build
``ValleyReborn.exe``; see the README for provenance.
"""

import sys

from PyQt6.QtWidgets import QApplication

from . import __version__
from .config import config_path
from .server import DNSServer
from .ui import DNSServerUI

__all__ = ["DNSServer", "DNSServerUI", "config_path", "main"]


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("ValleyReborn")
    app.setApplicationVersion(__version__)
    window = DNSServerUI()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
