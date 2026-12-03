"""Colour palettes and stylesheets for light and dark mode."""

from string import Template

LIGHT = {
    "bg": "#f6f6f4",
    "surface": "#ffffff",
    "surface_alt": "#efefec",
    "border": "#dcdcd6",
    "text": "#2b2b2b",
    "muted": "#7a7a73",
    "accent": "#5a7fa6",
    "accent_hover": "#4a6c90",
    "accent_pressed": "#3a5674",
    "disabled": "#c9c9c2",
    "on_accent": "#ffffff",
    "ok": "#2f8f4e",
    "err": "#c2453b",
    "ok_soft": "#e8f4ec",
    "err_soft": "#f9e9e7",
    "code_bg": "#f2f3f1",
}

DARK = {
    "bg": "#1d1f22",
    "surface": "#26292d",
    "surface_alt": "#2e3237",
    "border": "#3a3f45",
    "text": "#e3e5e8",
    "muted": "#9096a0",
    "accent": "#7aa2cc",
    "accent_hover": "#8fb4dc",
    "accent_pressed": "#6a90b8",
    "disabled": "#4a4f56",
    "on_accent": "#16181a",
    "ok": "#5fbf7f",
    "err": "#e07a70",
    "ok_soft": "#22372a",
    "err_soft": "#3b2728",
    "code_bg": "#202326",
}

PALETTES = {"light": LIGHT, "dark": DARK}

STYLESHEET = Template(
    """
QMainWindow, QMainWindow::separator, QDialog {
    background: ${bg};
}

#page {
    background: ${bg};
}

QMenuBar {
    background: ${surface};
    color: ${text};
    border-bottom: 1px solid ${border};
    padding: 2px 6px;
}

QMenuBar::item {
    background: transparent;
    padding: 4px 8px;
    border-radius: 4px;
}

QMenuBar::item:selected {
    background: ${surface_alt};
}

QMenu {
    background: ${surface};
    color: ${text};
    border: 1px solid ${border};
    padding: 4px;
}

QMenu::item {
    padding: 6px 24px 6px 20px;
    border-radius: 4px;
}

QMenu::item:selected {
    background: ${accent};
    color: ${on_accent};
}

QMenu::separator {
    height: 1px;
    background: ${border};
    margin: 4px 8px;
}

QToolBar {
    background: ${surface};
    border: none;
    border-bottom: 1px solid ${border};
    spacing: 8px;
    padding: 8px 16px;
}

QToolBar QLabel {
    color: ${text};
}

QLabel#appTitle {
    font-size: 17px;
    font-weight: 700;
}

QLabel#appSubtitle, QLabel#subtitle, QLabel#hint, QLabel#fieldLabel {
    color: ${muted};
}

QLabel#appSubtitle {
    font-size: 11px;
}

QLabel#fieldLabel {
    font-size: 11px;
    font-weight: 600;
}

QLabel#cardTitle, QLabel#sectionTitle {
    color: ${muted};
    font-size: 11px;
    font-weight: 600;
}

QLabel#dialogTitle {
    font-size: 18px;
    font-weight: 700;
}

QLabel#errorLabel {
    color: ${err};
}

QLabel#emptyState {
    color: ${muted};
}

QLabel#statusPill {
    background: ${surface_alt};
    border: 1px solid ${border};
    border-radius: 10px;
    padding: 3px 10px;
    font-size: 11px;
    font-weight: 600;
}

QLabel#statusPill[state="running"] {
    color: ${ok};
    background: ${ok_soft};
    border-color: ${ok};
}

QLabel#statusPill[state="stopped"] {
    color: ${muted};
}

QFrame#card {
    background: ${surface};
    border: 1px solid ${border};
    border-radius: 8px;
}

QFrame#emptyCard {
    background: ${surface_alt};
    border: 1px dashed ${border};
    border-radius: 8px;
}

QGroupBox {
    background: ${surface};
    border: 1px solid ${border};
    border-radius: 8px;
    margin-top: 12px;
    padding: 16px 12px 12px 12px;
    font-weight: 600;
}

QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 4px;
    color: ${muted};
}

QLineEdit, QSpinBox {
    background: ${surface};
    color: ${text};
    border: 1px solid ${border};
    border-radius: 6px;
    min-height: 20px;
    padding: 6px 10px;
    selection-background-color: ${accent};
    selection-color: ${on_accent};
}

QLineEdit:focus, QSpinBox:focus {
    border-color: ${accent};
}

QSpinBox::up-button, QSpinBox::down-button {
    width: 0;
    height: 0;
    border: none;
    background: transparent;
}

QLineEdit:disabled, QSpinBox:disabled {
    background: ${surface_alt};
    color: ${muted};
}

QRadioButton {
    color: ${text};
    padding: 2px 0;
    spacing: 6px;
}

QPushButton {
    background: ${accent};
    color: ${on_accent};
    border: 1px solid ${accent};
    border-radius: 6px;
    min-height: 20px;
    padding: 6px 14px;
    min-width: 88px;
}

QPushButton:hover {
    background: ${accent_hover};
    border-color: ${accent_hover};
}

QPushButton:pressed {
    background: ${accent_pressed};
    border-color: ${accent_pressed};
}

QPushButton:disabled {
    background: ${surface_alt};
    color: ${muted};
    border-color: ${border};
}

QPushButton#secondary {
    background: transparent;
    color: ${text};
    border-color: ${border};
}

QPushButton#secondary:hover {
    background: ${surface_alt};
}

QPushButton#danger {
    background: transparent;
    color: ${err};
    border-color: ${border};
}

QPushButton#danger:hover {
    background: ${err_soft};
    border-color: ${err};
}

QPushButton#danger:disabled, QPushButton#secondary:disabled {
    background: transparent;
    color: ${muted};
    border-color: ${border};
}

QToolBar QPushButton {
    min-width: 0;
    padding: 6px 12px;
}

QPushButton#iconButton {
    min-width: 34px;
    max-width: 34px;
    min-height: 20px;
    padding: 0;
    font-size: 18px;
    font-weight: 600;
}

QTableWidget {
    background: ${surface};
    alternate-background-color: ${surface_alt};
    color: ${text};
    border: 1px solid ${border};
    border-radius: 6px;
    gridline-color: ${border};
    selection-background-color: ${accent};
    selection-color: ${on_accent};
}

QHeaderView::section {
    background: ${surface_alt};
    color: ${muted};
    border: none;
    border-bottom: 1px solid ${border};
    padding: 6px 8px;
    font-weight: 600;
}

QPlainTextEdit {
    background: ${code_bg};
    color: ${text};
    border: 1px solid ${border};
    border-radius: 6px;
    padding: 6px;
    selection-background-color: ${accent};
    selection-color: ${on_accent};
    font-family: "JetBrains Mono", "SF Mono", "Consolas", monospace;
    font-size: 12px;
}

QSplitter::handle {
    background: transparent;
}

QStatusBar {
    background: ${surface_alt};
    color: ${muted};
    border-top: 1px solid ${border};
    padding: 2px 4px;
}

QStatusBar QLabel {
    color: ${muted};
}

QComboBox {
    background: ${surface};
    color: ${text};
    border: 1px solid ${border};
    border-radius: 6px;
    min-height: 20px;
    padding: 6px 10px;
    min-width: 90px;
}

QComboBox:focus {
    border-color: ${accent};
}

QComboBox::drop-down {
    border: none;
    width: 20px;
}

QComboBox QAbstractItemView {
    background: ${surface};
    color: ${text};
    border: 1px solid ${border};
    selection-background-color: ${accent};
    selection-color: ${on_accent};
}

QToolTip {
    background: ${surface};
    color: ${text};
    border: 1px solid ${border};
    padding: 4px;
}

QScrollBar:vertical {
    background: transparent;
    width: 10px;
    margin: 0;
}

QScrollBar::handle:vertical {
    background: ${border};
    border-radius: 5px;
    min-height: 24px;
}

QScrollBar::add-line, QScrollBar::sub-line {
    height: 0;
}

QScrollBar:horizontal {
    background: transparent;
    height: 10px;
    margin: 0;
}

QScrollBar::handle:horizontal {
    background: ${border};
    border-radius: 5px;
    min-width: 24px;
}
"""
)


def stylesheet(mode):
    """Return the stylesheet for "light" or "dark"."""
    return STYLESHEET.substitute(PALETTES[mode])
