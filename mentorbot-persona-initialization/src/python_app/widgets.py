from PySide6.QtCore import QDate, QRect, Qt, Signal
from PySide6.QtGui import QColor, QFontMetrics, QIcon, QPainter, QPalette, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QDateEdit,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QSizePolicy,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTreeWidget,
    QTreeWidgetItem,
    QSlider,
    QWidget,
)

from i18n import tr

USER = int(Qt.ItemDataRole.UserRole)
ID_ROLE = USER
PROGRESS_ROLE = USER + 2
TAGS_ROLE = USER + 3
SORT_ROLE = USER + 4
CARD_ROLE = USER + 6

COL_NAME, COL_TAGS, COL_PROGRESS, COL_LENGTH, COL_LAST, COL_PLAYS, COL_ADDED = range(7)

HISTORY_COLORS = {
    "file_added": "#94a3b8", "file_renamed": "#a78bfa", "file_moved": "#a78bfa",
    "file_missing": "#ef4444", "file_deleted": "#ef4444", "folder_added": "#38bdf8",
    "folder_removed": "#fb7185", "played": "#22c55e", "resumed": "#2dd4bf",
    "completed": "#facc15", "bookmark_added": "#f97316", "bookmark_edited": "#fb923c",
    "bookmark_deleted": "#ef4444", "note_added": "#60a5fa", "note_edited": "#818cf8",
    "note_deleted": "#ef4444", "tag_added": "#f472b6", "tag_removed": "#f472b6",
    "backup_exported": "#34d399", "backup_imported": "#34d399",
}

HISTORY_COLORS_LIGHT = {
    "file_added": "#64748b", "file_renamed": "#6d28d9", "file_moved": "#6d28d9",
    "file_missing": "#dc2626", "file_deleted": "#dc2626", "folder_added": "#0284c7",
    "folder_removed": "#e11d48", "played": "#15803d", "resumed": "#0f766e",
    "completed": "#b45309", "bookmark_added": "#c2410c", "bookmark_edited": "#ea580c",
    "bookmark_deleted": "#dc2626", "note_added": "#1d4ed8", "note_edited": "#4338ca",
    "note_deleted": "#dc2626", "tag_added": "#be185d", "tag_removed": "#be185d",
    "backup_exported": "#047857", "backup_imported": "#047857",
}

THEMES = {
    "indigo_night": {
        "is_light": False, "font_family": '"Segoe UI", "Tahoma", sans-serif',
        "sidebar_width": 210, "details_width": 380, "radius": 12, "btn_radius": 8,
        "play_radius": 24, "play_w": 48, "play_h": 48, "border_w": 1, "slider_h": 6,
        "bg": "#0f1420", "sidebar": "#131a2b", "player": "#151c30", "card": "#1a2238",
        "continue_card": "#1d2447", "input": "#182036", "tree": "#121929", "tree_alt": "#151d30",
        "border": "#1f2940", "border_strong": "#2f3d66", "text": "#e6e9f2", "muted": "#8b95ad",
        "accent": "#7c5cff", "accent2": "#22d3ee", "accent_text": "#ffffff",
        "selected": "#3a2f8f", "selected_text": "#ffffff", "nav_active": "#2b2160",
        "progress_bg": "#2b3345", "progress_done": "#22c55e", "progress_mid": "#f59e0b",
        "danger_bg": "#4a1f2b", "danger_border": "#7a2c40", "danger_text": "#ffffff",
    },
    "obsidian": {
        "is_light": False,
        "font_family": '"Segoe UI", "Tahoma", sans-serif',
        "sidebar_width": 215, "details_width": 380, "radius": 10, "btn_radius": 7,
        "play_radius": 24, "play_w": 48, "play_h": 48, "border_w": 1, "slider_h": 6,
        "bg": "#111318", "sidebar": "#0d0f14", "player": "#161922", "card": "#1c202b",
        "continue_card": "#1c2233", "input": "#13161d", "tree": "#14171f", "tree_alt": "#171b24",
        "border": "#242936", "border_strong": "#333a4d", "text": "#f1f3f9", "muted": "#8b93a7",
        "accent": "#5b7cfa", "accent2": "#38bdf8", "accent_text": "#ffffff",
        "selected": "#2a3556", "selected_text": "#ffffff", "nav_active": "#1e2436",
        "progress_bg": "#262c3a", "progress_done": "#2ecc8d", "progress_mid": "#f2b94b",
        "danger_bg": "#3b1c24", "danger_border": "#6e2c3a", "danger_text": "#ff9aa8",
    },
    "light_minimal": {
        "is_light": True, "font_family": '"Segoe UI", "Tahoma", sans-serif',
        "sidebar_width": 220, "details_width": 380, "radius": 10, "btn_radius": 8,
        "play_radius": 22, "play_w": 44, "play_h": 44, "border_w": 1, "slider_h": 6,
        "bg": "#f5f7fb", "sidebar": "#ffffff", "player": "#ffffff", "card": "#ffffff",
        "continue_card": "#eff6ff", "input": "#f1f5f9", "tree": "#ffffff", "tree_alt": "#f8fafc",
        "border": "#e2e8f0", "border_strong": "#cbd5e1", "text": "#0f172a", "muted": "#64748b",
        "accent": "#2563eb", "accent2": "#3b82f6", "accent_text": "#ffffff",
        "selected": "#dbeafe", "selected_text": "#1e3a8a", "nav_active": "#eff6ff",
        "progress_bg": "#e2e8f0", "progress_done": "#16a34a", "progress_mid": "#d97706",
        "danger_bg": "#fee2e2", "danger_border": "#fca5a5", "danger_text": "#991b1b",
    },
    "cyber_terminal": {
        "is_light": False, "font_family": '"Cascadia Mono", "Consolas", "Courier New", monospace',
        "sidebar_width": 225, "details_width": 400, "radius": 0, "btn_radius": 0,
        "play_radius": 0, "play_w": 54, "play_h": 40, "border_w": 1, "slider_h": 4,
        "bg": "#05070b", "sidebar": "#070b10", "player": "#080d14", "card": "#0b121c",
        "continue_card": "#091a16", "input": "#040609", "tree": "#06090f", "tree_alt": "#090e17",
        "border": "#12352c", "border_strong": "#00c980", "text": "#d8fff0", "muted": "#5ea88d",
        "accent": "#00ff9c", "accent2": "#00d4ff", "accent_text": "#03120b",
        "selected": "#0d3b2c", "selected_text": "#00ff9c", "nav_active": "#0a291f",
        "progress_bg": "#102920", "progress_done": "#00ff9c", "progress_mid": "#facc15",
        "danger_bg": "#2b0912", "danger_border": "#ff3864", "danger_text": "#ff85a1",
    },
    "warm_paper": {
        "is_light": True, "font_family": '"Georgia", "Palatino Linotype", "Tahoma", serif',
        "sidebar_width": 215, "details_width": 390, "radius": 5, "btn_radius": 4,
        "play_radius": 10, "play_w": 52, "play_h": 42, "border_w": 1, "slider_h": 5,
        "bg": "#f4ede2", "sidebar": "#ebe1d2", "player": "#efe6d8", "card": "#fbf7f0",
        "continue_card": "#f6ead9", "input": "#fffdf9", "tree": "#fbf7f0", "tree_alt": "#f5eee3",
        "border": "#d8cbb8", "border_strong": "#bfa98e", "text": "#2c221e", "muted": "#746358",
        "accent": "#b45309", "accent2": "#d97706", "accent_text": "#ffffff",
        "selected": "#e8d5bd", "selected_text": "#2c221e", "nav_active": "#dfd0ba",
        "progress_bg": "#dfd3c3", "progress_done": "#2f7d4d", "progress_mid": "#b45309",
        "danger_bg": "#f5d0cb", "danger_border": "#c97a72", "danger_text": "#7c221b",
    },
    "spotify_pill": {
        "is_light": False, "font_family": '"Segoe UI", "Tahoma", sans-serif',
        "sidebar_width": 230, "details_width": 380, "radius": 18, "btn_radius": 16,
        "play_radius": 25, "play_w": 50, "play_h": 50, "border_w": 0, "slider_h": 8,
        "bg": "#121212", "sidebar": "#000000", "player": "#181818", "card": "#242424",
        "continue_card": "#1b3324", "input": "#2a2a2a", "tree": "#161616", "tree_alt": "#1a1a1a",
        "border": "#282828", "border_strong": "#3e3e3e", "text": "#ffffff", "muted": "#b3b3b3",
        "accent": "#1db954", "accent2": "#1ed760", "accent_text": "#000000",
        "selected": "#2a3b30", "selected_text": "#1ed760", "nav_active": "#282828",
        "progress_bg": "#333333", "progress_done": "#1db954", "progress_mid": "#f59e0b",
        "danger_bg": "#421c21", "danger_border": "#8c2f39", "danger_text": "#ffb3b8",
    },
    "nordic_slate": {
        "is_light": False, "font_family": '"Segoe UI", "Tahoma", sans-serif',
        "sidebar_width": 215, "details_width": 370, "radius": 8, "btn_radius": 6,
        "play_radius": 14, "play_w": 54, "play_h": 44, "border_w": 1, "slider_h": 6,
        "bg": "#2e3440", "sidebar": "#272c36", "player": "#3b4252", "card": "#3b4252",
        "continue_card": "#354457", "input": "#2b303c", "tree": "#333947", "tree_alt": "#2e3440",
        "border": "#434c5e", "border_strong": "#4c566a", "text": "#eceff4", "muted": "#9aa5ba",
        "accent": "#88c0d0", "accent2": "#81a1c1", "accent_text": "#1f242d",
        "selected": "#4c566a", "selected_text": "#88c0d0", "nav_active": "#434c5e",
        "progress_bg": "#4c566a", "progress_done": "#a3be8c", "progress_mid": "#ebcb8b",
        "danger_bg": "#4c2c34", "danger_border": "#bf616a", "danger_text": "#f3d5d8",
    },
}


ICON_PACKS = {
    "studio": {
        "logo": "\U0001F3A7  ", "lib": "\U0001F4DA  ", "rec": "\U0001F551  ",
        "search": "\U0001F50D  ", "hist": "\U0001F4DC  ", "open": "\U0001F3B5  ",
        "set": "\u2699  ", "keys": "\u2328  ", "more": "\u22EF  ", "details": "\U0001F4CB  ",
        "prev": "\u23EE", "back": "\u23EA", "play": "\u25B6", "pause": "\u23F8",
        "fwd": "\u23E9", "next": "\u23ED", "vol": "\U0001F50A", "mute": "\U0001F507",
        "bm": "\U0001F516  ", "note": "\U0001F4DD  ",
    },
    "modern_cards": {
        "logo": "\u25C8  ", "lib": "\u25EB  ", "rec": "\u25F7  ",
        "search": "\u2315  ", "hist": "\u2630  ", "open": "+  ",
        "set": "\u2699  ", "keys": "\u2328  ", "more": "\u22EE  ", "details": "\u25A5  ",
        "prev": "\u23EE", "back": "\u21BA", "play": "\u25B6", "pause": "\u275A\u275A",
        "fwd": "\u21BB", "next": "\u23ED", "vol": "\U0001F50A", "mute": "\U0001F507",
        "bm": "\u2605  ", "note": "\u270E  ",
    },
    "minimal_zen": {
        "logo": "\u25CF", "lib": "\u25A4", "rec": "\u25F7", "search": "\u2316", "hist": "\u2261",
        "open": "+", "set": "\u2699", "keys": "?", "more": "\u22EF  ", "details": "\u25EB  ",
        "prev": "\u2039\u2039", "back": "\u2039", "play": "\u25BA", "pause": "\u275A\u275A",
        "fwd": "\u203A", "next": "\u203A\u203A", "vol": "VOL", "mute": "MUTE",
        "bm": "+ ", "note": "\u270E ",
    },
    "retro_deck": {
        "logo": "[::] ", "lib": "[LIB] ", "rec": "[REC] ", "search": "[FND] ", "hist": "[LOG] ",
        "open": "[OPN] ", "set": "[CFG] ", "keys": "[KEY] ", "more": "[+] ", "details": "[INS] ",
        "prev": "|<<", "back": "<<", "play": "[>]", "pause": "[||]", "fwd": ">>", "next": ">>|",
        "vol": "[VOL]", "mute": "[X]", "bm": "[BM] ", "note": "[TXT] ",
    },
    "classic_symbols": {
        "logo": "\u266B  ", "lib": "\u25A3  ", "rec": "\u231A  ",
        "search": "\u2315  ", "hist": "\u2637  ", "open": "\u2795  ",
        "set": "\u2699  ", "keys": "\u2328  ", "more": "\u2026  ", "details": "\u2630  ",
        "prev": "\u23EE", "back": "\u25C0\u25C0", "play": "\u25B6", "pause": "\u23F8",
        "fwd": "\u25B6\u25B6", "next": "\u23ED", "vol": "\u266A", "mute": "\u2715",
        "bm": "\u2606  ", "note": "\u270D  ",
    },
}


def resolve_theme(theme_key="indigo_night", custom_themes=None, overrides=None):
    base = THEMES.get(theme_key)
    if base is None and custom_themes and theme_key in custom_themes:
        base = custom_themes[theme_key]
    if base is None:
        base = THEMES["indigo_night"]
    t = dict(THEMES["indigo_night"])
    t.update(base)
    if overrides:
        for k, v in overrides.items():
            if v is not None and v != "":
                t[k] = v
            elif k == "is_light" and isinstance(v, bool):
                t[k] = v
    return t


def resolve_icons(layout_style="studio", icon_pack="auto", custom_icons=None, theme_dict=None):
    pack_key = icon_pack
    if (not pack_key or pack_key == "auto") and theme_dict:
        pack_key = theme_dict.get("icon_pack") or "auto"
    if not pack_key or pack_key == "auto":
        pack_key = layout_style
    icons = dict(ICON_PACKS.get(pack_key, ICON_PACKS["studio"]))
    if theme_dict and isinstance(theme_dict.get("custom_icons"), dict):
        for k, v in theme_dict["custom_icons"].items():
            if v:
                icons[k] = v
    if isinstance(custom_icons, dict):
        for k, v in custom_icons.items():
            if v:
                icons[k] = v
    return icons


def theme_history_colors(theme_key, custom_themes=None, overrides=None):
    t = resolve_theme(theme_key, custom_themes, overrides)
    return HISTORY_COLORS_LIGHT if t["is_light"] else HISTORY_COLORS

_STYLE_TEMPLATE = """
* { font-family: __FONT_FAMILY__; font-size: __FONT__px; }
QWidget { background-color: __BG__; color: __TEXT__; }
QMainWindow, QDialog { background-color: __BG__; }
QFrame#Sidebar { background-color: __SIDEBAR__; border-right: __BORDER_W__px solid __BORDER__; border-left: __BORDER_W__px solid __BORDER__; }
QFrame#PlayerBar { background-color: __PLAYER__; border-top: __BORDER_W__px solid __BORDER__; }
QFrame#DetailsPanel { background-color: __SIDEBAR__; border-left: __BORDER_W__px solid __BORDER__; border-right: __BORDER_W__px solid __BORDER__; }
QFrame#Card { background-color: __CARD__; border: 1px solid __BORDER_STRONG__; border-radius: __RADIUS__px; }
QFrame#ContinueCard { background-color: __CONT__; border: 2px solid __ACCENT__; border-radius: __RADIUS__px; }
QLabel { background: transparent; }
QLabel#Logo { font-size: 17px; font-weight: 700; color: __ACCENT__; padding: 14px 10px; }
QLabel#PageTitle { font-size: 21px; font-weight: 700; color: __TEXT__; }
QLabel#Muted { color: __MUTED__; }
QLabel#NowTitle { font-size: 15px; font-weight: 600; color: __TEXT__; }
QLabel#TimeLabel { color: __MUTED__; font-family: Consolas, monospace; }
QLabel#Hint { color: __MUTED__; font-size: 12px; }
QPushButton, QToolButton {
    background-color: __CARD__; border: 1px solid __BORDER_STRONG__; border-radius: __BTN_RADIUS__px;
    padding: __BTN_PAD__; color: __TEXT__;
}
QPushButton:hover, QToolButton:hover { background-color: __BORDER_STRONG__; border-color: __ACCENT__; }
QPushButton:pressed, QToolButton:pressed { background-color: __INPUT__; }
QPushButton:checked, QToolButton:checked { background-color: __ACCENT__; border-color: __ACCENT__; color: __ACCENT_TEXT__; font-weight: 700; }
QPushButton#Primary {
    background-color: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 __ACCENT__, stop:1 __ACCENT2__);
    border: none; color: __ACCENT_TEXT__; font-weight: 700; padding: __BTN_PAD__;
}
QPushButton#Primary:hover { background-color: __ACCENT__; }
QPushButton#Danger { background-color: __DANGER_BG__; border: 1px solid __DANGER_BORDER__; color: __DANGER_TEXT__; }
QPushButton#NavButton {
    text-align: __ALIGN__; padding: 11px 14px; border: none; border-radius: __BTN_RADIUS__px;
    background: transparent; font-size: 14px; color: __MUTED__;
}
QPushButton#NavButton:hover { background-color: __CARD__; color: __TEXT__; }
QPushButton#NavButton:checked {
    background-color: __NAV__; color: __ACCENT__; font-weight: 700;
    border-__ALIGN__: 3px solid __ACCENT__;
}
QPushButton#SideAction {
    text-align: __ALIGN__; padding: 9px 14px; border: none; border-radius: __BTN_RADIUS__px;
    background: transparent; color: __MUTED__;
}
QPushButton#SideAction:hover { background-color: __CARD__; color: __TEXT__; }
QPushButton#PlayButton {
    background-color: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 __ACCENT__, stop:1 __ACCENT2__);
    border: none; border-radius: __PLAY_RADIUS__px;
    min-width: __PLAY_W__px; max-width: __PLAY_W__px; min-height: __PLAY_H__px; max-height: __PLAY_H__px;
    font-size: 19px; color: __ACCENT_TEXT__; font-weight: 700; padding: 0;
}
QPushButton#PlayButton:hover { border: 2px solid __TEXT__; }
QPushButton#Transport { background: transparent; border: none; border-radius: __BTN_RADIUS__px; font-size: 18px; padding: 6px 10px; }
QPushButton#Transport:hover { background-color: __CARD__; }
QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QDoubleSpinBox, QComboBox, QDateEdit {
    background-color: __INPUT__; color: __TEXT__; border: 1px solid __BORDER_STRONG__;
    border-radius: __BTN_RADIUS__px; padding: 6px 9px; selection-background-color: __ACCENT__;
    selection-color: __ACCENT_TEXT__;
}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QSpinBox:focus, QComboBox:focus, QDateEdit:focus { border-color: __ACCENT__; }
QComboBox QAbstractItemView {
    background-color: __CARD__; color: __TEXT__; border: 1px solid __BORDER_STRONG__;
    selection-background-color: __SELECTED__; selection-color: __SELECTED_TEXT__;
}
QCheckBox { spacing: 8px; background: transparent; color: __TEXT__; }
QCheckBox::indicator { width: 16px; height: 16px; border-radius: __HANDLE_R__px; border: 1px solid __BORDER_STRONG__; background: __INPUT__; }
QCheckBox::indicator:checked { background-color: __ACCENT__; border-color: __ACCENT__; }
QTreeWidget, QListWidget {
    background-color: __TREE__; color: __TEXT__; border: 1px solid __BORDER__;
    border-radius: __RADIUS__px; alternate-background-color: __TREE_ALT__; outline: 0;
}
QTreeWidget::item, QListWidget::item { padding: __ROW_PAD__px 6px; border-radius: __BTN_RADIUS__px; }
QTreeWidget::item:selected, QListWidget::item:selected { background-color: __SELECTED__; color: __SELECTED_TEXT__; }
QTreeWidget::item:hover, QListWidget::item:hover { background-color: __CARD__; }
QHeaderView::section {
    background-color: __INPUT__; color: __MUTED__; border: none;
    border-bottom: 1px solid __BORDER__; border-right: 1px solid __BG__; padding: 8px 8px; font-weight: 700;
}
QTabWidget::pane { border: 1px solid __BORDER__; border-radius: __RADIUS__px; background-color: __CARD__; top: -1px; }
QTabBar::tab {
    background: __INPUT__; padding: 8px 14px; border-top-left-radius: __BTN_RADIUS__px;
    border-top-right-radius: __BTN_RADIUS__px; margin-right: 3px; color: __MUTED__;
}
QTabBar::tab:selected { background: __ACCENT__; color: __ACCENT_TEXT__; font-weight: 700; }
QSlider::groove:horizontal { height: __SLIDER_H__px; background: __BORDER_STRONG__; border-radius: __SLIDER_R__px; }
QSlider::sub-page:horizontal {
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 __ACCENT__, stop:1 __ACCENT2__);
    border-radius: __SLIDER_R__px;
}
QSlider::handle:horizontal {
    background: __TEXT__; border: 2px solid __ACCENT__; width: __HANDLE_W__px; height: __HANDLE_W__px;
    margin: -5px 0; border-radius: __HANDLE_R__px;
}
QScrollBar:vertical { background: transparent; width: 9px; margin: 0; }
QScrollBar::handle:vertical { background: __BORDER_STRONG__; border-radius: 4px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: __ACCENT__; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; width: 0; }
QScrollBar:horizontal { background: transparent; height: 9px; }
QScrollBar::handle:horizontal { background: __BORDER_STRONG__; border-radius: 4px; min-width: 30px; }
QStatusBar { background-color: __SIDEBAR__; color: __MUTED__; border-top: 1px solid __BORDER__; }
QSplitter::handle { background-color: __BORDER__; width: 3px; }
QMenu { background-color: __CARD__; color: __TEXT__; border: 1px solid __BORDER_STRONG__; border-radius: __BTN_RADIUS__px; padding: 5px; }
QMenu::item { padding: 7px 22px; border-radius: __BTN_RADIUS__px; }
QMenu::item:selected { background-color: __SELECTED__; color: __SELECTED_TEXT__; }
QToolTip { background-color: __CARD__; color: __TEXT__; border: 1px solid __BORDER_STRONG__; padding: 5px; }
QMessageBox { background-color: __BG__; }
"""


def build_style(
    theme_key="indigo_night",
    custom_accent="",
    font_size=13,
    density="comfortable",
    rtl=False,
    layout_style="studio",
    theme_dict=None,
):
    t = dict(theme_dict) if theme_dict else resolve_theme(theme_key)
    accent = custom_accent if custom_accent else t["accent"]
    accent2 = custom_accent if custom_accent else t["accent2"]
    accent_text = t["accent_text"]
    if custom_accent:
        c = QColor(custom_accent)
        lum = 0.299 * c.red() + 0.587 * c.green() + 0.114 * c.blue()
        accent_text = "#0f172a" if lum > 165 else "#ffffff"

    density_map = {"compact": (2, "4px 10px"), "comfortable": (5, "6px 12px"), "spacious": (9, "8px 16px")}
    row_pad, btn_pad = density_map.get(density, (5, "6px 12px"))
    radius = int(t.get("radius", 12))
    btn_radius = int(t.get("btn_radius", 8))
    play_radius = int(t.get("play_radius", 24))
    slider_h = int(t.get("slider_h", 6))
    handle_w = slider_h + 8
    handle_r = 1 if btn_radius == 0 else handle_w // 2
    slider_r = 0 if btn_radius == 0 else slider_h // 2
    font_family = t.get("font_family") or '"Segoe UI", "Tahoma", sans-serif'

    replacements = {
        "__FONT_FAMILY__": font_family,
        "__FONT__": str(max(10, min(18, int(font_size)))),
        "__ALIGN__": "right" if rtl else "left",
        "__RADIUS__": str(radius), "__BTN_RADIUS__": str(btn_radius),
        "__PLAY_RADIUS__": str(play_radius), "__PLAY_W__": str(int(t.get("play_w", 48))),
        "__PLAY_H__": str(int(t.get("play_h", 48))), "__BORDER_W__": str(int(t.get("border_w", 1))),
        "__SLIDER_H__": str(slider_h), "__SLIDER_R__": str(slider_r),
        "__HANDLE_W__": str(handle_w), "__HANDLE_R__": str(handle_r),
        "__ROW_PAD__": str(row_pad), "__BTN_PAD__": btn_pad,
        "__BG__": t["bg"], "__SIDEBAR__": t["sidebar"], "__PLAYER__": t["player"],
        "__CARD__": t["card"], "__CONT__": t["continue_card"], "__INPUT__": t["input"],
        "__TREE__": t["tree"], "__TREE_ALT__": t["tree_alt"],
        "__BORDER__": t["border"], "__BORDER_STRONG__": t["border_strong"],
        "__TEXT__": t["text"], "__MUTED__": t["muted"],
        "__ACCENT__": accent, "__ACCENT2__": accent2, "__ACCENT_TEXT__": accent_text,
        "__SELECTED__": t["selected"], "__SELECTED_TEXT__": t["selected_text"], "__NAV__": t["nav_active"],
        "__DANGER_BG__": t["danger_bg"], "__DANGER_BORDER__": t["danger_border"], "__DANGER_TEXT__": t["danger_text"],
    }
    css = _STYLE_TEMPLATE
    for k, v in replacements.items():
        css = css.replace(k, v)
    if layout_style == "modern_cards":
        css += f"""
        QFrame#PlayerBar {{ border-radius: {max(12, radius)}px; border: 1px solid {t['border_strong']}; }}
        QFrame#TopNav {{ background-color: {t['sidebar']}; border-bottom: 1px solid {t['border']}; }}
        QTreeWidget#CardView {{ background-color: transparent; border: none; }}
        QTreeWidget#CardView::item:selected, QTreeWidget#CardView::item:hover {{ background-color: transparent; }}
        """
    elif layout_style == "minimal_zen":
        css += f"""
        QFrame#PlayerBar {{ border-top: none; border-bottom: 1px solid {t['border']}; }}
        QPushButton#NavButton {{ text-align: center; padding: 12px 4px; font-size: 18px; }}
        """
    elif layout_style == "retro_deck":
        css += f"""
        QFrame#PlayerBar {{ border-top: none; border-bottom: 2px solid {accent}; }}
        """
    return css


STYLE = build_style()


def fmt_time(ms):
    seconds = max(0, int(ms or 0)) // 1000
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return "%d:%02d:%02d" % (hours, minutes, secs)
    return "%d:%02d" % (minutes, secs)


def badge_icon(letter, color, size=20):
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(color))
    painter.drawEllipse(1, 1, size - 2, size - 2)
    font = painter.font()
    font.setBold(True)
    font.setPixelSize(max(8, int(size * 0.55)))
    painter.setFont(font)
    painter.setPen(QColor("#ffffff"))
    painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, letter)
    painter.end()
    return QIcon(pixmap)


class ElidedLabel(QLabel):
    def __init__(self, text=""):
        super().__init__()
        self._full = text
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(40)
        self._apply()

    def setText(self, text):
        self._full = text
        self._apply()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._apply()

    def _apply(self):
        metrics = QFontMetrics(self.font())
        elided = metrics.elidedText(self._full, Qt.TextElideMode.ElideRight, max(10, self.width() - 4))
        super().setText(elided)
        self.setToolTip(self._full)


class ClickSlider(QSlider):
    def __init__(self, orientation=Qt.Orientation.Horizontal):
        super().__init__(orientation)
        self.setLayoutDirection(Qt.LayoutDirection.LeftToRight)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.maximum() > self.minimum():
            value = QStyle.sliderValueFromPosition(
                self.minimum(), self.maximum(), int(event.position().x()), max(1, self.width())
            )
            self.setValue(value)
            self.sliderMoved.emit(value)
        super().mousePressEvent(event)


class SortItem(QTreeWidgetItem):
    def __lt__(self, other):
        tree = self.treeWidget()
        col = tree.sortColumn() if tree is not None else 0
        a = self.data(col, SORT_ROLE)
        b = other.data(col, SORT_ROLE)
        if a is None or b is None:
            return self.text(col).lower() < other.text(col).lower()
        return a < b


class _BaseDelegate(QStyledItemDelegate):
    def paint_base(self, painter, option, index):
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        text = opt.text
        opt.text = ""
        widget = opt.widget
        style = widget.style() if widget else QApplication.style()
        style.drawControl(QStyle.ControlElement.CE_ItemViewItem, opt, painter, widget)
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        color = option.palette.color(QPalette.ColorRole.HighlightedText if selected else QPalette.ColorRole.Text)
        return text, color


class ProgressDelegate(_BaseDelegate):
    def paint(self, painter, option, index):
        text, color = self.paint_base(painter, option, index)
        data = index.data(PROGRESS_ROLE)
        t = option.widget.property("theme_dict") if option.widget else None
        if not isinstance(t, dict):
            theme_key = option.widget.property("theme_key") if option.widget else "indigo_night"
            t = THEMES.get(theme_key or "indigo_night", THEMES["indigo_night"])
        rect = option.rect.adjusted(6, 2, -6, -2)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(color)
        painter.drawText(rect.adjusted(0, 0, 0, -6), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeading, text)
        if data:
            position, duration, done = data
            bar = QRect(rect.left(), rect.bottom() - 3, rect.width(), 4)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(t["progress_bg"]))
            r_rad = 0 if t["radius"] == 0 else 2
            painter.drawRoundedRect(bar, r_rad, r_rad)
            if done:
                ratio, fill = 1.0, QColor(t["progress_done"])
            elif duration > 0 and position > 0:
                ratio, fill = min(1.0, position / duration), QColor(t["progress_mid"])
            else:
                ratio, fill = 0.0, QColor(t["accent"])
            if ratio > 0:
                painter.setBrush(fill)
                painter.drawRoundedRect(QRect(bar.left(), bar.top(), max(4, int(bar.width() * ratio)), bar.height()), r_rad, r_rad)
        painter.restore()


class TagDelegate(_BaseDelegate):
    def paint(self, painter, option, index):
        self.paint_base(painter, option, index)
        tags = index.data(TAGS_ROLE) or []
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        size = 18
        x = option.rect.left() + 6
        y = option.rect.top() + (option.rect.height() - size) // 2
        font = painter.font()
        font.setBold(True)
        font.setPixelSize(11)
        painter.setFont(font)
        for letter, color in tags:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(color))
            painter.drawEllipse(x, y, size, size)
            painter.setPen(QColor("#ffffff"))
            painter.drawText(QRect(x, y, size, size), Qt.AlignmentFlag.AlignCenter, letter)
            x += size + 4
            if x > option.rect.right() - size:
                break
        painter.restore()


class CardDelegate(QStyledItemDelegate):
    def sizeHint(self, option, index):
        s = super().sizeHint(option, index)
        s.setHeight(72)
        return s

    def paint(self, painter, option, index):
        data = index.data(CARD_ROLE)
        if not data:
            super().paint(painter, option, index)
            return
        t = option.widget.property("theme_dict") if option.widget else None
        if not isinstance(t, dict):
            theme_key = option.widget.property("theme_key") if option.widget else "indigo_night"
            t = THEMES.get(theme_key or "indigo_night", THEMES["indigo_night"])
        selected = bool(option.state & QStyle.State_Selected)
        hovered = bool(option.state & QStyle.State_MouseOver)
        is_rtl = option.direction == Qt.LayoutDirection.RightToLeft

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        card_rect = option.rect.adjusted(6, 4, -6, -4)
        bg = QColor(t["selected"] if selected else (t["nav_active"] if hovered else t["card"]))
        border_col = QColor(t["accent"] if (selected or data["playing"]) else t["border_strong"])
        painter.setBrush(bg)
        painter.setPen(border_col)
        r = int(t.get("radius", 12))
        painter.drawRoundedRect(card_rect, r, r)

        inner = card_rect.adjusted(14, 10, -14, -12)
        badges = data["badges"]
        badge_w = len(badges) * 24
        if is_rtl:
            bx = inner.left()
            text_rect = inner.adjusted(badge_w + 8, 0, 0, 0)
        else:
            bx = inner.right() - badge_w + 4
            text_rect = inner.adjusted(0, 0, -(badge_w + 8), 0)

        by = inner.top() + 2
        b_font = painter.font()
        b_font.setBold(True)
        b_font.setPixelSize(11)
        painter.setFont(b_font)
        for letter, color in badges:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(color))
            painter.drawEllipse(bx, by, 18, 18)
            painter.setPen(QColor("#ffffff"))
            painter.drawText(QRect(bx, by, 18, 18), Qt.AlignmentFlag.AlignCenter, letter)
            bx += 24

        align = Qt.AlignmentFlag.AlignRight if is_rtl else Qt.AlignmentFlag.AlignLeft
        title_font = painter.font()
        title_font.setBold(True)
        title_font.setPixelSize(14)
        painter.setFont(title_font)
        painter.setPen(QColor(t["accent"] if data["playing"] else (t["selected_text"] if selected else t["text"])))
        title_rect = QRect(text_rect.left(), inner.top(), text_rect.width(), 22)
        metrics = QFontMetrics(title_font)
        title_txt = metrics.elidedText(data["title"], Qt.TextElideMode.ElideRight, max(20, title_rect.width()))
        painter.drawText(title_rect, align | Qt.AlignmentFlag.AlignVCenter, title_txt)

        sub_font = painter.font()
        sub_font.setBold(False)
        sub_font.setPixelSize(12)
        painter.setFont(sub_font)
        painter.setPen(QColor(t["muted"]))
        sub_rect = QRect(text_rect.left(), inner.top() + 24, text_rect.width(), 18)
        painter.drawText(sub_rect, align | Qt.AlignmentFlag.AlignVCenter, data["subtitle"])

        bar_rect = QRect(card_rect.left() + 14, card_rect.bottom() - 7, card_rect.width() - 28, 3)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(t["progress_bg"]))
        painter.drawRoundedRect(bar_rect, 1, 1)
        ratio = data["ratio"]
        if ratio > 0:
            fill = QColor(t["progress_done"] if data["done"] else t["progress_mid"])
            painter.setBrush(fill)
            w = max(6, int(bar_rect.width() * min(1.0, ratio)))
            painter.drawRoundedRect(QRect(bar_rect.left(), bar_rect.top(), w, bar_rect.height()), 1, 1)
        painter.restore()


class TrackTable(QTreeWidget):
    play_requested = Signal(int)
    menu_requested = Signal(object, object)

    def __init__(self):
        super().__init__()
        self.layout_style = "studio"
        self.setRootIsDecorated(False)
        self.setAlternatingRowColors(True)
        self.setUniformRowHeights(True)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setHeaderLabels([
            tr("col_name"), tr("col_tags"), tr("col_progress"), tr("col_length"),
            tr("col_last_played"), tr("col_plays"), tr("col_added"),
        ])
        self.tags_delegate = TagDelegate(self)
        self.progress_delegate = ProgressDelegate(self)
        self.card_delegate = CardDelegate(self)
        self.default_delegate = QStyledItemDelegate(self)
        self.setItemDelegateForColumn(COL_TAGS, self.tags_delegate)
        self.setItemDelegateForColumn(COL_PROGRESS, self.progress_delegate)
        header = self.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(COL_NAME, QHeaderView.ResizeMode.Stretch)
        for col, width in ((COL_TAGS, 90), (COL_PROGRESS, 170), (COL_LENGTH, 80), (COL_LAST, 140), (COL_PLAYS, 60), (COL_ADDED, 140)):
            header.setSectionResizeMode(col, QHeaderView.ResizeMode.Interactive)
            self.setColumnWidth(col, width)
        self.setSortingEnabled(True)
        self.sortByColumn(COL_NAME, Qt.SortOrder.AscendingOrder)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._context)
        self.itemActivated.connect(self._activated)

    def set_layout_style(self, style, track_view="auto"):
        self.layout_style = style
        effective_view = track_view if track_view in ("table", "cards", "compact") else style
        if effective_view in ("cards", "modern_cards"):
            self.setObjectName("CardView")
            self.setAlternatingRowColors(False)
            self.setHeaderHidden(True)
            self.setUniformRowHeights(False)
            self.setItemDelegateForColumn(COL_NAME, self.card_delegate)
            for col in (COL_TAGS, COL_PROGRESS, COL_LENGTH, COL_LAST, COL_PLAYS, COL_ADDED):
                self.setColumnHidden(col, True)
        elif effective_view in ("compact", "minimal_zen"):
            self.setObjectName("")
            self.setAlternatingRowColors(True)
            self.setHeaderHidden(False)
            self.setUniformRowHeights(True)
            self.setItemDelegateForColumn(COL_NAME, self.default_delegate)
            for col in (COL_TAGS, COL_PROGRESS):
                self.setColumnHidden(col, False)
            for col in (COL_LENGTH, COL_LAST, COL_PLAYS, COL_ADDED):
                self.setColumnHidden(col, True)
        else:
            self.setObjectName("")
            self.setAlternatingRowColors(True)
            self.setHeaderHidden(False)
            self.setUniformRowHeights(True)
            self.setItemDelegateForColumn(COL_NAME, self.default_delegate)
            for col in (COL_TAGS, COL_PROGRESS, COL_LENGTH, COL_LAST, COL_PLAYS, COL_ADDED):
                self.setColumnHidden(col, False)

    def _activated(self, item, column):
        track_id = item.data(0, ID_ROLE)
        if track_id:
            self.play_requested.emit(int(track_id))

    def _context(self, pos):
        item = self.itemAt(pos)
        if item is not None:
            if not item.isSelected():
                self.setCurrentItem(item)
            ids = self.selected_ids()
            if not ids and item.data(0, ID_ROLE):
                ids = [int(item.data(0, ID_ROLE))]
            if ids:
                self.menu_requested.emit(ids, self.viewport().mapToGlobal(pos))

    def visible_ids(self):
        ids = []
        for i in range(self.topLevelItemCount()):
            ids.append(int(self.topLevelItem(i).data(0, ID_ROLE)))
        return ids

    def selected_ids(self):
        ids = []
        seen = set()
        for item in self.selectedItems():
            tid = item.data(0, ID_ROLE)
            if tid is not None:
                tid = int(tid)
                if tid not in seen:
                    seen.add(tid)
                    ids.append(tid)
        return ids

    def selected_id(self):
        item = self.currentItem()
        return int(item.data(0, ID_ROLE)) if item else None

    def set_tracks(self, rows, tag_defs, tag_map, current_id=None, keep_order=False, playing_prefix="\u25B6  "):
        t = self.property("theme_dict")
        if not isinstance(t, dict):
            theme_key = self.property("theme_key") or "indigo_night"
            t = THEMES.get(theme_key, THEMES["indigo_night"])
        previous_current = self.selected_id()
        previous_selected = set(self.selected_ids())
        scroll = self.verticalScrollBar().value()
        defs = {d["key"]: d for d in tag_defs}
        self.setSortingEnabled(False)
        self.clear()
        to_current = None
        to_select = []
        for r in rows:
            item = SortItem()
            tid = r["id"]
            item.setData(0, ID_ROLE, tid)
            prefix = playing_prefix if tid == current_id else ""
            item.setText(COL_NAME, prefix + r["name"])
            item.setData(COL_NAME, SORT_ROLE, r["name"].lower())
            item.setToolTip(COL_NAME, "%s\n%s\n%s" % (r["path"], r["title"] or "", r["artist"] or ""))
            if tid == current_id:
                font = item.font(COL_NAME)
                font.setBold(True)
                item.setFont(COL_NAME, font)
                item.setForeground(COL_NAME, QColor(t["accent"]))
            badges = []
            for key in tag_map.get(tid, []):
                d = defs.get(key)
                if d:
                    badges.append((d["letter"], d["color"]))
            item.setData(COL_TAGS, TAGS_ROLE, badges)
            item.setData(COL_TAGS, SORT_ROLE, len(badges))
            position = r["last_position_ms"] or 0
            duration = r["duration_ms"] or 0
            done = bool(r["completed"])
            if done:
                text = tr("progress_done")
                ratio = 2.0
            elif position > 5000:
                text = "%s / %s" % (fmt_time(position), fmt_time(duration)) if duration else fmt_time(position)
                ratio = position / duration if duration else 1.0
            else:
                text = tr("progress_new")
                ratio = 0.0
            item.setText(COL_PROGRESS, text)
            item.setData(COL_PROGRESS, PROGRESS_ROLE, (position if position > 5000 else 0, duration, done))
            item.setData(COL_PROGRESS, SORT_ROLE, ratio)
            item.setText(COL_LENGTH, fmt_time(duration) if duration else "-")
            item.setData(COL_LENGTH, SORT_ROLE, duration)
            item.setText(COL_LAST, r["last_played_at"] or "-")
            item.setData(COL_LAST, SORT_ROLE, r["last_played_at"] or "")
            item.setText(COL_PLAYS, str(r["play_count"]))
            item.setData(COL_PLAYS, SORT_ROLE, r["play_count"])
            item.setText(COL_ADDED, r["added_at"])
            item.setData(COL_ADDED, SORT_ROLE, r["added_at"])

            sub_parts = [text]
            if duration:
                sub_parts.append(fmt_time(duration))
            if r["play_count"]:
                sub_parts.append("%s: %s" % (tr("col_plays"), r["play_count"]))
            if r["last_played_at"]:
                sub_parts.append(r["last_played_at"])
            item.setData(COL_NAME, CARD_ROLE, {
                "title": prefix + r["name"],
                "subtitle": "   •   ".join(sub_parts),
                "badges": badges,
                "playing": tid == current_id,
                "done": done,
                "ratio": 1.0 if done else (position / duration if duration and position > 5000 else 0.0),
            })

            self.addTopLevelItem(item)
            if tid == previous_current:
                to_current = item
            if tid in previous_selected:
                to_select.append(item)
        self.setSortingEnabled(True)
        if keep_order:
            self.header().setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
        elif self.header().sortIndicatorSection() < 0:
            self.sortByColumn(COL_NAME, Qt.SortOrder.AscendingOrder)
        if to_current is not None:
            self.setCurrentItem(to_current)
        for item in to_select:
            item.setSelected(True)
        self.verticalScrollBar().setValue(scroll)


class DateRangeBar(QWidget):
    changed = Signal()

    def __init__(self):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.enabled_box = QCheckBox(tr("date_filter"))
        self.from_edit = QDateEdit(QDate.currentDate())
        self.to_edit = QDateEdit(QDate.currentDate())
        for edit in (self.from_edit, self.to_edit):
            edit.setCalendarPopup(True)
            edit.setDisplayFormat("yyyy-MM-dd")
            edit.setEnabled(False)
        self.from_edit.setDate(QDate.currentDate().addDays(-7))
        layout.addWidget(self.enabled_box)
        layout.addWidget(QLabel(tr("date_from")))
        layout.addWidget(self.from_edit)
        layout.addWidget(QLabel(tr("date_to")))
        layout.addWidget(self.to_edit)
        self.quick = []
        for label, days in ((tr("date_today"), 0), (tr("date_7days"), 7), (tr("date_30days"), 30)):
            button = QPushButton(label)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            button.clicked.connect(lambda _=False, d=days: self.set_last_days(d))
            layout.addWidget(button)
        layout.addStretch(1)
        self.enabled_box.toggled.connect(self._toggle)
        self.from_edit.dateChanged.connect(lambda _: self.changed.emit())
        self.to_edit.dateChanged.connect(lambda _: self.changed.emit())

    def _toggle(self, on):
        self.from_edit.setEnabled(on)
        self.to_edit.setEnabled(on)
        self.changed.emit()

    def set_last_days(self, days):
        self.enabled_box.blockSignals(True)
        self.enabled_box.setChecked(True)
        self.enabled_box.blockSignals(False)
        self.from_edit.setEnabled(True)
        self.to_edit.setEnabled(True)
        self.to_edit.blockSignals(True)
        self.to_edit.setDate(QDate.currentDate())
        self.to_edit.blockSignals(False)
        self.from_edit.setDate(QDate.currentDate().addDays(-days))

    def values(self):
        if not self.enabled_box.isChecked():
            return None, None
        start = self.from_edit.date().toString("yyyy-MM-dd") + " 00:00:00"
        end = self.to_edit.date().toString("yyyy-MM-dd") + " 23:59:59"
        return start, end


class FilterPopup(QFrame):
    toggled = Signal(str, bool)

    def __init__(self, parent, types, hidden, labels, colors):
        super().__init__(parent, Qt.WindowType.Popup)
        self.setObjectName("Card")
        from PySide6.QtWidgets import QVBoxLayout
        layout = QVBoxLayout(self)
        title = QLabel(tr("history_filter_title"))
        title.setObjectName("Muted")
        layout.addWidget(title)
        self.boxes = {}
        for key in types:
            box = QCheckBox(labels[key])
            box.setStyleSheet("QCheckBox { color: %s; font-weight: 600; }" % colors.get(key, "#ffffff"))
            box.setChecked(key not in hidden)
            box.toggled.connect(lambda on, k=key: self.toggled.emit(k, on))
            layout.addWidget(box)
            self.boxes[key] = box
        row = QHBoxLayout()
        show_all = QPushButton(tr("history_show_all"))
        show_all.clicked.connect(lambda: self.set_all(True))
        hide_all = QPushButton(tr("history_hide_all"))
        hide_all.clicked.connect(lambda: self.set_all(False))
        row.addWidget(show_all)
        row.addWidget(hide_all)
        layout.addLayout(row)

    def set_all(self, on):
        for box in self.boxes.values():
            box.setChecked(on)
