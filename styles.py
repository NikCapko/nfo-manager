"""Общие стили PyQt (QSS) и палитры тем VS Code."""

from __future__ import annotations

from string import Template


VSCODE_DARK = {
    "bg": "#1e1e1e",
    "panel": "#252526",
    "surface": "#3c3c3c",
    "toolbar": "#333333",
    "border": "#454545",
    "fg": "#cccccc",
    "muted": "#9d9d9d",
    "disabled": "#6b6b6b",
    "hover": "#2a2d2e",
    "sel_bg": "#094771",
    "sel_fg": "#ffffff",
    "accent": "#007acc",
    "accent_pressed": "#094771",
    "btn": "#0e639c",
    "btn_hover": "#1177bb",
    "btn_pressed": "#094771",
    "focus": "#007fd4",
    "scroll": "#424242",
    "scroll_hover": "#4f4f4f",
    "tooltip_bg": "#202020",
    "tooltip_fg": "#cccccc",
    "warning_border": "#cca700",
    "warning_bg": "#3a3520",
    "error_border": "#f14c4c",
    "error_bg": "#3a1d1d",
    "grid": "#3c3c3c",
}

VSCODE_LIGHT = {
    "bg": "#f3f3f3",
    "panel": "#ffffff",
    "surface": "#ffffff",
    "toolbar": "#dddddd",
    "border": "#cecece",
    "fg": "#333333",
    "muted": "#717171",
    "disabled": "#a0a0a0",
    "hover": "#e8e8e8",
    "sel_bg": "#add6ff",
    "sel_fg": "#000000",
    "accent": "#007acc",
    "accent_pressed": "#cce5ff",
    "btn": "#007acc",
    "btn_hover": "#0062a3",
    "btn_pressed": "#005a9e",
    "focus": "#0090f1",
    "scroll": "#c1c1c1",
    "scroll_hover": "#a8a8a8",
    "tooltip_bg": "#f8f8f8",
    "tooltip_fg": "#333333",
    "warning_border": "#b89500",
    "warning_bg": "#fff8e1",
    "error_border": "#e51400",
    "error_bg": "#fdecea",
    "grid": "#e5e5e5",
}

VSCODE_STYLE = Template(
    """
QWidget {
    background-color: $bg;
    color: $fg;
    selection-background-color: $sel_bg;
    selection-color: $sel_fg;
}
QMainWindow, QDialog, QMessageBox {
    background-color: $bg;
}
QLabel {
    background: transparent;
}
QToolTip {
    background-color: $tooltip_bg;
    color: $tooltip_fg;
    border: 1px solid $border;
    padding: 3px 6px;
}
QToolBar {
    background-color: $toolbar;
    border: none;
    border-bottom: 1px solid $border;
    padding: 2px;
    spacing: 2px;
}
QToolBar QToolButton {
    background: transparent;
    color: $fg;
    border: 1px solid transparent;
    border-radius: 2px;
    padding: 3px 6px;
}
QToolBar QToolButton:hover {
    background-color: $hover;
    border-color: $border;
}
QToolBar QToolButton:pressed {
    background-color: $accent_pressed;
}
QToolBar::separator {
    width: 1px;
    background: $border;
    margin: 4px;
}
QStatusBar {
    background-color: $accent;
    color: #ffffff;
}
QStatusBar::item {
    border: none;
}
QSplitter::handle {
    background-color: $panel;
}
QSplitter::handle:horizontal {
    width: 3px;
}
QSplitter::handle:vertical {
    height: 3px;
}
QSplitter::handle:hover {
    background-color: $accent;
}
QMenuBar {
    background-color: $toolbar;
    color: $fg;
}
QMenuBar::item {
    background: transparent;
    padding: 4px 8px;
}
QMenuBar::item:selected {
    background-color: $accent_pressed;
}
QMenu {
    background-color: $panel;
    color: $fg;
    border: 1px solid $border;
    padding: 4px 0;
}
QMenu::item {
    background: transparent;
    padding: 4px 24px;
}
QMenu::item:selected {
    background-color: $accent_pressed;
    color: $sel_fg;
}
QMenu::separator {
    height: 1px;
    background: $border;
    margin: 4px 0;
}
QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {
    background-color: $surface;
    color: $fg;
    border: 1px solid $border;
    border-radius: 2px;
    padding: 3px 4px;
    selection-background-color: $sel_bg;
    selection-color: $sel_fg;
}
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus,
QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {
    border: 1px solid $focus;
}
QLineEdit:disabled, QTextEdit:disabled, QPlainTextEdit:disabled,
QSpinBox:disabled, QDoubleSpinBox:disabled, QComboBox:disabled {
    color: $disabled;
    background-color: $panel;
}
QLineEdit[state="warning"] {
    border: 1px solid $warning_border;
    background-color: $warning_bg;
}
QLineEdit[state="error"] {
    border: 1px solid $error_border;
    background-color: $error_bg;
}
QComboBox::drop-down {
    border: none;
    width: 18px;
}
QSpinBox, QDoubleSpinBox {
    padding-right: 20px;
}
QSpinBox::up-button, QDoubleSpinBox::up-button {
    subcontrol-origin: border;
    subcontrol-position: top right;
    width: 16px;
    background-color: $surface;
    border-left: 1px solid $border;
    border-bottom: 1px solid $border;
    border-top-right-radius: 2px;
}
QSpinBox::down-button, QDoubleSpinBox::down-button {
    subcontrol-origin: border;
    subcontrol-position: bottom right;
    width: 16px;
    background-color: $surface;
    border-left: 1px solid $border;
    border-bottom-right-radius: 2px;
}
QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover,
QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {
    background-color: $border;
}
QSpinBox::up-button:pressed, QDoubleSpinBox::up-button:pressed,
QSpinBox::down-button:pressed, QDoubleSpinBox::down-button:pressed {
    background-color: $accent_pressed;
}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {
    image: url("$spin_up_icon");
    width: 7px;
    height: 5px;
}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {
    image: url("$spin_down_icon");
    width: 7px;
    height: 5px;
}
QComboBox QAbstractItemView {
    background-color: $panel;
    color: $fg;
    border: 1px solid $border;
    selection-background-color: $sel_bg;
    selection-color: $sel_fg;
    outline: none;
}
QPushButton {
    background-color: $btn;
    color: #ffffff;
    border: 1px solid $btn;
    border-radius: 2px;
    padding: 4px 12px;
    min-height: 16px;
}
QPushButton:hover {
    background-color: $btn_hover;
    border-color: $btn_hover;
}
QPushButton:pressed {
    background-color: $btn_pressed;
    border-color: $btn_pressed;
}
QPushButton:disabled {
    background-color: $panel;
    color: $disabled;
    border-color: $border;
}
QPushButton[role="icon"] {
    background: transparent;
    border: 1px solid transparent;
    padding: 2px;
}
QPushButton[role="icon"]:hover {
    background-color: $hover;
    border-color: $border;
}
QPushButton[role="icon"]:pressed {
    background-color: $accent_pressed;
    border-color: $accent_pressed;
}
QPushButton[role="icon"]:disabled {
    background: transparent;
    border-color: transparent;
}
QToolButton {
    background: transparent;
    color: $fg;
    border: 1px solid transparent;
    border-radius: 2px;
    padding: 3px;
}
QToolButton:hover {
    background-color: $hover;
}
QToolButton:pressed {
    background-color: $accent_pressed;
}
QCheckBox, QRadioButton {
    background: transparent;
    spacing: 6px;
    color: $fg;
}
QCheckBox::indicator, QRadioButton::indicator {
    width: 14px;
    height: 14px;
    border: 1px solid $border;
    background-color: $surface;
}
QCheckBox::indicator {
    border-radius: 2px;
}
QRadioButton::indicator {
    border-radius: 7px;
}
QCheckBox::indicator:hover, QRadioButton::indicator:hover {
    border-color: $focus;
}
QCheckBox::indicator:checked, QRadioButton::indicator:checked {
    background-color: $accent;
    border-color: $accent;
}
QCheckBox::indicator:checked {
    image: url("$check_icon");
}
QListWidget, QListView, QTableWidget, QTableView {
    background-color: $panel;
    alternate-background-color: $bg;
    color: $fg;
    border: 1px solid $border;
    border-radius: 2px;
    outline: none;
    gridline-color: $grid;
}
QListWidget::item {
    padding: 2px 4px;
}
QListWidget::item:hover, QTableView::item:hover {
    background-color: $hover;
}
QListWidget::item:selected, QTableView::item:selected {
    background-color: $sel_bg;
    color: $sel_fg;
}
QHeaderView::section {
    background-color: $panel;
    color: $muted;
    border: none;
    border-right: 1px solid $border;
    border-bottom: 1px solid $border;
    padding: 3px 4px;
}
QTableCornerButton::section {
    background-color: $panel;
    border: none;
}
QScrollBar:vertical {
    background: transparent;
    width: 12px;
    margin: 0;
}
QScrollBar::handle:vertical {
    background: $scroll;
    min-height: 20px;
    border-radius: 6px;
    margin: 2px;
}
QScrollBar::handle:vertical:hover {
    background: $scroll_hover;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: transparent;
}
QScrollBar:horizontal {
    background: transparent;
    height: 12px;
    margin: 0;
}
QScrollBar::handle:horizontal {
    background: $scroll;
    min-width: 20px;
    border-radius: 6px;
    margin: 2px;
}
QScrollBar::handle:horizontal:hover {
    background: $scroll_hover;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0;
}
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {
    background: transparent;
}
QSlider::groove:horizontal {
    height: 3px;
    background: $border;
    border-radius: 1px;
}
QSlider::sub-page:horizontal {
    background: $accent;
    border-radius: 1px;
}
QSlider::add-page:horizontal {
    background: $border;
    border-radius: 1px;
}
QSlider::handle:horizontal {
    background: $accent;
    border: 1px solid $accent;
    width: 12px;
    margin: -5px 0;
    border-radius: 6px;
}
QSlider::handle:horizontal:hover {
    background: $btn_hover;
    border-color: $btn_hover;
}
QSlider::groove:vertical {
    width: 3px;
    background: $border;
    border-radius: 1px;
}
QSlider::sub-page:vertical {
    background: $border;
    border-radius: 1px;
}
QSlider::add-page:vertical {
    background: $accent;
    border-radius: 1px;
}
QSlider::handle:vertical {
    background: $accent;
    border: 1px solid $accent;
    height: 12px;
    margin: 0 -5px;
    border-radius: 6px;
}
QGroupBox {
    border: 1px solid $border;
    border-radius: 3px;
    margin-top: 10px;
    padding-top: 8px;
    font-weight: 600;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 8px;
    padding: 0 4px;
    color: $fg;
}
QDialogButtonBox QPushButton {
    min-width: 80px;
}
QProgressBar {
    background-color: $surface;
    border: 1px solid $border;
    border-radius: 2px;
    text-align: center;
    color: $fg;
}
QProgressBar::chunk {
    background-color: $accent;
}
"""
)
