#!/usr/bin/env python3
"""
Simple .nfo editor (single-file) using PyQt6.
Features:
- Left panel: all .mp4 files in the current folder (optional subfolders)
- For each .mp4, looks for a matching .nfo (same name, .nfo extension)
- If .nfo exists — loads it; if not — starts with empty fields
- Edit main movie fields: title, originaltitle, year, plot, original_filename
- Edit studios, genres (categories), actors (name + role), and tags
- Preserve other XML nodes when saving (only update the nodes we touch)
- History of previously used studios, genres, tags and actors (saved to config)

Dependencies:
    pip install PyQt6

Run:
    python3 nfo_editor_pyqt.py [path_to_file.mp4 | path_to_file.nfo | path_to_folder]
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from string import Template
from typing import Optional

from PyQt6 import QtGui
from PyQt6.QtCore import QByteArray, QSize, Qt, QUrl
from PyQt6.QtGui import (
    QAction,
    QBrush,
    QCloseEvent,
    QDragEnterEvent,
    QDropEvent,
    QKeySequence,
    QPixmap,
)
from PyQt6.QtMultimedia import QAudioOutput, QMediaPlayer
from PyQt6.QtMultimediaWidgets import QVideoWidget
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from aspect_ratio_label import AspectRatioLabel
from clickable_slider import ClickableSlider
from preview_worker import PreviewWorker
from settings_dialog import SettingsDialog
from subtitle_parser import AssParser, SubtitleParser
from templates_dialog import TemplatesDialog
from video_info_worker import VideoInfoWorker

NAMES = [
    "title",
    "originaltitle",
    "year",
    "original_filename",
    # "rating",
    "plot",
]
TITLES = {
    "title": "Название",
    "originaltitle": "Оригинальное название",
    "year": "Год",
    "original_filename": "Название файла",
    # "rating": "Title 2",
    "plot": "Сюжет",
}

# --- History (config) -------------------------------------------------------
HISTORY_PATH = Path.home() / ".config" / "nfo_editor" / "history.json"
DEFAULT_HISTORY = {
    "studios": [],
    "genres": [],
    "tags": [],
    "actors": [],  # list of {"name": "...", "role": "..."}
    "last_folder": "",
    "recursive": False,
    "templates": {},  # {"Имя шаблона": {"genres": [], "tags": [], "studios": []}}
    "show_preview": True,
    "show_subtitles": True,
    "theme": "dark",
}

# --- Оформление в стиле VS Code ---------------------------------------------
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


def load_history() -> dict:
    try:
        if HISTORY_PATH.exists():
            data = json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
            for k, v in DEFAULT_HISTORY.items():
                if k not in data:
                    data[k] = v
            return data
    except Exception:
        pass
    return dict(DEFAULT_HISTORY)


def save_history(history: dict):
    try:
        HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
        HISTORY_PATH.write_text(
            json.dumps(history, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except Exception as e:
        print(f"Не удалось сохранить историю: {e}", file=sys.stderr)


CHECK_ICON_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14"
viewBox="0 0 14 14">
<path d="M3 7.3 L5.7 10 L11 4.2" fill="none" stroke="#ffffff"
stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>
</svg>
"""

SPIN_UP_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="10" height="7"
viewBox="0 0 10 7">
<path d="M2 5.5 L5 2.5 L8 5.5" fill="none" stroke="#9d9d9d"
stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
</svg>
"""

SPIN_DOWN_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="10" height="7"
viewBox="0 0 10 7">
<path d="M2 1.5 L5 4.5 L8 1.5" fill="none" stroke="#9d9d9d"
stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
</svg>
"""


def _icon_file(name: str, svg: str) -> Path:
    """Записывает SVG-иконку в каталог конфига (один раз)."""
    path = HISTORY_PATH.parent / name
    try:
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(svg, encoding="utf-8")
    except OSError as e:
        print(f"Не удалось создать иконку: {e}", file=sys.stderr)
        return Path()
    return path


def checkbox_icon_path() -> Path:
    """Путь к SVG-галочке для чекбоксов."""
    return _icon_file("check.svg", CHECK_ICON_SVG)


SVG_ICON_TEMPLATE = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" '
    'viewBox="0 0 16 16"><g fill="none" stroke="{color}" stroke-width="1.3" '
    'stroke-linecap="round" stroke-linejoin="round">{body}</g></svg>'
)

ICON_BODIES = {
    "folder": '<path d="M1.5 4.2h4.2l1.5 2h7.3v6.6h-13z"/>',
    "file": (
        '<path d="M4 1.8h5.2l2.8 2.8v9.6H4z"/>'
        '<path d="M9.2 1.8v3h3"/>'
    ),
    "save": (
        '<path d="M2.2 2h9.3l2.3 2.3v9.7H2.2z"/>'
        '<path d="M4.8 2v3.8h6V2"/>'
        '<path d="M4.8 8.8h6v5.2h-6z"/>'
    ),
    "refresh": (
        '<path d="M13 8a5 5 0 1 1-1.6-3.7"/>'
        '<path d="M13.2 2.6v3.6h-3.6"/>'
    ),
    "reset": (
        '<path d="M3.1 8a4.9 4.9 0 1 0 1.5-3.5"/>'
        '<path d="M3 2.7v3.6h3.6"/>'
    ),
    "templates": (
        '<path d="M5.5 3.2H3.6v10.6h8.8V3.2h-1.9"/>'
        '<rect x="5.5" y="1.9" width="5" height="2.6" rx="0.9"/>'
        '<path d="M5.8 6.7h4.4M5.8 9.2h4.4M5.8 11.7h2.8"/>'
    ),
    "settings": (
        '<path d="M2 4.5h2.4M7.6 4.5H14M2 11.5h5.4M10.6 11.5H14"/>'
        '<circle cx="6" cy="4.5" r="1.5" fill="{color}" stroke="none"/>'
        '<circle cx="9" cy="11.5" r="1.5" fill="{color}" stroke="none"/>'
    ),
    "sun": (
        '<circle cx="8" cy="8" r="2.9"/>'
        '<path d="M8 1v1.8M8 13.2V15M1 8h1.8M13.2 8H15'
        'M3.1 3.1l1.3 1.3M11.6 11.6l1.3 1.3'
        'M12.9 3.1l-1.3 1.3M4.4 11.6l-1.3 1.3"/>'
    ),
    "moon": (
        '<path d="M13.3 10.2A5.6 5.6 0 0 1 5.8 2.7a5.6 5.6 0 1 0 7.5 7.5z"'
        ' fill="{color}" stroke="none"/>'
    ),
    "play": '<path d="M5.2 3.3l7 4.7-7 4.7z" fill="{color}" stroke="none"/>',
    "pause": (
        '<rect x="4.6" y="3.2" width="2.2" height="9.6" rx="0.5"'
        ' fill="{color}" stroke="none"/>'
        '<rect x="9.2" y="3.2" width="2.2" height="9.6" rx="0.5"'
        ' fill="{color}" stroke="none"/>'
    ),
    "stop": (
        '<rect x="4.2" y="4.2" width="7.6" height="7.6" rx="1"'
        ' fill="{color}" stroke="none"/>'
    ),
    "volume": (
        '<path d="M2.3 6.1h2.2L7.3 3.4v9.2L4.5 9.9H2.3z"'
        ' fill="{color}" stroke="none"/>'
        '<path d="M9.3 5.6a3.3 3.3 0 0 1 0 4.8'
        'M11.1 3.8a5.7 5.7 0 0 1 0 8.4"/>'
    ),
    "volume_off": (
        '<path d="M2.3 6.1h2.2L7.3 3.4v9.2L4.5 9.9H2.3z"'
        ' fill="{color}" stroke="none"/>'
        '<path d="M9.5 6l4 4M13.5 6l-4 4"/>'
    ),
    "open": (
        '<path d="M9.2 2H14v4.8"/>'
        '<path d="M13.8 2.2L8 8"/>'
        '<path d="M11.8 9.6V14H2V4.2h4.4"/>'
    ),
}


def svg_icon(name: str, color: str) -> QtGui.QIcon:
    """Монохромная SVG-иконка в заданном цвете."""
    body = ICON_BODIES[name].format(color=color)
    svg = SVG_ICON_TEMPLATE.format(color=color, body=body)
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    icon = QtGui.QIcon()
    for size in (16, 20, 24, 32):
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QtGui.QPainter(pixmap)
        renderer.render(painter)
        painter.end()
        icon.addPixmap(pixmap)
    return icon


def add_to_history_list(history: dict, key: str, value: str):
    value = value.strip()
    if not value:
        return
    lst = history.setdefault(key, [])
    if value in lst:
        lst.remove(value)
    lst.append(value)
    save_history(history)


def add_actor_to_history(history: dict, name: str, role: str):
    name = name.strip()
    role = role.strip()
    if not name:
        return
    actors = history.setdefault("actors", [])
    entry = {"name": name, "role": role}
    if entry in actors:
        actors.remove(entry)
    actors.append(entry)
    save_history(history)


def iter_mp4_files(folder: Path, recursive: bool):
    """Yield .mp4 paths in folder. Skips hidden directories when recursive."""
    if not folder or not folder.is_dir():
        return
    if not recursive:
        for p in folder.iterdir():
            if p.is_file() and p.suffix.lower() == ".mp4":
                yield p
        return
    for dirpath, dirnames, filenames in os.walk(folder):
        dirnames[:] = [d for d in dirnames if not d.startswith(".")]
        for name in filenames:
            if name.lower().endswith(".mp4"):
                yield Path(dirpath) / name


# --- NFO document -----------------------------------------------------------
class NfoDocument:
    def __init__(self, path: Optional[Path] = None):
        self.path = Path(path) if path else None
        self.video_path: Optional[Path] = None
        self.tree: Optional[ET.ElementTree] = None
        self.root: Optional[ET.Element] = None

    def load(self, path: Path):
        self.path = Path(path)
        self.tree = ET.parse(self.path)
        self.root = self.tree.getroot()
        # предполагаемое видео — с тем же именем, но .mp4
        potential_video = self.path.with_suffix(".mp4")
        self.video_path = potential_video if potential_video.exists() else None

    def new_empty(self, video_path: Path):
        """Создаёт пустой документ, привязанный к видео-файлу.
        NFO будет сохранён по пути video_path.with_suffix('.nfo')."""
        self.video_path = Path(video_path)
        self.path = self.video_path.with_suffix(".nfo")
        self.root = ET.Element("movie")
        self.tree = ET.ElementTree(self.root)

    def save(self, path: Optional[Path] = None):
        if path:
            self.path = Path(path)
        if not self.path:
            raise RuntimeError("No document path")
        if self.root is None:
            # если корня ещё нет (например, после new_empty без изменений) — создаём
            self.root = ET.Element("movie")
            self.tree = ET.ElementTree(self.root)
        self._indent(self.root)
        self.tree.write(str(self.path), encoding="utf-8", xml_declaration=True)

    def _indent(self, elem, level=0):
        i = "\n" + level * "  "
        if len(elem):
            if not elem.text or not elem.text.strip():
                elem.text = i + "  "
            for e in elem:
                self._indent(e, level + 1)
            if not e.tail or not e.tail.strip():
                e.tail = i
        else:
            if level and (not elem.tail or not elem.tail.strip()):
                elem.tail = i

    def get_text(self, tag: str) -> str:
        if self.root is None:
            return ""
        if tag == "set":
            set_el = self.root.find("set")
            if set_el is not None:
                name_el = set_el.find("name")
                if name_el is not None and name_el.text is not None:
                    return name_el.text.strip()
            return ""
        el = self.root.find(tag)
        return el.text if el is not None and el.text is not None else ""

    def set_text(self, tag: str, text: str):
        if self.root is None:
            return
        if tag == "set":
            for e in list(self.root.findall("set")):
                self.root.remove(e)
            set_el = ET.SubElement(self.root, "set")
            name_el = ET.SubElement(set_el, "name")
            name_el.text = text.strip()
            return
        el = self.root.find(tag)
        if el is None:
            el = ET.SubElement(self.root, tag)
        el.text = text.strip()

    def get_studios(self):
        if self.root is None:
            return []
        return [g.text for g in self.root.findall("studio") if g.text]

    def set_studios(self, studios):
        if self.root is None:
            return
        for g in list(self.root.findall("studio")):
            self.root.remove(g)
        for g in studios:
            el = ET.SubElement(self.root, "studio")
            el.text = g

    def get_genres(self):
        if self.root is None:
            return []
        return [g.text for g in self.root.findall("genre") if g.text]

    def set_genres(self, genres):
        if self.root is None:
            return
        for g in list(self.root.findall("genre")):
            self.root.remove(g)
        for g in genres:
            el = ET.SubElement(self.root, "genre")
            el.text = g

    def get_tags(self):
        if self.root is None:
            return []
        return sorted([t.text for t in self.root.findall("tag") if t.text])

    def set_tags(self, tags):
        if self.root is None:
            return
        for t in list(self.root.findall("tag")):
            self.root.remove(t)
        for t in tags:
            el = ET.SubElement(self.root, "tag")
            el.text = t

    def get_actors(self):
        if self.root is None:
            return []
        actors = []
        for a in self.root.findall("actor"):
            name = a.findtext("name") or ""
            role = a.findtext("role") or ""
            actors.append((name, role))
        return actors

    def set_actors(self, actors):
        if self.root is None:
            return
        for a in list(self.root.findall("actor")):
            self.root.remove(a)
        for name, role in actors:
            a = ET.SubElement(self.root, "actor")
            n = ET.SubElement(a, "name")
            n.text = name
            r = ET.SubElement(a, "role")
            r.text = role


# --- Main window ------------------------------------------------------------
class NfoEditorWindow(QMainWindow):
    def __init__(self, initial_path: Optional[str] = None, single_mode: bool = False):
        super().__init__()
        self._single_mode = single_mode
        self.setWindowTitle("NFO Editor")
        self.resize(1200, 740)
        self.setAcceptDrops(True)

        self.doc = NfoDocument()
        self.history = load_history()
        self.current_folder: Optional[Path] = None
        self._dirty = False
        self._loading = False
        self._ignore_selection = False
        self._mp4_paths: list[Path] = []
        self._preview_workers: list[PreviewWorker] = []
        self._current_preview_path: Optional[str] = None

        self._video_info_workers: list[VideoInfoWorker] = []
        self._video_info_cache: dict[str, dict] = {}

        self._previous_volume = 100
        self._is_muted = False

        self._subtitles: dict[
            str, list[tuple[int, int, str]]
        ] = {}  # {"en": [...], "ru": [...]}
        self._current_sub_lang: Optional[str] = None
        self._available_sub_langs: list[str] = []

        self._icon_buttons: list[tuple[QPushButton, str]] = []

        self._apply_theme(self.history.get("theme", "dark"))
        self._build_ui()
        self._connect_dirty_signals()

        self._apply_subtitle_style()

        if initial_path:
            self._open_initial_path(Path(initial_path))
        else:
            if self._single_mode:
                # в single_mode без аргументов — просто показываем пустое окно
                self._clear_editor()
            else:
                last = self.history.get("last_folder") or ""
                if last and Path(last).is_dir():
                    self._open_folder(Path(last), autoload_first=True)

    def _apply_theme(self, theme: str):
        """Применяет светлую или тёмную тему."""
        app = QApplication.instance()
        if theme == "dark":
            self._apply_dark_theme(app)
        else:
            self._apply_light_theme(app)
        self.history["theme"] = theme
        save_history(self.history)
        if hasattr(self, "_theme_actions"):
            self._refresh_theme_icons()

    def _apply_dark_theme(self, app):
        """Тёмная тема в стиле VS Code Dark+."""
        self._apply_vscode_theme(app, VSCODE_DARK)

    def _apply_light_theme(self, app):
        """Светлая тема в стиле VS Code Light+."""
        self._apply_vscode_theme(app, VSCODE_LIGHT)

    def _apply_vscode_theme(self, app, colors: dict[str, str]):
        """Применяет палитру и стили VS Code."""
        palette = QtGui.QPalette()
        role_colors = {
            QtGui.QPalette.ColorRole.Window: colors["bg"],
            QtGui.QPalette.ColorRole.WindowText: colors["fg"],
            QtGui.QPalette.ColorRole.Base: colors["surface"],
            QtGui.QPalette.ColorRole.AlternateBase: colors["panel"],
            QtGui.QPalette.ColorRole.ToolTipBase: colors["tooltip_bg"],
            QtGui.QPalette.ColorRole.ToolTipText: colors["tooltip_fg"],
            QtGui.QPalette.ColorRole.Text: colors["fg"],
            QtGui.QPalette.ColorRole.Button: colors["panel"],
            QtGui.QPalette.ColorRole.ButtonText: colors["fg"],
            QtGui.QPalette.ColorRole.BrightText: "#f48771",
            QtGui.QPalette.ColorRole.Link: colors["accent"],
            QtGui.QPalette.ColorRole.Highlight: colors["sel_bg"],
            QtGui.QPalette.ColorRole.HighlightedText: colors["sel_fg"],
            QtGui.QPalette.ColorRole.PlaceholderText: colors["muted"],
            QtGui.QPalette.ColorRole.Mid: colors["muted"],
            QtGui.QPalette.ColorRole.Midlight: colors["muted"],
            QtGui.QPalette.ColorRole.Dark: colors["border"],
            QtGui.QPalette.ColorRole.Shadow: "#000000",
        }
        for role, color in role_colors.items():
            palette.setColor(
                QtGui.QPalette.ColorGroup.All, role, QtGui.QColor(color)
            )
        app.setPalette(palette)
        values = dict(colors)
        values["check_icon"] = checkbox_icon_path().as_posix()
        values["spin_up_icon"] = _icon_file("spin_up.svg", SPIN_UP_SVG).as_posix()
        values["spin_down_icon"] = _icon_file("spin_down.svg", SPIN_DOWN_SVG).as_posix()
        app.setStyleSheet(VSCODE_STYLE.substitute(values))

    def _toggle_theme(self):
        """Переключает тему."""
        current = self.history.get("theme", "dark")
        new_theme = "dark" if current == "light" else "light"
        self._apply_theme(new_theme)
        if hasattr(self, "fields"):
            self._validate_fields()

    def _load_video_info(self, mp4_path: Path):
        """Запускает асинхронную загрузку метаданных видео."""
        mp4_str = str(mp4_path)

        # если уже в кэше — ничего не делаем
        if mp4_str in self._video_info_cache:
            return

        # отменяем старые воркеры для этого файла
        for worker in self._video_info_workers:
            if str(worker.mp4_path) == mp4_str and worker.isRunning():
                worker.requestInterruption()

        worker = VideoInfoWorker(mp4_path, self)
        worker.succeeded.connect(self._on_video_info_ready)
        worker.failed.connect(self._on_video_info_failed)
        # убираем воркер только после реального завершения потока
        worker.finished.connect(lambda: self._remove_video_info_worker(worker))
        self._video_info_workers.append(worker)
        worker.start()

    def _remove_video_info_worker(self, worker: VideoInfoWorker):
        if worker in self._video_info_workers:
            self._video_info_workers.remove(worker)
        worker.deleteLater()

    def _on_video_info_ready(self, video_path: str, info: dict):
        """Сохраняет метаданные и обновляет tooltip."""
        self._video_info_cache[video_path] = info

        # обновляем информацию в форме, если это текущее видео
        if self.doc.video_path and str(self.doc.video_path) == video_path:
            self._update_file_info(self.doc.video_path)

        # обновляем tooltip в списке (если список существует)
        if hasattr(self, "list_files"):
            for i in range(self.list_files.count()):
                item = self.list_files.item(i)
                if item.data(Qt.ItemDataRole.UserRole) == video_path:
                    self._update_item_tooltip(item)
                    # обновляем label с качеством
                    item.setText(self._item_label(Path(video_path)))
                    break

    def _update_item_tooltip(self, item: QListWidgetItem):
        """Обновляет tooltip с метаданными."""
        path = Path(item.data(Qt.ItemDataRole.UserRole))
        info = self._video_info_cache.get(str(path), {})

        lines = [str(path)]
        if info:
            if "quality" in info:
                lines.append(f"Качество: {info['quality']}")
            if "resolution" in info:
                lines.append(f"Разрешение: {info['resolution']}")
            if "codec" in info:
                lines.append(f"Кодек: {info['codec']}")
            if "duration" in info:
                mins = int(info["duration"] // 60)
                secs = int(info["duration"] % 60)
                lines.append(f"Длительность: {mins}:{secs:02d}")
            if "size_mb" in info:
                lines.append(f"Размер: {info['size_mb']:.1f} MB")

        item.setToolTip("\n".join(lines))

    def _on_video_info_failed(self, video_path: str):
        # можно добавить заглушку в кэш
        self._video_info_cache[video_path] = {}

    def _check_subtitles(self, mp4_path: Path) -> dict:
        """Проверяет наличие субтитров для видео."""
        base = mp4_path.stem
        folder = mp4_path.parent
        subs = {"en": False, "ru": False}
        if (folder / f"{base}.en.srt").exists():
            subs["en"] = True
        if (folder / f"{base}.ru.srt").exists():
            subs["ru"] = True
        if (folder / f"{base}.srt").exists():
            subs["ru"] = True
        if (folder / f"{base}.en.ass").exists():
            subs["en"] = True
        if (folder / f"{base}.ru.ass").exists():
            subs["ru"] = True
        if (folder / f"{base}.ass").exists():
            subs["ru"] = True
        if (folder / f"{base}.en.vtt").exists():
            subs["en"] = True
        if (folder / f"{base}.ru.vtt").exists():
            subs["ru"] = True
        if (folder / f"{base}.vtt").exists():
            subs["ru"] = True
        return subs

    def _open_initial_path(self, path: Path):
        try:
            path = path.expanduser().resolve()
        except Exception:
            path = path.expanduser()

        if self._single_mode:
            # в single_mode работаем только с файлами
            if path.is_dir():
                QMessageBox.warning(
                    self,
                    "Упрощённый режим",
                    "В режиме --single нужно указать путь к .nfo или .mp4 файлу, а не к папке.",
                )
                return
            suffix = path.suffix.lower()
            if suffix == ".mp4":
                nfo = path.with_suffix(".nfo")
                if nfo.exists():
                    self._loading = True
                    try:
                        self.doc.load(nfo)
                        self.doc.video_path = path
                        self._populate_from_doc()
                        self._dirty = False
                        self._update_title()
                        self.media_player.stop()

                        self.media_player.setSource(QUrl.fromLocalFile(str(path)))
                        if self.history.get("show_preview", True):
                            self._extract_preview_frame(path)
                        else:
                            self.video_preview.hide()
                            self.video_container.show()
                        self._load_video_info(path)
                        self._load_subtitles(path)
                        self._update_file_info(path)
                        self._validate_fields()
                    except Exception as e:
                        QMessageBox.critical(
                            self, "Ошибка", f"Не удалось открыть:\n{e}"
                        )
                    finally:
                        self._loading = False
                else:
                    # нет nfo — создаём пустой документ
                    self._loading = True
                    self.doc.new_empty(path)
                    self._populate_from_doc()
                    self._dirty = False
                    self._update_title()
                    self.media_player.stop()

                    self.media_player.setSource(QUrl.fromLocalFile(str(path)))
                    if self.history.get("show_preview", True):
                        self._extract_preview_frame(path)
                    else:
                        self.video_preview.hide()
                        self.video_container.show()
                    self._load_video_info(path)
                    self._load_subtitles(path)
                    self._update_file_info(path)
                    self._validate_fields()
                    self._loading = False
            elif suffix == ".nfo":
                mp4 = path.with_suffix(".mp4")
                self._loading = True
                try:
                    self.doc.load(path)
                    self.doc.video_path = mp4 if mp4.exists() else None
                    self._populate_from_doc()
                    self._dirty = False
                    self._update_title()
                    if self.doc.video_path:
                        self.media_player.stop()

                        self.media_player.setSource(
                            QUrl.fromLocalFile(str(self.doc.video_path))
                        )
                        if self.history.get("show_preview", True):
                            self._extract_preview_frame(self.doc.video_path)
                        else:
                            self.video_preview.hide()
                            self.video_container.show()
                        self._load_video_info(self.doc.video_path)
                        self._load_subtitles(self.doc.video_path)
                        self._update_file_info(self.doc.video_path)
                    self._validate_fields()
                except Exception as e:
                    QMessageBox.critical(self, "Ошибка", f"Не удалось открыть:\n{e}")
                finally:
                    self._loading = False
            else:
                QMessageBox.warning(
                    self, "Упрощённый режим", f"Неподдерживаемый тип файла: {suffix}"
                )
            return

        # обычный режим
        if path.is_dir():
            self._open_folder(path, autoload_first=True)
            return
        suffix = path.suffix.lower()
        if suffix == ".nfo":
            mp4 = path.with_suffix(".mp4")
            if mp4.exists():
                self._open_folder(path.parent, select=mp4)
            else:
                self._open_folder(path.parent, autoload_first=True)
            return
        if suffix == ".mp4":
            self._open_folder(path.parent, select=path)
            return
        self._open_folder(path.parent, autoload_first=True)

    def _build_ui(self):
        self._build_toolbar()
        self.statusBar().showMessage(
            "Откройте .nfo файл" if self._single_mode else "Откройте папку с видео"
        )

        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(8, 8, 8, 8)
        central.setLayout(main_layout)

        if self._single_mode:
            # упрощённый режим: только форма + правая панель
            inner = QSplitter(Qt.Orientation.Horizontal)
            inner.addWidget(self._build_form_panel())
            inner.addWidget(self._build_actors_panel())
            inner.setSizes([480, 460])
            inner.setStretchFactor(0, 1)
            inner.setStretchFactor(1, 1)
            main_layout.addWidget(inner)
        else:
            # полный режим
            outer = QSplitter(Qt.Orientation.Horizontal)
            main_layout.addWidget(outer)
            outer.addWidget(self._build_file_panel())

            inner = QSplitter(Qt.Orientation.Horizontal)
            inner.addWidget(self._build_form_panel())
            inner.addWidget(self._build_actors_panel())
            inner.setSizes([480, 460])
            inner.setStretchFactor(0, 1)
            inner.setStretchFactor(1, 1)

            outer.addWidget(inner)
            outer.setSizes([280, 900])
            outer.setStretchFactor(0, 0)
            outer.setStretchFactor(1, 1)
            outer.setChildrenCollapsible(False)

    def _icon_color(self) -> str:
        """Цвет монохромных иконок под текущую тему."""
        return "#cccccc" if self.history.get("theme", "dark") == "dark" else "#424242"

    def _theme_icon(self, name: str) -> QtGui.QIcon:
        """Монохромная SVG-иконка в цвете текущей темы."""
        return svg_icon(name, self._icon_color())

    def _refresh_theme_icons(self):
        """Перекрашивает все иконки приложения под текущую тему."""
        if hasattr(self, "_theme_actions"):
            for action, name in self._theme_actions:
                action.setIcon(self._theme_icon(name))
        if hasattr(self, "act_theme"):
            name = "sun" if self.history.get("theme", "dark") == "dark" else "moon"
            self.act_theme.setIcon(self._theme_icon(name))
        if hasattr(self, "_icon_buttons"):
            for button, name in self._icon_buttons:
                button.setIcon(self._theme_icon(name))
        if hasattr(self, "btn_stop"):
            self.btn_stop.setIcon(self._theme_icon("stop"))
        if hasattr(self, "btn_play"):
            playing = (
                self.media_player.playbackState()
                == QMediaPlayer.PlaybackState.PlayingState
            )
            self.btn_play.setIcon(self._theme_icon("pause" if playing else "play"))
        if hasattr(self, "lbl_volume"):
            name = "volume_off" if self._is_muted else "volume"
            self.lbl_volume.setPixmap(self._theme_icon(name).pixmap(16, 16))

    def _build_toolbar(self):
        tb = QToolBar("Главная")
        tb.setMovable(False)
        tb.setIconSize(QSize(16, 16))
        tb.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.addToolBar(tb)

        self._theme_actions: list[tuple[QAction, str]] = []

        if not self._single_mode:
            act_folder = QAction(self._theme_icon("folder"), "Папка", self)
            act_folder.setShortcut(QKeySequence("Ctrl+O"))
            act_folder.setToolTip("Открыть папку (Ctrl+O)")
            act_folder.triggered.connect(self.open_folder)
            tb.addAction(act_folder)
            self._theme_actions.append((act_folder, "folder"))

        act_file = QAction(self._theme_icon("file"), "Файл", self)
        act_file.setShortcut(
            QKeySequence("Ctrl+Shift+O")
            if not self._single_mode
            else QKeySequence("Ctrl+O")
        )
        act_file.setToolTip(
            "Открыть .nfo файл" + ("" if self._single_mode else " (Ctrl+Shift+O)")
        )
        act_file.triggered.connect(self.open_file)
        tb.addAction(act_file)
        self._theme_actions.append((act_file, "file"))

        tb.addSeparator()

        act_save = QAction(self._theme_icon("save"), "Сохранить", self)
        act_save.setShortcut(QKeySequence("Ctrl+S"))
        act_save.setToolTip("Сохранить (Ctrl+S)")
        act_save.triggered.connect(self.save_file)
        tb.addAction(act_save)
        self._theme_actions.append((act_save, "save"))

        if not self._single_mode:
            tb.addSeparator()
            act_refresh = QAction(self._theme_icon("refresh"), "Обновить", self)
            act_refresh.setShortcut(QKeySequence("F5"))
            act_refresh.setToolTip("Обновить список файлов (F5)")
            act_refresh.triggered.connect(self.refresh_file_list)
            tb.addAction(act_refresh)
            self._theme_actions.append((act_refresh, "refresh"))

        tb.addSeparator()

        act_templates = QAction(
            self._theme_icon("templates"), "Шаблоны", self
        )
        act_templates.setToolTip("Шаблоны метаданных")
        act_templates.triggered.connect(self.open_templates_dialog)
        tb.addAction(act_templates)
        self._theme_actions.append((act_templates, "templates"))

        tb.addSeparator()

        act_settings = QAction(
            self._theme_icon("settings"), "Настройки", self
        )
        act_settings.setToolTip("Настройки")
        act_settings.triggered.connect(self.open_settings_dialog)
        tb.addAction(act_settings)
        self._theme_actions.append((act_settings, "settings"))

        tb.addSeparator()

        theme_icon = "sun" if self.history.get("theme", "dark") == "dark" else "moon"
        self.act_theme = QAction(
            self._theme_icon(theme_icon), "Тема", self
        )
        self.act_theme.setToolTip("Переключить тему")
        self.act_theme.triggered.connect(self._toggle_theme)
        tb.addAction(self.act_theme)

    def _build_file_panel(self) -> QWidget:
        panel = QWidget()
        panel.setMinimumWidth(220)
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 4, 0)
        panel.setLayout(layout)

        header = QHBoxLayout()
        title = QLabel("Видео (.mp4)")
        title.setStyleSheet("font-weight: 600;")
        header.addWidget(title)
        header.addStretch()
        self.lbl_file_count = QLabel("0")
        self.lbl_file_count.setStyleSheet("color: palette(mid);")
        header.addWidget(self.lbl_file_count)
        layout.addLayout(header)

        legend = QLabel("● — есть .nfo, ○ — нет, [EN/RU] — субтитры")
        legend.setStyleSheet("color: palette(mid); font-size: 11px;")
        layout.addWidget(legend)

        self.lbl_folder = QLabel("Папка не выбрана")
        self.lbl_folder.setWordWrap(True)
        self.lbl_folder.setStyleSheet("color: palette(mid);")
        self.lbl_folder.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        layout.addWidget(self.lbl_folder)

        self.file_filter = QLineEdit()
        self.file_filter.setPlaceholderText("Фильтр…")
        self.file_filter.setClearButtonEnabled(True)
        self.file_filter.textChanged.connect(self._apply_file_filter)
        layout.addWidget(self.file_filter)

        self.list_files = QListWidget()
        self.list_files.setAlternatingRowColors(True)
        self.list_files.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        self.list_files.setUniformItemSizes(True)
        self.list_files.currentItemChanged.connect(self._on_file_current_changed)
        self.list_files.itemClicked.connect(self._on_file_double_clicked)
        self.list_files.itemDoubleClicked.connect(self.browse_original_file)
        layout.addWidget(self.list_files, 1)

        self.list_files.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.list_files.customContextMenuRequested.connect(self._show_file_context_menu)

        self.chk_recursive = QCheckBox("Включая подпапки")
        self.chk_recursive.setChecked(bool(self.history.get("recursive")))
        self.chk_recursive.toggled.connect(self._on_recursive_toggled)
        layout.addWidget(self.chk_recursive)

        btns = QHBoxLayout()
        btn_folder = QPushButton("Папка…")
        btn_folder.clicked.connect(self.open_folder)
        btn_refresh = QPushButton("Обновить")
        btn_refresh.clicked.connect(self.refresh_file_list)
        btns.addWidget(btn_folder)
        btns.addWidget(btn_refresh)
        layout.addLayout(btns)

        return panel

    def _show_file_context_menu(self, position):
        """Показывает контекстное меню для элемента списка."""
        item = self.list_files.itemAt(position)
        if item is None:
            return

        menu = QMenu(self)
        act_rename = menu.addAction("Переименовать")
        act_rename.triggered.connect(lambda: self._rename_file(item))

        menu.exec(self.list_files.mapToGlobal(position))

    def _rename_file(self, item: QListWidgetItem):
        """Переименовывает видеофайл и связанные файлы."""
        mp4_path = Path(item.data(Qt.ItemDataRole.UserRole))
        if not mp4_path.exists():
            QMessageBox.warning(self, "Ошибка", f"Файл не найден:\n{mp4_path}")
            return

        # диалог ввода нового имени
        new_name, ok = QInputDialog.getText(
            self,
            "Переименовать",
            "Новое имя файла:",
            text=mp4_path.name,
        )
        if not ok or not new_name.strip():
            return

        new_name = new_name.strip()
        if not new_name.lower().endswith(".mp4"):
            new_name += ".mp4"

        if new_name == mp4_path.name:
            return

        new_path = mp4_path.parent / new_name
        if new_path.exists():
            QMessageBox.warning(
                self, "Ошибка", f"Файл с таким именем уже существует:\n{new_path}"
            )
            return

        # собираем все связанные файлы
        base = mp4_path.stem
        new_base = new_path.stem
        files_to_rename = [
            (mp4_path, new_path),
            (mp4_path.with_suffix(".nfo"), new_path.with_suffix(".nfo")),
            (
                mp4_path.parent / f"{base}.en.srt",
                new_path.parent / f"{new_base}.en.srt",
            ),
            (
                mp4_path.parent / f"{base}.ru.srt",
                new_path.parent / f"{new_base}.ru.srt",
            ),
            (mp4_path.parent / f"{base}.srt", new_path.parent / f"{new_base}.srt"),
            (mp4_path.parent / f"{base}.ass", new_path.parent / f"{new_base}.ass"),
        ]

        # переименовываем
        renamed = []
        try:
            for old, new in files_to_rename:
                if old.exists():
                    old.rename(new)
                    renamed.append((old, new))
        except Exception as e:
            # откатываем изменения при ошибке
            for old, new in reversed(renamed):
                try:
                    new.rename(old)
                except Exception:
                    pass
            QMessageBox.critical(self, "Ошибка", f"Не удалось переименовать файл:\n{e}")
            return

        # обновляем список
        self._scan_and_fill(select=new_path)
        self.statusBar().showMessage(f"Переименовано: {new_path.name}", 3000)

    def _build_form_panel(self) -> QWidget:
        left = QWidget()
        left_layout = QVBoxLayout()
        left_layout.setContentsMargins(4, 0, 4, 0)
        left.setLayout(left_layout)

        form = QWidget()
        form_layout = QVBoxLayout()
        form_layout.setContentsMargins(0, 0, 0, 0)
        form.setLayout(form_layout)

        self.fields = {}
        for name in NAMES:
            lbl = QLabel(TITLES[name])
            if name == "plot":
                widget = QTextEdit()
                widget.setAcceptRichText(False)
                widget.setMinimumHeight(90)
                widget.setSizePolicy(
                    QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
                )
                row = QVBoxLayout()
                row.addWidget(lbl)
                row.addWidget(widget)
            else:
                widget = QLineEdit()
                row = QVBoxLayout()
                row.addWidget(lbl)
                if name == "title":
                    h = QHBoxLayout()
                    h.addWidget(widget)
                    btn_fill_title = QPushButton()
                    btn_fill_title.setProperty("role", "icon")
                    btn_fill_title.setIcon(self._theme_icon("reset"))
                    btn_fill_title.setIconSize(QSize(14, 14))
                    btn_fill_title.setFixedWidth(30)
                    btn_fill_title.setToolTip(
                        "Автозаполнить именем файла (без расширения)"
                    )
                    btn_fill_title.clicked.connect(self._fill_title_from_filename)
                    h.addWidget(btn_fill_title)
                    self._icon_buttons.append((btn_fill_title, "reset"))
                    row.addLayout(h)
                elif name == "original_filename":
                    h = QHBoxLayout()
                    h.addWidget(widget)
                    btn_fill = QPushButton()
                    btn_fill.setProperty("role", "icon")
                    btn_fill.setIcon(self._theme_icon("reset"))
                    btn_fill.setIconSize(QSize(14, 14))
                    btn_fill.setFixedWidth(30)
                    btn_fill.setToolTip("Автозаполнить именем видео")
                    btn_fill.clicked.connect(self._fill_original_filename)
                    h.addWidget(btn_fill)
                    self._icon_buttons.append((btn_fill, "reset"))
                    btn_browse = QPushButton()
                    btn_browse.setProperty("role", "icon")
                    btn_browse.setIcon(self._theme_icon("open"))
                    btn_browse.setIconSize(QSize(14, 14))
                    btn_browse.setFixedWidth(30)
                    btn_browse.setToolTip("Открыть медиафайл")
                    btn_browse.clicked.connect(self.browse_original_file)
                    h.addWidget(btn_browse)
                    self._icon_buttons.append((btn_browse, "open"))
                    row.addLayout(h)
                else:
                    row.addWidget(widget)
            self.fields[name] = widget
            form_layout.addLayout(row)

        left_layout.addWidget(form, 1)

        left_layout.addWidget(self._build_list_box("Студии", "studios"))
        left_layout.addWidget(self._build_list_box("Теги", "tags"))

        self.video_preview = AspectRatioLabel()
        self.video_preview.setFixedHeight(200)
        self.video_preview.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.video_preview.setCursor(Qt.CursorShape.PointingHandCursor)
        left_layout.addWidget(self.video_preview, 1)

        # контейнер для видео + overlay субтитров
        self.video_container = QWidget()
        self.video_container.setFixedHeight(200)
        video_container_layout = QVBoxLayout()
        video_container_layout.setContentsMargins(0, 0, 0, 0)
        video_container_layout.setSpacing(0)
        self.video_container.setLayout(video_container_layout)

        self.video_widget = QVideoWidget()
        self.video_widget.setStyleSheet("background: #2b2b2b;")
        self.video_widget.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        # self.video_widget.hide()
        video_container_layout.addWidget(self.video_widget, 1)

        left_layout.addWidget(self.video_container, 1)

        self.video_slider = ClickableSlider(Qt.Orientation.Horizontal)
        self.video_slider.setEnabled(False)
        self.video_slider.sliderPressed.connect(self._on_slider_pressed)
        self.video_slider.sliderReleased.connect(self._on_slider_released)
        self.video_slider.sliderMoved.connect(self._on_slider_moved)
        left_layout.addWidget(self.video_slider)

        self.video_preview.installEventFilter(self)
        self.video_widget.installEventFilter(self)

        # субтитры под видео
        self.subtitle_label = QLabel()
        self.subtitle_label.setAlignment(
            Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom
        )
        self.subtitle_label.setWordWrap(True)
        self.subtitle_label.setTextFormat(Qt.TextFormat.RichText)
        self.subtitle_label.setStyleSheet(
            "background: rgba(0, 0, 0, 200); color: white; "
            "padding: 8px 16px; border-radius: 4px; "
            "font-size: 16px; min-height: 30px;"
        )
        self.subtitle_label.hide()
        left_layout.addWidget(self.subtitle_label)

        # кнопки управления
        video_btns = QHBoxLayout()
        self.btn_play = QPushButton()
        self.btn_play.setProperty("role", "icon")
        self.btn_play.setIcon(self._theme_icon("play"))
        self.btn_play.setFixedWidth(40)
        self.btn_play.setToolTip("Воспроизвести / пауза")
        self.btn_play.clicked.connect(self._toggle_play)
        self.btn_stop = QPushButton()
        self.btn_stop.setProperty("role", "icon")
        self.btn_stop.setIcon(self._theme_icon("stop"))
        self.btn_stop.setFixedWidth(40)
        self.btn_stop.setToolTip("Остановить")
        self.btn_stop.clicked.connect(self._stop_video)
        video_btns.addWidget(self.btn_play)
        video_btns.addWidget(self.btn_stop)
        video_btns.addStretch()

        self.lbl_volume = QLabel()
        self.lbl_volume.setPixmap(self._theme_icon("volume").pixmap(16, 16))
        self.lbl_volume.setCursor(Qt.CursorShape.PointingHandCursor)
        self.lbl_volume.setToolTip("Клик — mute/unmute")
        self.lbl_volume.installEventFilter(self)
        video_btns.addWidget(self.lbl_volume)
        self.volume_slider = ClickableSlider(Qt.Orientation.Horizontal)
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setValue(100)
        self.volume_slider.setFixedWidth(100)
        self.volume_slider.setToolTip("Громкость")
        self.volume_slider.valueChanged.connect(self._on_volume_changed)
        video_btns.addWidget(self.volume_slider)

        self.lbl_time = QLabel("00:00 / 00:00")
        self.lbl_time.setStyleSheet("color: palette(mid); font-family: monospace;")
        video_btns.addWidget(self.lbl_time)

        # кнопка переключения субтитров
        self.btn_subtitles = QPushButton("Субтитры: нет")
        self.btn_subtitles.setFixedWidth(140)
        self.btn_subtitles.setToolTip("Переключить язык субтитров")
        self.btn_subtitles.clicked.connect(self._cycle_subtitles)
        self.btn_subtitles.setEnabled(False)
        video_btns.addWidget(self.btn_subtitles)

        left_layout.addLayout(video_btns)

        self.media_player = QMediaPlayer()
        self.audio_output = QAudioOutput()
        self.media_player.setAudioOutput(self.audio_output)
        self.media_player.setVideoOutput(self.video_widget)
        self.media_player.positionChanged.connect(self._update_time_display)
        self.media_player.durationChanged.connect(self._update_duration)
        self._video_duration = 0

        self._slider_pressed = False

        return left

    def _fill_title_from_filename(self):
        """Заполняет поле title именем видео без расширения."""
        if self.doc.video_path:
            title = self.doc.video_path.stem
            self.fields["title"].setText(title)
            self._mark_dirty()

    def _fill_original_filename(self):
        """Заполняет поле original_filename именем текущего видео."""
        if self.doc.video_path:
            self.fields["original_filename"].setText(self.doc.video_path.name)
            self._mark_dirty()
            self._set_field_state(self.fields["original_filename"], "")

    def _update_file_info(self, mp4_path: Path):
        """Обновляет отображение информации о файле."""
        if not mp4_path or not mp4_path.exists():
            self.lbl_file_info.setText("Файл не найден")
            return

        lines = []

        # имя файла
        lines.append(f"<b>Файл:</b> {mp4_path.name}")

        # качество и метаданные
        info = self._video_info_cache.get(str(mp4_path), {})
        if info:
            if "quality" in info:
                lines.append(f"<b>Качество:</b> {info['quality']}")
            if "resolution" in info:
                lines.append(f"<b>Разрешение:</b> {info['resolution']}")
            if "codec" in info:
                lines.append(f"<b>Кодек:</b> {info['codec']}")
            if "duration" in info:
                mins = int(info["duration"] // 60)
                secs = int(info["duration"] % 60)
                lines.append(f"<b>Длительность:</b> {mins}:{secs:02d}")
            if "size_mb" in info:
                lines.append(f"<b>Размер:</b> {info['size_mb']:.1f} MB")
        else:
            lines.append("<i>Загрузка метаданных...</i>")

        # субтитры
        subs = self._check_subtitles(mp4_path)
        sub_list = []
        if subs["en"]:
            sub_list.append("Английские")
        if subs["ru"]:
            sub_list.append("Русские")
        if sub_list:
            lines.append(f"<b>Субтитры:</b> {', '.join(sub_list)}")
        else:
            lines.append("<b>Субтитры:</b> нет")

        self.lbl_file_info.setText("<br>".join(lines))

    def _on_volume_changed(self, value: int):
        """Устанавливает громкость (0-100 -> 0.0-1.0)."""
        self.audio_output.setVolume(value / 100.0)

    def _build_list_box(self, title: str, kind: str) -> QWidget:
        box = QWidget()
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 8, 0, 0)
        box.setLayout(layout)
        layout.addWidget(QLabel(title))
        lst = QListWidget()
        lst.setMaximumHeight(120)
        layout.addWidget(lst)
        row = QHBoxLayout()
        btn_add = QPushButton("Добавить")
        btn_remove = QPushButton("Удалить")
        row.addWidget(btn_add)
        row.addWidget(btn_remove)
        layout.addLayout(row)

        if kind == "studios":
            self.list_studios = lst
            btn_add.clicked.connect(self.add_studio)
            btn_remove.clicked.connect(self.remove_studio)
        elif kind == "genres":
            self.list_genres = lst
            btn_add.clicked.connect(self.add_genre)
            btn_remove.clicked.connect(self.remove_genre)
        else:
            self.list_tags = lst
            btn_add.clicked.connect(self.add_tag)
            btn_remove.clicked.connect(self.remove_tag)
        return box

    def _build_actors_panel(self) -> QWidget:
        right = QWidget()
        right_layout = QVBoxLayout()
        right_layout.setContentsMargins(4, 0, 0, 0)
        right.setLayout(right_layout)

        right_layout.addWidget(QLabel("Актёры"))
        self.table_actors = QTableWidget(0, 2)
        self.table_actors.setHorizontalHeaderLabels(["Имя", "Роль"])
        self.table_actors.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.table_actors.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.table_actors.itemChanged.connect(self._on_actor_item_changed)
        right_layout.addWidget(self.table_actors, 1)

        aa = QHBoxLayout()
        btn_add_actor = QPushButton("Добавить актёра")
        btn_add_actor.clicked.connect(self.add_actor)
        btn_remove_actor = QPushButton("Удалить актёра")
        btn_remove_actor.clicked.connect(self.remove_actor)
        aa.addWidget(btn_add_actor)
        aa.addWidget(btn_remove_actor)
        aa.addStretch()
        right_layout.addLayout(aa)

        right_layout.addWidget(self._build_list_box("Жанры", "genres"))

        right_layout.addWidget(QLabel("Исходный XML (предпросмотр)"))
        self.raw_xml = QTextEdit()
        self.raw_xml.setReadOnly(True)
        self.raw_xml.setMinimumHeight(300)
        right_layout.addWidget(self.raw_xml)

        # Информация о файле
        info_box = QWidget()
        info_layout = QVBoxLayout()
        info_layout.setContentsMargins(0, 0, 0, 8)
        info_box.setLayout(info_layout)

        info_title = QLabel("Информация о файле")
        info_title.setStyleSheet("font-weight: 600;")
        info_layout.addWidget(info_title)

        self.lbl_file_info = QLabel()
        self.lbl_file_info.setWordWrap(True)
        self.lbl_file_info.setStyleSheet(
            "background: palette(alternate-base); padding: 8px; border-radius: 4px;"
        )
        self.lbl_file_info.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        info_layout.addWidget(self.lbl_file_info)

        right_layout.addWidget(info_box)

        return right

    def _connect_dirty_signals(self):
        for name, widget in self.fields.items():
            if isinstance(widget, QTextEdit):
                widget.textChanged.connect(self._mark_dirty)
            else:
                widget.textChanged.connect(self._mark_dirty)
            if isinstance(widget, QLineEdit):
                widget.textChanged.connect(self._validate_fields)

    def _mark_dirty(self, *_args):
        if self._loading:
            return
        if not self._dirty:
            self._dirty = True
            self._update_title()
            self._refresh_current_list_mark()

    def _on_actor_item_changed(self, _item):
        self._mark_dirty()

    def _update_title(self):
        if self.doc.path:
            name = self.doc.path.name
            mark = " •" if self._dirty else ""
            new_mark = " [новый]" if self._is_new_document() else ""
            self.setWindowTitle(f"{name}{new_mark}{mark} — NFO Editor")
        else:
            self.setWindowTitle("NFO Editor")

    def _is_new_document(self) -> bool:
        """Документ считается 'новым', если nfo-файл ещё не сохранён на диск."""
        if not self.doc.path:
            return True
        return not self.doc.path.exists()

    def _refresh_current_list_mark(self):
        current_mp4 = self.doc.video_path
        current_res = None
        if current_mp4:
            try:
                current_res = current_mp4.resolve()
            except Exception:
                current_res = current_mp4

        # обновляем tooltip в списке (если список существует)
        if hasattr(self, "list_files"):
            for i in range(self.list_files.count()):
                item = self.list_files.item(i)
                path = Path(item.data(Qt.ItemDataRole.UserRole))
                label = self._item_label(path)
                if (
                    current_res is not None
                    and self._dirty
                    and self._paths_equal(path, current_res)
                ):
                    label = f"{label} •"
                item.setText(label)

    def _item_label(self, mp4_path: Path) -> str:
        """Формирует подпись элемента списка с маркерами."""
        base = self._display_name(mp4_path)
        nfo_path = mp4_path.with_suffix(".nfo")
        prefix = "● " if nfo_path.exists() else "○ "

        # маркеры субтитров
        subs = self._check_subtitles(mp4_path)
        sub_marks = []
        if subs["en"]:
            sub_marks.append("EN")
        if subs["ru"]:
            sub_marks.append("RU")

        sub_suffix = f" [{', '.join(sub_marks)}] " if sub_marks else ""

        return prefix + base

    def _display_name(self, path: Path) -> str:
        if self.current_folder and self.chk_recursive.isChecked():
            try:
                return str(path.relative_to(self.current_folder))
            except ValueError:
                return path.name
        return path.name

    def _elide_folder(self, folder: Path) -> str:
        text = str(folder)
        if len(text) <= 48:
            return text
        return "…" + text[-47:]

    def _paths_equal(self, a: Path, b) -> bool:
        try:
            return Path(a).resolve() == Path(b).resolve()
        except Exception:
            return Path(a) == Path(b)

    # ---------- folder / file list ----------
    def open_folder(self):
        start = str(self.current_folder) if self.current_folder else ""
        path = QFileDialog.getExistingDirectory(self, "Открыть папку с видео", start)
        if not path:
            return
        if not self._confirm_leave():
            return
        self._open_folder(Path(path), autoload_first=True)

    def _on_recursive_toggled(self, checked: bool):
        self.history["recursive"] = bool(checked)
        save_history(self.history)
        if self.current_folder:
            select = self.doc.video_path
            self._scan_and_fill(select=select)

    def refresh_file_list(self):
        if not self.current_folder:
            self.statusBar().showMessage("Сначала откройте папку", 3000)
            return
        self._scan_and_fill(select=self.doc.video_path)
        self.statusBar().showMessage("Список файлов обновлён", 2000)

    def _open_folder(
        self,
        folder: Path,
        select: Optional[Path] = None,
        autoload_first: bool = False,
    ):
        folder = Path(folder)
        if not folder.is_dir():
            QMessageBox.warning(self, "Ошибка", f"Это не папка:\n{folder}")
            return
        self.current_folder = folder
        self.history["last_folder"] = str(folder)
        save_history(self.history)
        self.lbl_folder.setText(self._elide_folder(folder))
        self.lbl_folder.setToolTip(str(folder))
        self._scan_and_fill(select=select)

        target: Optional[Path] = None
        if select is not None:
            target = Path(select)
        elif autoload_first and self._mp4_paths:
            target = self._mp4_paths[0]

        if target is not None:
            self._load_for_mp4(target)
        elif not self._mp4_paths:
            self._clear_editor()
            self.statusBar().showMessage("В папке нет .mp4 файлов", 4000)

    def _scan_and_fill(self, select: Optional[Path] = None):
        folder = self.current_folder
        if folder is None:
            return
        files = sorted(
            iter_mp4_files(folder, self.chk_recursive.isChecked()),
            key=lambda p: str(p).casefold(),
        )
        self._mp4_paths = files
        visible_n = 0

        self._ignore_selection = True
        self.list_files.clear()
        select_item = None
        select_res = None
        if select is not None:
            try:
                select_res = Path(select).resolve()
            except Exception:
                select_res = Path(select)

        for path in files:
            label = self._item_label(path)
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, str(path))
            item.setData(Qt.ItemDataRole.UserRole + 1, self._build_search_text(path))
            item.setToolTip(str(path))
            # если nfo ещё нет — делаем текст чуть бледнее
            nfo_path = path.with_suffix(".nfo")
            if not nfo_path.exists():
                palette = self.list_files.palette()
                color = palette.color(
                    palette.ColorGroup.Disabled, palette.ColorRole.Text
                )

                item.setForeground(QBrush(color))
            self.list_files.addItem(item)
            self._update_item_tooltip(item)
            if select_res is not None and self._paths_equal(path, select_res):
                select_item = item

        self._apply_file_filter()
        for i in range(self.list_files.count()):
            if not self.list_files.item(i).isHidden():
                visible_n += 1
        self.lbl_file_count.setText(str(len(files)))

        if select_item is not None:
            self.list_files.setCurrentItem(select_item)
        self._ignore_selection = False
        self._refresh_current_list_mark()

        if self.current_folder:
            extra = f", показано {visible_n}" if visible_n != len(files) else ""
            self.statusBar().showMessage(f"{folder} — {len(files)} .mp4{extra}", 4000)

    def _apply_file_filter(self):
        q = self.file_filter.text().strip().casefold()
        for i in range(self.list_files.count()):
            item = self.list_files.item(i)
            if not q:
                item.setHidden(False)
                continue
            search_text = item.data(Qt.ItemDataRole.UserRole + 1) or ""
            item.setHidden(q not in search_text.casefold())

    def _on_file_current_changed(self, current: Optional[QListWidgetItem], _previous):
        if self._ignore_selection or current is None:
            return
        mp4_path = Path(current.data(Qt.ItemDataRole.UserRole))
        if self.doc.video_path and self._paths_equal(mp4_path, self.doc.video_path):
            return
        if not self._confirm_leave():
            self._reselect_current_doc()
            return
        self._load_for_mp4(mp4_path)

    def _on_file_double_clicked(self, item: QListWidgetItem):
        mp4_path = Path(item.data(Qt.ItemDataRole.UserRole))
        if self.doc.video_path and self._paths_equal(mp4_path, self.doc.video_path):
            return
        if not self._confirm_leave():
            self._reselect_current_doc()
            return
        self._load_for_mp4(mp4_path)

    def _reselect_current_doc(self):
        current_mp4 = self.doc.video_path
        if not current_mp4:
            return
        self._ignore_selection = True
        target = None
        try:
            current_res = current_mp4.resolve()
        except Exception:
            current_res = current_mp4
        for i in range(self.list_files.count()):
            item = self.list_files.item(i)
            p = Path(item.data(Qt.ItemDataRole.UserRole))
            if self._paths_equal(p, current_res):
                target = item
                break
        if target is not None:
            self.list_files.setCurrentItem(target)
        self._ignore_selection = False

    def _load_for_mp4(self, mp4_path: Path) -> bool:
        """Загружает .nfo для данного .mp4, либо создаёт пустой документ."""
        mp4_path = Path(mp4_path)
        nfo_path = mp4_path.with_suffix(".nfo")
        try:
            self._loading = True
            if nfo_path.exists():
                self.doc.load(nfo_path)
                # на всякий случай явно выставим video_path
                self.doc.video_path = mp4_path
            else:
                self.doc.new_empty(mp4_path)
            self._populate_from_doc()
            self._validate_fields()

            # проверяем совпадение original_filename с именем видео
            if self.doc.video_path:
                current_filename = self.fields["original_filename"].text().strip()
                expected_filename = self.doc.video_path.name
                if current_filename and current_filename != expected_filename:
                    self.statusBar().showMessage(
                        f"⚠ original_filename не совпадает с именем видео: {current_filename} ≠ {expected_filename}",
                        5000,
                    )
                if current_filename and current_filename != expected_filename:
                    self._set_field_state(
                        self.fields["original_filename"], "warning"
                    )
                else:
                    self._set_field_state(self.fields["original_filename"], "")

            self._dirty = False
            self._update_title()
            self._reselect_current_doc()
            self._refresh_current_list_mark()
            status = (
                f"{nfo_path}"
                if nfo_path.exists()
                else f"{nfo_path} (новый, не сохранён)"
            )

            # загружаем видео в плеер
            self.media_player.stop()
            self.media_player.setSource(QUrl.fromLocalFile(str(mp4_path)))
            self._load_subtitles(mp4_path)
            if self.history.get("show_preview", True):
                self._extract_preview_frame(mp4_path)
            else:
                # превью отключено — сразу показываем плеер
                self.video_preview.hide()
                self.video_container.show()
            self.video_slider.setEnabled(False)
            self.video_slider.setValue(0)
            self._video_duration = 0
            self.lbl_time.setText("00:00 / 00:00")
            self.btn_play.setIcon(self._theme_icon("play"))

            self.statusBar().showMessage(status, 4000)
            self._update_file_info(mp4_path)
            self._load_video_info(mp4_path)
            return True
        except Exception as e:
            QMessageBox.critical(
                self, "Ошибка", f"Не удалось открыть файл:\n{nfo_path}\n\n{e}"
            )
            return False
        finally:
            self._loading = False

    def _clear_editor(self):
        self._loading = True
        self.doc = NfoDocument()
        self.lbl_file_info.setText("Файл не выбран")
        for name, widget in self.fields.items():
            if isinstance(widget, QTextEdit):
                widget.setPlainText("")
            else:
                widget.setText("")
        self.list_studios.clear()
        self.list_genres.clear()
        self.list_tags.clear()
        self.table_actors.setRowCount(0)
        self.raw_xml.setPlainText("")
        self._dirty = False
        self._update_title()
        self._loading = False

    def _confirm_leave(self) -> bool:
        if not self._dirty:
            return True
        name = self.doc.path.name if self.doc.path else "документ"
        box = QMessageBox(self)
        box.setWindowTitle("Несохранённые изменения")
        box.setText(f"Файл «{name}» изменён.")
        box.setInformativeText("Сохранить изменения перед переключением?")
        box.setIcon(QMessageBox.Icon.Question)
        btn_save = box.addButton("Сохранить", QMessageBox.ButtonRole.AcceptRole)
        box.addButton("Не сохранять", QMessageBox.ButtonRole.DestructiveRole)
        btn_cancel = box.addButton("Отмена", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(btn_save)
        box.exec()
        clicked = box.clickedButton()
        if clicked is btn_cancel:
            return False
        if clicked is btn_save:
            return self.save_file()
        self._dirty = False
        return True

    def closeEvent(self, event: QCloseEvent):
        self.media_player.stop()
        if self._confirm_leave():
            self._stop_workers()
            event.accept()
        else:
            event.ignore()

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent):
        urls = event.mimeData().urls()
        if not urls:
            return
        path = Path(urls[0].toLocalFile())
        if not path.exists():
            return
        if not self._confirm_leave():
            return
        suffix = path.suffix.lower()
        if path.is_dir():
            self._open_folder(path, autoload_first=True)
        elif suffix == ".mp4":
            self._open_folder(path.parent, select=path)
        elif suffix == ".nfo":
            # ищем соответствующий mp4
            mp4 = path.with_suffix(".mp4")
            if mp4.exists():
                self._open_folder(path.parent, select=mp4)
            else:
                self._open_folder(path.parent, autoload_first=True)
        else:
            self._open_folder(path.parent, autoload_first=True)

    def browse_original_file(self):
        # приоритет — video_path, потом папка nfo
        if self.doc.video_path and self.doc.video_path.exists():
            target = self.doc.video_path
        else:
            filename = self.fields["original_filename"].text().strip()
            if not filename:
                QMessageBox.warning(self, "Ошибка", "Поле пустое")
                return
            base_dir = self.doc.path.parent if self.doc.path else None
            target_str = os.path.join(str(base_dir), filename) if base_dir else filename
            target = Path(target_str)

        if not target.exists():
            QMessageBox.warning(self, "Ошибка", f"Файл не найден: {target}")
            return
        try:
            if sys.platform.startswith("darwin"):
                subprocess.Popen(["open", str(target)])
            elif os.name == "nt":
                os.startfile(str(target))  # type: ignore[attr-defined]
            else:
                for cmd in (
                    [
                        "mpv",
                        "--start=" + str(self.media_player.position() / 1000),
                        str(target),
                    ],
                    ["xdg-open", str(target)],
                ):
                    try:
                        subprocess.Popen(cmd)
                        break
                    except FileNotFoundError:
                        continue
                else:
                    raise FileNotFoundError("mpv / xdg-open")
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось открыть файл: {e}")

    def open_file(self):
        start = ""
        if self.doc.path:
            start = str(self.doc.path.parent)
        elif self.current_folder:
            start = str(self.current_folder)

        if self._single_mode:
            # в упрощённом режиме — диалог выбора .nfo файла
            path, _ = QFileDialog.getOpenFileName(
                self,
                "Открыть .nfo",
                start,
                "NFO files (*.nfo);;XML files (*.xml);;All files (*)",
            )
            if not path:
                return
            if not self._confirm_leave():
                return
            p = Path(path)
            try:
                self._loading = True
                self.doc.load(p)
                # ищем соответствующий mp4
                mp4 = p.with_suffix(".mp4")
                self.doc.video_path = mp4 if mp4.exists() else None
                self._populate_from_doc()
                self._dirty = False
                self._update_title()
                self.statusBar().showMessage(str(p), 4000)
                if self.doc.video_path:
                    self.media_player.stop()

                    self.media_player.setSource(
                        QUrl.fromLocalFile(str(self.doc.video_path))
                    )
                    self._video_duration = 0
                    self.video_slider.setEnabled(False)
                    self.video_slider.setValue(0)
                    if self.history.get("show_preview", True):
                        self._extract_preview_frame(self.doc.video_path)
                    else:
                        self.video_preview.hide()
                        self.video_widget.show()
                    self._load_video_info(self.doc.video_path)
                    self._load_subtitles(self.doc.video_path)
                    self._update_file_info(self.doc.video_path)
                self._validate_fields()
            except Exception as e:
                QMessageBox.critical(self, "Ошибка", f"Не удалось открыть файл:\n{e}")
            finally:
                self._loading = False
        else:
            # обычный режим — диалог выбора .nfo с привязкой к папке
            path, _ = QFileDialog.getOpenFileName(
                self,
                "Открыть .nfo напрямую",
                start,
                "NFO files (*.nfo);;XML files (*.xml);;All files (*)",
            )
            if not path:
                return
            if not self._confirm_leave():
                return
            p = Path(path)
            mp4 = p.with_suffix(".mp4")
            if mp4.exists():
                self._open_folder(p.parent, select=mp4)
            else:
                self._open_folder(p.parent, autoload_first=True)

    def save_file(self) -> bool:
        if not self.doc.path:
            return self.save_file_as()
        try:
            errors = self._validate_fields()
            if errors:
                box = QMessageBox(self)
                box.setWindowTitle("Предупреждение")
                box.setText("Обнаружены проблемы с полями:")
                box.setInformativeText("\n".join(f"• {e}" for e in errors))
                box.setIcon(QMessageBox.Icon.Warning)
                box.setStandardButtons(
                    QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Cancel
                )
                box.setDefaultButton(QMessageBox.StandardButton.Cancel)
                if box.exec() != QMessageBox.StandardButton.Save:
                    return False

            self._update_doc_from_ui()
            self.doc.save()
            self._dirty = False
            self._update_title()
            # обновляем маркер ●/○ у текущего элемента (nfo теперь существует)
            self._refresh_current_list_mark()
            self.statusBar().showMessage(f"Сохранено: {self.doc.path}", 3000)
            return True
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось сохранить файл:\n{e}")
            return False

    def save_file_as(self) -> bool:
        start = (
            str(self.doc.path)
            if self.doc.path
            else (str(self.current_folder) if self.current_folder else "")
        )
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Сохранить как",
            start,
            "NFO files (*.nfo);;XML files (*.xml);;All files (*)",
        )
        if not path:
            return False
        try:
            self._update_doc_from_ui()
            self.doc.save(Path(path))
            self._dirty = False
            if self.current_folder is None:
                self.current_folder = Path(path).parent
            self._scan_and_fill(select=self.doc.video_path)
            self._update_title()
            self.statusBar().showMessage(f"Сохранено: {path}", 3000)
            return True
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось сохранить файл:\n{e}")
            return False

    def _populate_from_doc(self):
        if self.doc.root is None:
            return
        for name in NAMES:
            value = self.doc.get_text(name)
            widget = self.fields[name]
            if isinstance(widget, QTextEdit):
                widget.setPlainText(value)
            else:
                widget.setText(value)

        self.list_studios.clear()
        for s in self.doc.get_studios():
            self.list_studios.addItem(s)

        self.list_genres.clear()
        for g in self.doc.get_genres():
            self.list_genres.addItem(g)

        self.list_tags.clear()
        for t in self.doc.get_tags():
            self.list_tags.addItem(t)

        self.table_actors.blockSignals(True)
        self.table_actors.setRowCount(0)
        for name, role in self.doc.get_actors():
            r = self.table_actors.rowCount()
            self.table_actors.insertRow(r)
            self.table_actors.setItem(r, 0, QTableWidgetItem(name))
            self.table_actors.setItem(r, 1, QTableWidgetItem(role))
        self.table_actors.blockSignals(False)

        self._refresh_raw()

    def _update_doc_from_ui(self):
        for name in NAMES:
            widget = self.fields[name]
            text = (
                widget.toPlainText() if isinstance(widget, QTextEdit) else widget.text()
            )
            self.doc.set_text(name, text)

        studios = [
            self.list_studios.item(i).text() for i in range(self.list_studios.count())
        ]
        self.doc.set_studios(studios)

        genres = [
            self.list_genres.item(i).text() for i in range(self.list_genres.count())
        ]
        self.doc.set_genres(genres)

        tags = [self.list_tags.item(i).text() for i in range(self.list_tags.count())]
        self.doc.set_tags(tags)

        actors = []
        for r in range(self.table_actors.rowCount()):
            name_item = self.table_actors.item(r, 0)
            role_item = self.table_actors.item(r, 1)
            name = name_item.text() if name_item else ""
            role = role_item.text() if role_item else ""
            actors.append((name, role))
        self.doc.set_actors(actors)
        self._refresh_raw()

    def _refresh_raw(self):
        if self.doc.tree is None or self.doc.root is None:
            self.raw_xml.setPlainText("")
            return
        try:
            self.doc._indent(self.doc.root)
            xml_bytes = ET.tostring(self.doc.root, encoding="utf-8")
            xml_text = xml_bytes.decode("utf-8")
        except Exception:
            xml_text = "(Не удалось показать XML-превью)"
        self.raw_xml.setPlainText(xml_text)

    # ---------- UI actions with history ----------
    def _pick_from_history(
        self, title: str, label: str, items: list[str]
    ) -> Optional[str]:
        items = sorted(set(items), key=str.casefold) if items else [""]
        text, ok = QInputDialog.getItem(
            self,
            title,
            label,
            items,
            0,
            editable=True,
        )
        if ok and text.strip():
            return text.strip()
        return None

    def add_studio(self):
        text = self._pick_from_history(
            "Добавить студию",
            "Название студии (можно выбрать из истории или ввести новое):",
            self.history.get("studios", []),
        )
        if text:
            self.list_studios.addItem(text)
            add_to_history_list(self.history, "studios", text)
            self._mark_dirty()

    def remove_studio(self):
        for item in self.list_studios.selectedItems():
            self.list_studios.takeItem(self.list_studios.row(item))
            self._mark_dirty()

    def add_genre(self):
        text = self._pick_from_history(
            "Добавить жанр",
            "Название жанра (можно выбрать из истории или ввести новое):",
            self.history.get("genres", []),
        )
        if text:
            self.list_genres.addItem(text)
            add_to_history_list(self.history, "genres", text)
            self._mark_dirty()

    def remove_genre(self):
        for item in self.list_genres.selectedItems():
            self.list_genres.takeItem(self.list_genres.row(item))
            self._mark_dirty()

    def add_tag(self):
        text = self._pick_from_history(
            "Добавить тег",
            "Тег (можно выбрать из истории или ввести новое):",
            self.history.get("tags", []),
        )
        if text:
            self.list_tags.addItem(text)
            add_to_history_list(self.history, "tags", text)
            self._mark_dirty()

    def remove_tag(self):
        items = self.list_tags.selectedItems()
        for it in items:
            self.list_tags.takeItem(self.list_tags.row(it))
            self._mark_dirty()

    def add_actor(self):
        names = sorted(
            {
                a.get("name", "")
                for a in self.history.get("actors", [])
                if a.get("name")
            },
            key=str.casefold,
        )
        name = self._pick_from_history(
            "Актёр — имя",
            "Имя (можно выбрать из истории или ввести новое):",
            names or [""],
        )
        if not name:
            return
        roles_for_name = [
            a.get("role", "")
            for a in self.history.get("actors", [])
            if a.get("name") == name and a.get("role")
        ]
        all_roles = sorted(
            {
                a.get("role", "")
                for a in self.history.get("actors", [])
                if a.get("role")
            },
            key=str.casefold,
        )
        role_items = roles_for_name + [r for r in all_roles if r not in roles_for_name]
        if not role_items:
            role_items = [""]
        role, ok = QInputDialog.getItem(
            self,
            "Актёр — роль",
            "Роль (можно выбрать из истории или ввести новую, можно оставить пустой):",
            role_items,
            0,
            editable=True,
        )
        if not ok:
            return
        name = name.strip() if name else ""
        role = role.strip() if role else ""
        self.table_actors.blockSignals(True)
        r = self.table_actors.rowCount()
        self.table_actors.insertRow(r)
        self.table_actors.setItem(r, 0, QTableWidgetItem(name))
        self.table_actors.setItem(r, 1, QTableWidgetItem(role))
        self.table_actors.blockSignals(False)
        add_actor_to_history(self.history, name, role)
        self._mark_dirty()

    def remove_actor(self):
        sel = self.table_actors.selectionModel().selectedRows()
        rows = sorted([s.row() for s in sel], reverse=True)
        if not rows:
            return
        self.table_actors.blockSignals(True)
        for r in rows:
            self.table_actors.removeRow(r)
        self.table_actors.blockSignals(False)
        self._mark_dirty()

    def _toggle_play(self):
        self.video_preview.hide()
        self.video_container.show()
        self.video_widget.setFocus()
        if self.media_player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.media_player.pause()
            self.btn_play.setIcon(self._theme_icon("play"))
        else:
            self.media_player.play()
            self.btn_play.setIcon(self._theme_icon("pause"))

    def _pause_video(self):
        self.video_preview.hide()
        self.video_container.show()
        self.media_player.pause()
        self.btn_play.setIcon(self._theme_icon("play"))

    def _stop_video(self):
        self.video_preview.hide()
        self.video_container.show()
        self.media_player.stop()
        self.media_player.setPosition(0)
        self.btn_play.setIcon(self._theme_icon("play"))

    def _build_search_text(self, mp4_path: Path) -> str:
        """Собирает строку для поиска: имя файла + поля из .nfo (если есть)."""
        parts = [mp4_path.name]
        nfo_path = mp4_path.with_suffix(".nfo")
        if nfo_path.exists():
            try:
                tree = ET.parse(nfo_path)
                root = tree.getroot()
                # простые текстовые поля
                for tag in ("title", "originaltitle", "year", "plot"):
                    el = root.find(tag)
                    if el is not None and el.text:
                        parts.append(el.text.strip())
                # set/name
                set_el = root.find("set")
                if set_el is not None:
                    name_el = set_el.find("name")
                    if name_el is not None and name_el.text:
                        parts.append(name_el.text.strip())
                # повторяющиеся поля
                for tag in ("genre", "tag", "studio"):
                    for el in root.findall(tag):
                        if el.text:
                            parts.append(el.text.strip())
                # актёры
                for actor in root.findall("actor"):
                    name = actor.findtext("name") or ""
                    role = actor.findtext("role") or ""
                    if name:
                        parts.append(name.strip())
                    if role:
                        parts.append(role.strip())
            except Exception:
                pass
        return " ".join(parts)

    def _format_time(self, ms: int) -> str:
        """Форматирует миллисекунды в MM:SS или HH:MM:SS."""
        if ms < 0:
            ms = 0
        seconds = ms // 1000
        minutes = seconds // 60
        hours = minutes // 60
        seconds %= 60
        minutes %= 60
        if hours > 0:
            return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
        return f"{minutes:02d}:{seconds:02d}"

    def _update_time_display(self, position: int):
        current = self._format_time(position)
        total = self._format_time(self._video_duration)
        self.lbl_time.setText(f"{current} / {total}")
        if not self._slider_pressed:
            self.video_slider.setValue(position)
        # обновляем субтитры
        self._update_subtitle_display(position)

    def _update_duration(self, duration: int):
        self._video_duration = duration
        self.video_slider.setRange(0, duration)
        self.video_slider.setEnabled(duration > 0)
        self._update_time_display(self.media_player.position())

    def _on_slider_pressed(self):
        self._slider_pressed = True

    def _on_slider_released(self):
        self._slider_pressed = False
        # финальная перемотка на отпущенную позицию
        # self.media_player.setPosition(self.video_slider.value())

    def _on_slider_moved(self, position: int):
        # обновляем label времени и перематываем видео
        self._update_time_display(position)
        self.media_player.setPosition(position)

    def eventFilter(self, obj, event):

        if obj == self.video_container and event.type() == event.Type.Resize:
            # позиционируем overlay внизу контейнера
            w = self.video_container.width()
            h = self.video_container.height()
            label_w = max(100, w - 40)
            label_h = self.subtitle_label.sizeHint().height()
            self.subtitle_label.setFixedWidth(label_w)
            self.subtitle_label.move((w - label_w) // 2, h - label_h - 10)
            self.subtitle_label.raise_()
            return False

        if obj == self.video_preview and event.type() == event.Type.MouseButtonPress:
            # клик по превью — запускаем воспроизведение
            self.video_preview.hide()
            self.video_container.show()
            self.video_widget.setFocus()
            self._toggle_play()
            return True

        if obj == self.video_widget:
            if event.type() == event.Type.KeyPress:
                key = event.key()
                pos = self.media_player.position()
                duration = self.media_player.duration()
                new_pos = pos

                if key == Qt.Key.Key_Left:
                    new_pos = max(0, pos - 10_000)
                elif key == Qt.Key.Key_Right:
                    new_pos = pos + 10_000
                    if duration > 0:
                        new_pos = min(duration, new_pos)
                elif key == Qt.Key.Key_Up:
                    new_pos = pos + 60_000
                    if duration > 0:
                        new_pos = min(duration, new_pos)
                elif key == Qt.Key.Key_Down:
                    new_pos = max(0, pos - 60_000)
                elif key == Qt.Key.Key_Space:
                    self._toggle_play()
                    return True
                elif Qt.Key.Key_0 <= key <= Qt.Key.Key_9:
                    # цифры 0–9 — перемотка на 0–90 % длительности
                    if duration <= 0:
                        return True
                    new_pos = int(duration * (key - Qt.Key.Key_0) / 10)
                elif key == Qt.Key.Key_Escape:
                    self._stop_video()
                    return True
                else:
                    return super().eventFilter(obj, event)

                self.media_player.setPosition(new_pos)
                return True

            if event.type() == event.Type.MouseButtonPress:
                # клик по видео — ставим/снимаем с паузы
                self._toggle_play()
                return True
            elif event.type() == event.Type.MouseButtonDblClick:
                self._pause_video()
                self.browse_original_file()
                return True
        if obj == self.lbl_volume and event.type() == event.Type.MouseButtonPress:
            self._toggle_mute()
            return True

        return super().eventFilter(obj, event)

    def _toggle_mute(self):
        """Переключает mute/unmute."""
        if self._is_muted:
            # снимаем mute — возвращаем предыдущую громкость
            self.volume_slider.setValue(self._previous_volume)
            self.lbl_volume.setPixmap(self._theme_icon("volume").pixmap(16, 16))
            self._is_muted = False
        else:
            # включаем mute — сохраняем текущую громкость и ставим 0
            self._previous_volume = self.volume_slider.value()
            self.volume_slider.setValue(0)
            self.lbl_volume.setPixmap(self._theme_icon("volume_off").pixmap(16, 16))
            self._is_muted = True

    def _extract_preview_frame(self, mp4_path: Path):
        """Запускает асинхронное извлечение кадра."""
        if not self.history.get("show_preview", True):
            self.video_preview.hide()
            self.video_container.show()
            return
        mp4_str = str(mp4_path)
        self._current_preview_path = mp4_str

        # отменяем старые воркеры
        for worker in self._preview_workers:
            if worker.isRunning():
                worker.requestInterruption()

        # очищаем старое превью сразу
        self.video_preview.clear()
        self.video_preview.show()
        self.video_container.hide()

        worker = PreviewWorker(mp4_path, self)
        worker.succeeded.connect(self._on_preview_ready)
        worker.failed.connect(self._on_preview_failed)
        # удаляем воркер только после реального завершения потока
        worker.finished.connect(lambda: self._remove_worker(worker))
        self._preview_workers.append(worker)
        worker.start()

    def _video_is_active(self) -> bool:
        """True, если видео уже запущено (идёт воспроизведение или пауза)."""
        return (
            self.media_player.playbackState()
            != QMediaPlayer.PlaybackState.StoppedState
        )

    def _remove_worker(self, worker: PreviewWorker):
        """Удаляет завершённый воркер из списка."""
        if worker in self._preview_workers:
            self._preview_workers.remove(worker)
        worker.deleteLater()

    def _cleanup_workers(self):
        self._preview_workers = [w for w in self._preview_workers if w.isRunning()]

    def _stop_workers(self):
        """Прерывает и дожидается завершения всех фоновых потоков."""
        workers = [*self._preview_workers, *self._video_info_workers]
        for worker in workers:
            if worker.isRunning():
                worker.requestInterruption()
        for worker in workers:
            if worker.isRunning():
                worker.wait(2000)

    def _on_preview_ready(self, video_path: str, tmp_path: str):
        """Вызывается в главном потоке, когда кадр готов."""
        # игнорируем, если уже загружено другое видео или видео воспроизводится
        if video_path != self._current_preview_path or self._video_is_active():
            try:
                os.unlink(tmp_path)
            except Exception:
                pass
            return
        pixmap = QPixmap(tmp_path)
        try:
            os.unlink(tmp_path)
        except Exception:
            pass
        if pixmap.isNull():
            return
        self.video_preview.setPixmap(pixmap)
        self.video_preview.show()
        self.video_container.hide()

    def _on_preview_failed(self, video_path: str):
        if video_path != self._current_preview_path or self._video_is_active():
            return
        self.video_preview.clear()
        self.video_preview.setText("Нет превью")
        self.video_preview.show()
        self.video_container.hide()

    def _get_current_metadata(self) -> dict:
        """Возвращает текущие жанры/теги/студии из формы."""
        return {
            "genres": [
                self.list_genres.item(i).text() for i in range(self.list_genres.count())
            ],
            "tags": [
                self.list_tags.item(i).text() for i in range(self.list_tags.count())
            ],
            "studios": [
                self.list_studios.item(i).text()
                for i in range(self.list_studios.count())
            ],
        }

    def _on_templates_changed(self, templates: dict):
        """Обновляет историю при изменении шаблонов в диалоге."""
        self.history["templates"] = templates
        save_history(self.history)

    def _apply_template(self, name: str):
        """Применяет шаблон к текущему документу."""
        tpl = self.history.get("templates", {}).get(name)
        if not tpl:
            return

        # спрашиваем режим: заменить или добавить
        box = QMessageBox(self)
        box.setWindowTitle("Применить шаблон")
        box.setText(f"Как применить шаблон «{name}»?")
        btn_replace = box.addButton("Заменить", QMessageBox.ButtonRole.AcceptRole)
        btn_add = box.addButton("Добавить к текущим", QMessageBox.ButtonRole.YesRole)
        btn_cancel = box.addButton("Отмена", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(btn_replace)
        box.exec()
        clicked = box.clickedButton()
        if clicked is btn_cancel:
            return
        mode = "replace" if clicked is btn_replace else "add"

        # жанры
        if mode == "replace":
            self.list_genres.clear()
        existing_genres = {
            self.list_genres.item(i).text() for i in range(self.list_genres.count())
        }
        for g in tpl.get("genres", []):
            if g and g not in existing_genres:
                self.list_genres.addItem(g)

        # теги
        if mode == "replace":
            self.list_tags.clear()
        existing_tags = {
            self.list_tags.item(i).text() for i in range(self.list_tags.count())
        }
        for t in tpl.get("tags", []):
            if t and t not in existing_tags:
                self.list_tags.addItem(t)

        # студии
        if mode == "replace":
            self.list_studios.clear()
        existing_studios = {
            self.list_studios.item(i).text() for i in range(self.list_studios.count())
        }
        for s in tpl.get("studios", []):
            if s and s not in existing_studios:
                self.list_studios.addItem(s)

        self._mark_dirty()
        self.statusBar().showMessage(f"Шаблон «{name}» применён", 3000)

    def open_templates_dialog(self):
        """Открывает диалог шаблонов и применяет выбранный."""
        dlg = TemplatesDialog(self.history.get("templates", {}), self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.result_template:
            print("accept")
            self._apply_template(dlg.result_template)

    def _set_field_state(self, widget: QWidget, state: str):
        """Выставляет подсветку поля (warning/error) через QSS."""
        current = widget.property("state") or ""
        if current == state:
            return
        widget.setProperty("state", state)
        widget.style().unpolish(widget)
        widget.style().polish(widget)

    def _validate_fields(self):
        """Проверяет корректность полей и подсвечивает ошибки."""
        errors = []

        # проверка года
        year_widget = self.fields["year"]
        year_text = year_widget.text().strip()
        if year_text:
            if not year_text.isdigit() or len(year_text) != 4:
                self._set_field_state(year_widget, "error")
                errors.append("Год должен быть 4 цифры")
            else:
                year = int(year_text)
                if year < 1888 or year > 2100:  # разумный диапазон
                    self._set_field_state(year_widget, "error")
                    errors.append("Год вне разумного диапазона (1888-2100)")
                else:
                    self._set_field_state(year_widget, "")
        else:
            self._set_field_state(year_widget, "")

        # проверка title (обязательное)
        title_widget = self.fields["title"]
        title_text = title_widget.text().strip()
        if not title_text:
            self._set_field_state(title_widget, "warning")
            errors.append("Title не заполнен")
        else:
            self._set_field_state(title_widget, "")

        # проверка original_filename (обязательное)
        filename_widget = self.fields["original_filename"]
        filename_text = filename_widget.text().strip()
        if not filename_text:
            self._set_field_state(filename_widget, "warning")
            errors.append("Original filename не заполнен")
        else:
            # проверяем совпадение с именем видео
            if self.doc.video_path and filename_text != self.doc.video_path.name:
                self._set_field_state(filename_widget, "error")
                errors.append("Original filename не совпадает с именем видео")
            else:
                self._set_field_state(filename_widget, "")

        return errors

    def open_settings_dialog(self):
        """Открывает диалог настроек и применяет изменения."""
        dlg = SettingsDialog(self.history, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.history.update(dlg.settings)
            save_history(self.history)
            self._apply_subtitle_style()
            self._update_subtitle_button()
            self._update_subtitle_display(self.media_player.position())
            self.statusBar().showMessage("Настройки сохранены", 2000)

    def _apply_subtitle_style(self):
        """Применяет размер шрифта субтитров из настроек."""
        size = self.history.get("subtitle_font_size", 16)
        self.subtitle_label.setStyleSheet(
            f"background: rgba(0, 0, 0, 180); color: white; "
            f"padding: 6px 12px; border-radius: 4px; "
            f"font-size: {size}px; margin: 10px;"
        )

    def _subtitles_enabled(self) -> bool:
        """Включено ли отображение субтитров в настройках."""
        return bool(self.history.get("show_subtitles", True))

    def _load_subtitles(self, mp4_path: Path):
        """Загружает субтитры для видео (SRT и ASS)."""
        self._subtitles = {}
        self._available_sub_langs = []
        self._current_sub_lang = None

        base = mp4_path.stem
        folder = mp4_path.parent

        for lang, suffixes in [
            ("en", [".en.srt", ".en.ass"]),
            ("ru", [".ru.srt", ".ru.ass", ".ass"]),
        ]:
            for suffix in suffixes:
                path = folder / f"{base}{suffix}"
                if suffix.endswith(".srt"):
                    subs = SubtitleParser.parse(path)
                elif suffix.endswith(".ass"):
                    subs = AssParser.parse(path)
                else:
                    subs = None

                if subs:
                    print(f"has subs subs = {subs}")
                    self._subtitles[lang] = subs
                    self._available_sub_langs.append(lang)
                    break  # если нашли SRT, не ищем ASS для этого языка

        # выбираем первый доступный язык
        if self._available_sub_langs:
            if "ru" in self._available_sub_langs:
                self._current_sub_lang = "ru"
            else:
                self._current_sub_lang = self._available_sub_langs[0]

        self._update_subtitle_button()

    def _update_subtitle_button(self):
        """Обновляет текст кнопки субтитров и видимость подписи."""
        if not self._available_sub_langs:
            self.btn_subtitles.setText("Субтитры: нет")
            self.btn_subtitles.setEnabled(False)
            self.subtitle_label.hide()
            self.video_preview.setFixedHeight(270)
            self.video_container.setFixedHeight(270)
        else:
            self.btn_subtitles.setEnabled(True)
            lang_names = {"en": "EN", "ru": "RU"}
            if self._current_sub_lang and self._subtitles_enabled():
                self.btn_subtitles.setText(
                    f"Субтитры: {lang_names.get(self._current_sub_lang, self._current_sub_lang)}"
                )
                self.video_preview.setFixedHeight(200)
                self.video_container.setFixedHeight(200)
            else:
                self.btn_subtitles.setText("Субтитры: выкл")
                self.subtitle_label.hide()
                self.video_preview.setFixedHeight(270)
                self.video_container.setFixedHeight(270)

    def _cycle_subtitles(self):
        """Переключает язык субтитров: выкл → ru → en → выкл."""
        if not self._available_sub_langs:
            return
        # порядок: None → ru → en → None
        order = [None]
        for lang in ["ru", "en"]:
            if lang in self._available_sub_langs:
                order.append(lang)
        try:
            idx = order.index(self._current_sub_lang)
        except ValueError:
            idx = -1
        self._current_sub_lang = order[(idx + 1) % len(order)]
        self._update_subtitle_button()
        if self._current_sub_lang is None:
            self.subtitle_label.hide()
        else:
            # обновим сразу текущую позицию
            self._update_subtitle_display(self.media_player.position())

    def _update_subtitle_display(self, position: int):
        """Обновляет текст субтитров по текущей позиции."""
        if not self._subtitles_enabled() or self._current_sub_lang is None:
            self.subtitle_label.hide()
            return
        subs = self._subtitles.get(self._current_sub_lang, [])
        if not subs:
            self.subtitle_label.hide()
            return
        # бинарный поиск подходящей субтитры
        text = None
        for start, end, t in subs:
            if start <= position <= end:
                text = t
                break
            if start > position:
                break
        if text:
            self.subtitle_label.setText(text)
            self.subtitle_label.show()
        else:
            self.subtitle_label.hide()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("NFO Editor")
    app.setOrganizationName("nfo_editor")

    # определяем режим по типу аргумента
    initial = None
    single_mode = False
    if len(sys.argv) > 1:
        arg = sys.argv[1]
        initial = arg
        p = Path(arg).expanduser()
        if p.is_file():
            single_mode = True

    win = NfoEditorWindow(initial, single_mode=single_mode)
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
