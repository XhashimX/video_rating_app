import json
import os
import shutil
import subprocess
import sys
from datetime import datetime

from PySide6.QtCore import QEvent, QFile, QFileSystemWatcher, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QDesktopServices, QKeySequence, QShortcut
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer

try:
    from PySide6.QtMultimedia import QAudio
except ImportError:
    QAudio = None

from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QApplication,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QStackedWidget,
    QTabWidget,
    QTextEdit,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from dialogs import SettingsDialog, ask_text, confirm, info_box
from i18n import is_rtl, tr
from pages import HistoryPage, LibraryPage, RecentPage, SearchPage, one_line
from scanner import AUDIO_EXTENSIONS, ScanWorker, inspect_file, is_audio
from widgets import THEMES, USER, ClickSlider, ElidedLabel, badge_icon, build_style, fmt_time, resolve_icons, resolve_theme

RESUME_MIN_MS = 5000

STYLE_ICONS = {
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
}

ARABIC_KEYS = {
    "\u0636": "q", "\u0635": "w", "\u062b": "e", "\u0642": "r", "\u0641": "t", "\u063a": "y",
    "\u0639": "u", "\u0647": "i", "\u062e": "o", "\u062d": "p", "\u0634": "a", "\u0633": "s",
    "\u064a": "d", "\u0628": "f", "\u0644": "g", "\u0627": "h", "\u062a": "j", "\u0646": "k",
    "\u0645": "l", "\u0626": "z", "\u0621": "x", "\u0624": "c", "\u0631": "v", "\u0644\u0627": "b",
    "\ufefb": "b", "\u0649": "n", "\u0629": "m", "\u0661": "1", "\u0662": "2",
}


def physical_key(event):
    vk = event.nativeVirtualKey()
    if 0x30 <= vk <= 0x39 or 0x41 <= vk <= 0x5A:
        return chr(vk).lower()
    code = int(event.key())
    if 0x30 <= code <= 0x39 or 0x41 <= code <= 0x5A:
        return chr(code).lower()
    return ARABIC_KEYS.get(event.text().strip().lower(), "")


def to_linear(volume):
    value = max(0, min(100, volume)) / 100.0
    if QAudio is not None:
        try:
            return QAudio.convertVolume(
                value, QAudio.VolumeScale.LogarithmicVolumeScale, QAudio.VolumeScale.LinearVolumeScale
            )
        except Exception:
            pass
    return value * value


class MainWindow(QMainWindow):
    language_changed = Signal()

    def __init__(self, db, state=None):
        super().__init__()
        self.db = db
        self.ui_lang = db.get("language")
        self.ui_layout = db.get("layout_style") or "studio"
        self.icons = resolve_icons(
            self.ui_layout,
            db.get("icon_pack") or "auto",
            db.get("custom_icons") or {},
            resolve_theme(db.get("theme"), db.get("custom_themes") or {}, db.get("theme_overrides") or {}),
        )
        self.current = None
        self.pending = None
        self.loaded = False
        self.counted = False
        self.start_position = 0
        self.session = None
        self.queue = []
        self.rebuilding = False
        self.in_settings = False
        self.startup_pending = state is None
        self.scan_worker = None
        self.scan_again = False
        self.dirty = set()
        self.editing_note_id = None
        self.note_original = ""
        self.tag_defs = []
        self.tag_by_key = {}
        self.refreshing_tags = False
        self.sleep_remaining_sec = 0
        self.sleep_after_track = False

        self.setWindowTitle(tr("app_title"))
        self.resize(1320, 820)
        self.setMinimumSize(1000, 620)
        self.setAcceptDrops(True)

        self.audio = QAudioOutput()
        self.player = QMediaPlayer()
        self.player.setAudioOutput(self.audio)

        self.inval_timer = QTimer(self)
        self.inval_timer.setSingleShot(True)
        self.inval_timer.setInterval(60)
        self.inval_timer.timeout.connect(self.flush_invalidate)
        self.save_timer = QTimer(self)
        self.save_timer.setInterval(5000)
        self.save_timer.timeout.connect(self.save_position)
        self.sleep_timer = QTimer(self)
        self.sleep_timer.setInterval(1000)
        self.sleep_timer.timeout.connect(self.on_sleep_tick)
        self.scan_timer = QTimer(self)
        self.scan_timer.timeout.connect(lambda: self.start_scan())
        self.scan_debounce = QTimer(self)
        self.scan_debounce.setSingleShot(True)
        self.scan_debounce.setInterval(2000)
        self.scan_debounce.timeout.connect(lambda: self.start_scan())
        self.watcher = QFileSystemWatcher(self)
        self.watcher.directoryChanged.connect(lambda _: self.scan_debounce.start())

        self.load_tag_defs()
        self.build_ui()
        self.apply_appearance()
        self.connect_player()
        self.apply_audio_settings()
        self.refresh_tag_ui()
        self.scan_timer.start(max(10, int(db.get("scan_interval"))) * 1000)

        for text, shortcut, slot in (
            ("open", "Ctrl+O", self.open_files_dialog),
            ("folder", "Ctrl+Shift+O", self.add_folder_dialog),
            ("rescan", "F5", lambda: self.start_scan(True)),
            ("help", "F1", self.show_shortcuts),
            ("settings", "Ctrl+,", self.open_settings),
        ):
            action = QAction(text, self)
            action.setShortcut(QKeySequence(shortcut))
            action.triggered.connect(slot)
            self.addAction(action)

        QApplication.instance().installEventFilter(self)
        self.show_page(int(db.get("last_page")) if 0 <= int(db.get("last_page")) < 4 else 0)

        if state:
            QTimer.singleShot(100, lambda: self.restore_state(state))
        QTimer.singleShot(250, lambda: self.start_scan(True))

    def ic(self, key):
        return self.icons.get(key, "")

    def status(self, text, ms=4500):
        self.statusBar().showMessage(text, ms)

    def current_id(self):
        return self.current["id"] if self.current else None

    def load_tag_defs(self):
        self.tag_defs = list(self.db.tag_defs())
        self.tag_by_key = {d["key"]: d for d in self.tag_defs}

    def build_ui(self):
        central = QWidget()
        outer = QVBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.stack = QStackedWidget()
        self.pages = [LibraryPage(self), RecentPage(self), SearchPage(self), HistoryPage(self)]
        for page in self.pages:
            self.stack.addWidget(page)
        self.details = self.build_details()
        self.details.setVisible(False)
        self.player_bar = self.build_player_bar()

        self.nav_buttons = []
        nav_defs = (
            ("lib", tr("nav_library")),
            ("rec", tr("nav_recent")),
            ("search", tr("nav_search")),
            ("hist", tr("nav_history")),
        )
        for index, (ikey, label) in enumerate(nav_defs):
            txt = self.ic(ikey) if self.ui_layout == "minimal_zen" else (self.ic(ikey) + label)
            button = QPushButton(txt)
            button.setToolTip(label)
            button.setObjectName("NavButton")
            button.setCheckable(True)
            button.setAutoExclusive(True)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            button.clicked.connect(lambda _=False, i=index: self.show_page(i))
            self.nav_buttons.append(button)

        action_defs = (
            ("open", tr("side_open_files"), self.open_files_dialog),
            ("set", tr("side_settings"), self.open_settings),
            ("keys", tr("side_shortcuts"), self.show_shortcuts),
        )

        self.side_action_buttons = []
        body = QHBoxLayout()
        body.setSpacing(0)

        if self.ui_layout == "modern_cards":
            top_nav = QFrame()
            top_nav.setObjectName("TopNav")
            tn = QHBoxLayout(top_nav)
            tn.setContentsMargins(16, 8, 16, 8)
            tn.setSpacing(8)
            logo = QLabel(self.ic("logo") + tr("app_title"))
            logo.setObjectName("Logo")
            self.logo_label = logo
            tn.addWidget(logo)
            tn.addSpacing(12)
            for b in self.nav_buttons:
                tn.addWidget(b)
            tn.addStretch(1)
            for ikey, label, slot in action_defs:
                b = QPushButton(self.ic(ikey) + label)
                b.setObjectName("SideAction")
                b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
                b.clicked.connect(slot)
                self.side_action_buttons.append((ikey, label, b))
                tn.addWidget(b)
            self.sidebar = top_nav
            outer.addWidget(top_nav)
            body.addWidget(self.stack, 1)
            body.addWidget(self.details)
            outer.addLayout(body, 1)
            p_wrap = QWidget()
            pw_lay = QVBoxLayout(p_wrap)
            pw_lay.setContentsMargins(14, 4, 14, 12)
            pw_lay.addWidget(self.player_bar)
            outer.addWidget(p_wrap)
        else:
            sidebar = QFrame()
            sidebar.setObjectName("Sidebar")
            sidebar.setFixedWidth(62 if self.ui_layout == "minimal_zen" else 210)
            side = QVBoxLayout(sidebar)
            side.setContentsMargins(8, 6, 8, 10)
            logo_txt = self.ic("logo") if self.ui_layout == "minimal_zen" else (self.ic("logo") + tr("app_title"))
            logo = QLabel(logo_txt)
            logo.setObjectName("Logo")
            logo.setWordWrap(True)
            if self.ui_layout == "minimal_zen":
                logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.logo_label = logo
            side.addWidget(logo)
            for b in self.nav_buttons:
                side.addWidget(b)
            side.addStretch(1)
            for ikey, label, slot in action_defs:
                txt = self.ic(ikey) if self.ui_layout == "minimal_zen" else (self.ic(ikey) + label)
                b = QPushButton(txt)
                b.setToolTip(label)
                b.setObjectName("SideAction")
                b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
                b.clicked.connect(slot)
                self.side_action_buttons.append((ikey, label, b))
                side.addWidget(b)
            self.sidebar = sidebar
            body.addWidget(sidebar)
            body.addWidget(self.stack, 1)
            body.addWidget(self.details)
            if self.ui_layout in ("minimal_zen", "retro_deck"):
                outer.addWidget(self.player_bar)
                outer.addLayout(body, 1)
            else:
                outer.addLayout(body, 1)
                outer.addWidget(self.player_bar)

        self.setCentralWidget(central)

    def build_player_bar(self):
        bar = QFrame()
        bar.setObjectName("PlayerBar")
        layout = QVBoxLayout(bar)
        layout.setContentsMargins(16, 10, 16, 10)
        layout.setSpacing(6)

        top = QHBoxLayout()
        self.title_label = ElidedLabel(tr("nothing_playing"))
        self.title_label.setObjectName("NowTitle")
        self.lbl_sleep = QLabel("")
        self.lbl_sleep.setObjectName("Muted")
        self.chips = QLabel("")
        self.chips.setTextFormat(Qt.TextFormat.RichText)
        self.btn_extra = QToolButton()
        self.btn_extra.setText(self.ic("more") + tr("btn_more"))
        self.btn_extra.setCheckable(True)
        self.btn_extra.setToolTip(tr("tip_more"))
        self.btn_extra.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_extra.toggled.connect(self.set_extra_visible)
        self.btn_details = QToolButton()
        self.btn_details.setText(self.ic("details") + tr("btn_details"))
        self.btn_details.setCheckable(True)
        self.btn_details.setToolTip(tr("tip_details"))
        self.btn_details.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_details.toggled.connect(self.set_details_visible)
        top.addWidget(self.title_label, 1)
        top.addWidget(self.lbl_sleep)
        top.addWidget(self.chips)
        top.addWidget(self.btn_extra)
        top.addWidget(self.btn_details)
        layout.addLayout(top)

        transport = QWidget()
        transport.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        row = QHBoxLayout(transport)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(4)
        self.btn_prev = self.transport_button(self.ic("prev"), lambda: self.next_track(-1))
        self.btn_back = self.transport_button(self.ic("back"), lambda: self.seek_by(-1))
        self.btn_play = QPushButton(self.ic("play"))
        self.btn_play.setObjectName("PlayButton")
        self.btn_play.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_play.clicked.connect(self.toggle_play)
        self.btn_fwd = self.transport_button(self.ic("fwd"), lambda: self.seek_by(1))
        self.btn_next = self.transport_button(self.ic("next"), lambda: self.next_track(1))
        for b in (self.btn_prev, self.btn_back, self.btn_play, self.btn_fwd, self.btn_next):
            row.addWidget(b)
        self.lbl_pos = QLabel("0:00")
        self.lbl_pos.setObjectName("TimeLabel")
        self.lbl_pos.setMinimumWidth(58)
        self.lbl_pos.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.slider = ClickSlider()
        self.slider.setRange(0, 0)
        self.slider.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.slider.sliderMoved.connect(self.on_slider_moved)
        self.slider.sliderReleased.connect(lambda: self.on_slider_moved(self.slider.value()))
        self.lbl_dur = QLabel("0:00")
        self.lbl_dur.setObjectName("TimeLabel")
        self.lbl_dur.setMinimumWidth(58)
        row.addSpacing(8)
        row.addWidget(self.lbl_pos)
        row.addWidget(self.slider, 1)
        row.addWidget(self.lbl_dur)
        row.addSpacing(8)
        self.btn_mute = self.transport_button(self.ic("vol"), self.toggle_mute)
        self.vol_slider = ClickSlider()
        self.vol_slider.setRange(0, 100)
        self.vol_slider.setFixedWidth(110)
        self.vol_slider.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.vol_slider.valueChanged.connect(self.on_volume_slider)
        self.lbl_vol = QLabel("80%")
        self.lbl_vol.setObjectName("TimeLabel")
        self.lbl_vol.setMinimumWidth(40)
        row.addWidget(self.btn_mute)
        row.addWidget(self.vol_slider)
        row.addWidget(self.lbl_vol)
        layout.addWidget(transport)

        self.extra = QWidget()
        extra_row = QHBoxLayout(self.extra)
        extra_row.setContentsMargins(0, 0, 0, 0)
        self.btn_bookmark = QPushButton(self.ic("bm") + tr("btn_bookmark"))
        self.btn_bookmark.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_bookmark.clicked.connect(lambda: self.add_bookmark())
        self.btn_notes = QPushButton(self.ic("note") + tr("btn_notes"))
        self.btn_notes.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_notes.clicked.connect(self.open_notes)
        extra_row.addWidget(self.btn_bookmark)
        extra_row.addWidget(self.btn_notes)
        self.tag_button_box = QHBoxLayout()
        extra_row.addLayout(self.tag_button_box)
        extra_row.addStretch(1)

        extra_row.addWidget(QLabel(tr("lbl_end_mode")))
        self.end_combo = QComboBox()
        self.end_combo.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.end_combo.addItem(tr("end_next"), "next")
        self.end_combo.addItem(tr("end_stop"), "stop")
        self.end_combo.addItem(tr("end_repeat"), "repeat")
        self.end_combo.currentIndexChanged.connect(self.on_end_mode)
        extra_row.addWidget(self.end_combo)

        extra_row.addWidget(QLabel(tr("lbl_sleep")))
        self.sleep_combo = QComboBox()
        self.sleep_combo.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.sleep_combo.addItem(tr("sleep_off"), 0)
        for m in (5, 10, 15, 30, 45, 60):
            self.sleep_combo.addItem(tr("sleep_mins", m=m), m * 60)
        self.sleep_combo.addItem(tr("sleep_end"), -1)
        self.sleep_combo.currentIndexChanged.connect(self.on_sleep_selected)
        extra_row.addWidget(self.sleep_combo)

        extra_row.addWidget(QLabel(tr("lbl_speed")))
        self.speed_combo = QComboBox()
        self.speed_combo.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        for value in (0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0):
            self.speed_combo.addItem("%gx" % value, value)
        self.speed_combo.currentIndexChanged.connect(self.on_speed)
        extra_row.addWidget(self.speed_combo)
        self.extra.setVisible(bool(self.db.get("show_extra")))
        self.btn_extra.setChecked(bool(self.db.get("show_extra")))
        layout.addWidget(self.extra)
        self.tag_buttons = {}
        return bar

    def transport_button(self, text, slot):
        button = QPushButton(text)
        button.setObjectName("Transport")
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        button.clicked.connect(slot)
        return button

    def build_details(self):
        panel = QFrame()
        panel.setObjectName("DetailsPanel")
        panel.setFixedWidth(380)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(10, 10, 10, 10)
        head = QHBoxLayout()
        self.details_title = ElidedLabel(tr("details_no_audio"))
        self.details_title.setObjectName("NowTitle")
        close = QToolButton()
        close.setText("\u2715")
        close.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        close.clicked.connect(lambda: self.btn_details.setChecked(False))
        head.addWidget(self.details_title, 1)
        head.addWidget(close)
        layout.addLayout(head)
        self.tabs = QTabWidget()
        self.tabs.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        bookmarks = QWidget()
        bl = QVBoxLayout(bookmarks)
        self.bm_tree = QTreeWidget()
        self.bm_tree.setRootIsDecorated(False)
        self.bm_tree.setAlternatingRowColors(True)
        self.bm_tree.setHeaderLabels([tr("col_position"), tr("col_comment"), tr("col_saved_on")])
        self.bm_tree.setColumnWidth(0, 70)
        self.bm_tree.setColumnWidth(1, 120)
        self.bm_tree.itemActivated.connect(self.bookmark_activated)
        bl.addWidget(self.bm_tree, 1)
        hint = QLabel(tr("bm_hint"))
        hint.setObjectName("Hint")
        hint.setWordWrap(True)
        bl.addWidget(hint)
        buttons = QHBoxLayout()
        add = QPushButton("\U0001F516 " + tr("bm_add"))
        add.setObjectName("Primary")
        add.clicked.connect(lambda: self.add_bookmark(True))
        edit = QPushButton("\u270F")
        edit.setToolTip(tr("bm_edit"))
        edit.clicked.connect(self.edit_bookmark)
        delete = QPushButton("\U0001F5D1")
        delete.setToolTip(tr("bm_delete"))
        delete.clicked.connect(self.delete_bookmark)
        buttons.addWidget(add, 1)
        buttons.addWidget(edit)
        buttons.addWidget(delete)
        bl.addLayout(buttons)
        self.tabs.addTab(bookmarks, "\U0001F516 " + tr("tab_bookmarks"))

        notes = QWidget()
        nl = QVBoxLayout(notes)
        self.notes_list = QListWidget()
        self.notes_list.setMaximumHeight(150)
        self.notes_list.currentItemChanged.connect(self.on_note_selected)
        nl.addWidget(self.notes_list)
        self.note_edit = QPlainTextEdit()
        self.note_edit.setPlaceholderText(tr("note_placeholder"))
        nl.addWidget(self.note_edit, 1)
        self.note_dates = QLabel("")
        self.note_dates.setObjectName("Hint")
        self.note_dates.setWordWrap(True)
        nl.addWidget(self.note_dates)
        nb = QHBoxLayout()
        new = QPushButton("\u2795 " + tr("note_new"))
        new.clicked.connect(self.new_note)
        save = QPushButton("\U0001F4BE " + tr("note_save"))
        save.setObjectName("Primary")
        save.clicked.connect(lambda: self.save_note(True))
        delete_note = QPushButton("\U0001F5D1")
        delete_note.setToolTip(tr("note_delete"))
        delete_note.clicked.connect(self.delete_note)
        nb.addWidget(new)
        nb.addWidget(save, 1)
        nb.addWidget(delete_note)
        nl.addLayout(nb)
        QShortcut(QKeySequence("Ctrl+Return"), self.note_edit, activated=lambda: self.save_note(True))
        QShortcut(QKeySequence("Ctrl+S"), self.note_edit, activated=lambda: self.save_note(True))
        self.tabs.addTab(notes, "\U0001F4DD " + tr("tab_notes"))

        tags = QWidget()
        tl = QVBoxLayout(tags)
        self.tag_list = QListWidget()
        self.tag_list.itemChanged.connect(self.on_tag_item_changed)
        tl.addWidget(self.tag_list, 1)
        tag_hint = QLabel(tr("tags_panel_hint"))
        tag_hint.setObjectName("Hint")
        tag_hint.setWordWrap(True)
        tl.addWidget(tag_hint)
        self.tabs.addTab(tags, "\U0001F3F7 " + tr("tab_tags_panel"))

        layout.addWidget(self.tabs, 1)
        return panel

    def connect_player(self):
        self.player.positionChanged.connect(self.on_position)
        self.player.durationChanged.connect(self.on_duration)
        self.player.playbackStateChanged.connect(self.on_state)
        self.player.mediaStatusChanged.connect(self.on_status)
        self.player.errorOccurred.connect(self.on_error)

    def apply_audio_settings(self):
        volume = int(self.db.get("volume"))
        self.vol_slider.blockSignals(True)
        self.vol_slider.setValue(volume)
        self.vol_slider.blockSignals(False)
        self.lbl_vol.setText("%d%%" % volume)
        self.audio.setVolume(to_linear(volume))
        muted = bool(self.db.get("muted"))
        self.audio.setMuted(muted)
        self.btn_mute.setText(self.ic("mute") if muted else self.ic("vol"))
        speed = float(self.db.get("speed"))
        index = self.speed_combo.findData(speed)
        self.speed_combo.blockSignals(True)
        self.speed_combo.setCurrentIndex(index if index >= 0 else 2)
        self.speed_combo.blockSignals(False)
        self.player.setPlaybackRate(speed)

        mode = self.db.get("end_mode")
        if mode not in ("next", "stop", "repeat"):
            mode = "next" if self.db.get("autoplay_next") else "stop"
        e_idx = self.end_combo.findData(mode)
        self.end_combo.blockSignals(True)
        self.end_combo.setCurrentIndex(max(0, e_idx))
        self.end_combo.blockSignals(False)

        step = int(self.db.get("seek_step"))
        self.btn_back.setToolTip(tr("tip_back", n=step))
        self.btn_fwd.setToolTip(tr("tip_forward", n=step))
        self.btn_prev.setToolTip(tr("tip_prev"))
        self.btn_next.setToolTip(tr("tip_next"))
        self.btn_play.setToolTip(tr("tip_play"))
        self.btn_mute.setToolTip(tr("tip_mute"))
        self.btn_bookmark.setToolTip(tr("tip_bookmark"))
        self.btn_notes.setToolTip(tr("tip_notes"))

    def on_end_mode(self, index):
        mode = self.end_combo.itemData(index)
        if mode:
            self.db.set("end_mode", mode)
            self.db.set("autoplay_next", mode == "next")

    def on_sleep_selected(self, index):
        val = self.sleep_combo.itemData(index)
        self.sleep_timer.stop()
        self.sleep_remaining_sec = 0
        self.sleep_after_track = False
        if val == -1:
            self.sleep_after_track = True
        elif val and val > 0:
            self.sleep_remaining_sec = int(val)
            self.sleep_timer.start()
        self.update_sleep_label()

    def on_sleep_tick(self):
        if self.sleep_remaining_sec <= 1:
            self.sleep_timer.stop()
            self.sleep_remaining_sec = 0
            self.sleep_combo.setCurrentIndex(0)
            self.player.pause()
            self.update_sleep_label()
            self.status(tr("msg_sleep_done"), 7000)
            return
        self.sleep_remaining_sec -= 1
        self.update_sleep_label()

    def update_sleep_label(self):
        if self.sleep_after_track:
            self.lbl_sleep.setText("\u23F1 " + tr("sleep_after_track"))
        elif self.sleep_remaining_sec > 0:
            m, s = divmod(self.sleep_remaining_sec, 60)
            self.lbl_sleep.setText("\u23F1 " + tr("sleep_left", t="%02d:%02d" % (m, s)))
        else:
            self.lbl_sleep.setText("")

    def refresh_tag_ui(self):
        self.load_tag_defs()
        while self.tag_button_box.count():
            item = self.tag_button_box.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.tag_buttons = {}
        for d in self.tag_defs:
            button = QToolButton()
            button.setIcon(badge_icon(d["letter"], d["color"], 18))
            button.setText(d["name"])
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            button.setCheckable(True)
            button.setToolTip("Alt+%s" % d["key"].upper())
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            button.clicked.connect(lambda _=False, k=d["key"]: self.toggle_tag(k))
            self.tag_button_box.addWidget(button)
            self.tag_buttons[d["key"]] = button
        self.refresh_tag_state()

    def refresh_tag_state(self):
        active = self.db.track_tag_dates(self.current_id()) if self.current else {}
        for key, button in self.tag_buttons.items():
            button.blockSignals(True)
            button.setChecked(key in active)
            button.setEnabled(self.current is not None)
            button.blockSignals(False)
        chips = []
        for d in self.tag_defs:
            if d["key"] in active:
                chips.append(
                    '<span style="background-color:%s;color:#ffffff;font-weight:bold;">&nbsp;%s&nbsp;</span>'
                    % (d["color"], d["letter"])
                )
        self.chips.setText("&nbsp;".join(chips))
        self.refreshing_tags = True
        self.tag_list.clear()
        for d in self.tag_defs:
            since = active.get(d["key"])
            text = "%s   (Alt+%s)" % (d["name"], d["key"].upper())
            if since:
                text += "\n" + tr("tag_since", date=since)
            item = QListWidgetItem(badge_icon(d["letter"], d["color"], 22), text)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if since else Qt.CheckState.Unchecked)
            item.setData(USER, d["key"])
            self.tag_list.addItem(item)
        self.refreshing_tags = False

    def on_tag_item_changed(self, item):
        if self.refreshing_tags or not self.current:
            return
        key = item.data(USER)
        wanted = item.checkState() == Qt.CheckState.Checked
        has = key in self.db.track_tag_dates(self.current_id())
        if wanted != has:
            self.toggle_tag(key)

    def toggle_tag(self, key, track_id=None):
        track_id = track_id or self.current_id()
        if not track_id or key not in self.tag_by_key:
            self.status(tr("msg_nothing_playing"))
            return
        on = self.db.toggle_tag(track_id, key)
        name = self.tag_by_key[key]["name"]
        self.status(tr("msg_tag_on", name=name) if on else tr("msg_tag_off", name=name))
        if track_id == self.current_id():
            self.refresh_tag_state()
        self.invalidate()

    def show_page(self, index):
        self.nav_buttons[index].setChecked(True)
        self.stack.setCurrentIndex(index)
        self.db.set("last_page", index)
        self.refresh_page(index)
        self.setFocus()

    def refresh_page(self, index):
        self.dirty.discard(index)
        self.pages[index].refresh()

    def invalidate(self):
        self.dirty = set(range(len(self.pages)))
        self.inval_timer.start()

    def flush_invalidate(self):
        self.dirty.discard(self.stack.currentIndex())
        self.pages[self.stack.currentIndex()].refresh()

    def play_ids(self, track_id, ids):
        self.queue = list(ids)
        self.load_track(track_id)

    def open_track_at(self, track_id, position=None, tab=None):
        if position is not None:
            ok = self.load_track(track_id, position=position, ask=False)
        else:
            ok = self.load_track(track_id)
        if ok and tab == "notes":
            self.open_notes()
        elif ok and tab:
            self.show_details(tab)

    def ask_resume(self, row, startup=False):
        pos = fmt_time(row["last_position_ms"])
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle(tr("resume_title"))
        box.setTextFormat(Qt.TextFormat.RichText)
        box.setText(
            tr(
                "resume_text",
                name=row["name"],
                pos=pos,
                total=fmt_time(row["duration_ms"]),
                when=row["last_played_at"] or "-",
            )
        )
        b_resume = box.addButton(tr("resume_continue", pos=pos), QMessageBox.ButtonRole.AcceptRole)
        b_restart = box.addButton(tr("resume_restart"), QMessageBox.ButtonRole.DestructiveRole)
        b_load = None
        if startup:
            b_load = box.addButton(tr("resume_load_only"), QMessageBox.ButtonRole.ActionRole)
        box.addButton(tr("cancel"), QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(b_resume)
        box.exec()
        clicked = box.clickedButton()
        if clicked is b_resume:
            return "resume"
        if clicked is b_restart:
            return "restart"
        if b_load is not None and clicked is b_load:
            return "load"
        return None

    def load_track(self, track_id, position=None, autoplay=True, ask=True):
        row = self.db.track(track_id)
        if row is None:
            return False
        if not os.path.exists(row["path"]):
            self.status(tr("msg_file_missing", name=row["name"]))
            self.start_scan(True)
            return False
        if (
            self.current
            and self.current["id"] == row["id"]
            and self.pending is None
            and self.player.source().isValid()
        ):
            if position is not None:
                self.player.setPosition(int(position))
            if autoplay:
                self.player.play()
            return True
        saved = row["last_position_ms"] or 0
        resumable = saved > RESUME_MIN_MS and not row["completed"]
        if position is None:
            if resumable:
                if ask and self.db.get("ask_resume"):
                    choice = self.ask_resume(row)
                    if choice is None:
                        return False
                    position = saved if choice == "resume" else 0
                else:
                    position = saved
            else:
                position = 0
        self.commit_note()
        self.save_position()
        self.end_session()
        self.current = row
        self.loaded = False
        self.counted = False
        self.start_position = int(position)
        self.pending = (int(position), autoplay)
        self.db.set("last_track_id", row["id"])
        self.title_label.setText(row["name"])
        self.details_title.setText(row["name"])
        self.setWindowTitle("%s \u2014 %s" % (row["name"], tr("app_title")))
        self.slider.setRange(0, int(row["duration_ms"] or 0))
        self.slider.setValue(int(position))
        self.lbl_pos.setText(fmt_time(position))
        self.lbl_dur.setText(fmt_time(row["duration_ms"]))
        self.player.setSource(QUrl())
        self.player.setSource(QUrl.fromLocalFile(row["path"]))
        self.new_note(commit=False)
        self.refresh_bookmarks()
        self.refresh_notes()
        self.refresh_tag_state()
        self.invalidate()
        return True

    def on_status(self, status):
        MS = QMediaPlayer.MediaStatus
        if status == MS.EndOfMedia:
            self.on_finished()
        elif status in (MS.LoadedMedia, MS.BufferedMedia) and self.pending is not None:
            position, autoplay = self.pending
            self.pending = None
            self.loaded = True
            if position > 0:
                self.player.setPosition(position)
            if autoplay:
                self.player.play()

    def on_error(self, error, message=""):
        self.pending = None
        self.status(tr("msg_play_error", error=message or str(error)), 8000)

    def format_session_details(self, session):
        start_str = fmt_time(session["start_pos"])
        end_str = fmt_time(session["end_pos"])
        pauses = session["pauses"]
        summary = tr("hist_from_to", start=start_str, end=end_str)
        if pauses:
            summary += "   |   " + tr("hist_pause_count", n=len(pauses))
        lines = [
            summary,
            tr("hist_started", ts=session["started_at"]),
            tr("hist_ended", ts=session["ended_at"] or session["started_at"]),
            tr("hist_stopped_at", pos=end_str),
        ]
        if session["completed"]:
            lines.append(tr("hist_completed_yes"))
        lines.append(tr("hist_pause_count", n=len(pauses)))
        if pauses:
            lines.append(tr("hist_pauses"))
            for idx, entry in enumerate(pauses, 1):
                lines.append("  %d. %s" % (idx, entry))
        return "\n".join(lines)

    def flush_session(self):
        if not self.session:
            return
        self.db.update_history(
            self.session["history_id"],
            self.format_session_details(self.session),
            self.session["end_pos"],
        )

    def end_session(self, completed=False, final_pos=None):
        if not self.session:
            return
        if final_pos is not None:
            self.session["end_pos"] = int(final_pos)
        elif self.loaded and self.pending is None and self.current and self.current["id"] == self.session["track_id"]:
            self.session["end_pos"] = int(self.player.position())
        self.session["ended_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        if completed:
            self.session["completed"] = True
        self.flush_session()
        self.session = None

    def on_finished(self):
        if not self.current:
            return
        row = self.current
        final_pos = self.player.duration() or row["duration_ms"] or 0
        self.end_session(completed=True, final_pos=final_pos)
        self.db.mark_completed(row["id"])
        self.db.log("completed", row)
        self.loaded = False
        self.counted = False
        self.invalidate()
        if self.sleep_after_track:
            self.sleep_after_track = False
            self.sleep_combo.setCurrentIndex(0)
            self.update_sleep_label()
            self.status(tr("msg_sleep_done"), 7000)
            return
        mode = self.end_combo.currentData() or self.db.get("end_mode")
        if mode == "repeat":
            QTimer.singleShot(120, lambda: self.load_track(row["id"], position=0, autoplay=True, ask=False))
        elif mode == "next" and self.queue and row["id"] in self.queue:
            index = self.queue.index(row["id"]) + 1
            if index < len(self.queue):
                QTimer.singleShot(200, lambda: self.load_track(self.queue[index], position=0, ask=False))

    def next_track(self, step):
        if not self.queue or not self.current or self.current["id"] not in self.queue:
            self.status(tr("msg_no_queue"))
            return
        index = self.queue.index(self.current["id"]) + step
        if 0 <= index < len(self.queue):
            self.load_track(self.queue[index], position=0, ask=False)

    def on_position(self, position):
        if not self.slider.isSliderDown():
            self.slider.setValue(position)
        self.lbl_pos.setText(fmt_time(position))

    def on_duration(self, duration):
        if duration <= 0:
            return
        self.slider.setRange(0, duration)
        self.lbl_dur.setText(fmt_time(duration))
        if self.current and abs(duration - (self.current["duration_ms"] or 0)) > 1500:
            self.db.set_duration(self.current["id"], duration)

    def on_state(self, state):
        playing = state == QMediaPlayer.PlaybackState.PlayingState
        self.btn_play.setText(self.ic("pause") if playing else self.ic("play"))
        if playing:
            if self.pending is None:
                self.loaded = True
            if self.current and not self.counted:
                self.counted = True
                start = self.player.position()
                self.db.mark_played(self.current["id"])
                if start > RESUME_MIN_MS:
                    hist_id = self.db.log("resumed", self.current, position_ms=start)
                else:
                    hist_id = self.db.log("played", self.current, position_ms=start)
                now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                self.session = {
                    "history_id": hist_id,
                    "track_id": self.current["id"],
                    "started_at": now,
                    "ended_at": now,
                    "start_pos": int(start),
                    "end_pos": int(start),
                    "pauses": [],
                    "completed": False,
                }
                self.flush_session()
                self.invalidate()
            self.save_timer.start()
        else:
            self.save_timer.stop()
            if state == QMediaPlayer.PlaybackState.PausedState:
                self.save_position()
                if self.session and self.current and self.session["track_id"] == self.current["id"]:
                    pos = int(self.player.position())
                    self.session["end_pos"] = pos
                    self.session["ended_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    self.session["pauses"].append("%s (%s)" % (fmt_time(pos), datetime.now().strftime("%H:%M:%S")))
                    self.flush_session()
                self.invalidate()

    def save_position(self):
        if not self.current or not self.loaded or self.pending is not None:
            return
        position = self.player.position()
        if position <= 0 and self.start_position > 0 and not self.counted:
            return
        self.db.set_position(self.current["id"], position)
        if self.session and self.session["track_id"] == self.current["id"] and self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.session["end_pos"] = int(position)
            self.session["ended_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            self.flush_session()

    def toggle_play(self):
        if not self.current:
            row = self.db.track(self.db.get("last_track_id"))
            if row:
                self.load_track(row["id"])
            else:
                self.status(tr("msg_nothing_playing"))
            return
        if self.pending is not None:
            self.pending = (self.pending[0], not self.pending[1])
            return
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        else:
            self.player.play()

    def seek_by(self, direction):
        if not self.current or self.pending is not None:
            return
        step = int(self.db.get("seek_step")) * 1000 * direction
        duration = self.player.duration()
        target = max(0, self.player.position() + step)
        if duration > 0:
            target = min(target, duration)
        self.player.setPosition(target)
        self.status(
            "%s  %s / %s" % ("\u23E9" if direction > 0 else "\u23EA", fmt_time(target), fmt_time(duration)), 2000
        )

    def seek_to(self, position, play=False):
        if not self.current or self.pending is not None:
            return
        self.player.setPosition(int(position))
        if play:
            self.player.play()

    def on_slider_moved(self, value):
        if self.current and self.pending is None:
            self.player.setPosition(int(value))

    def on_volume_slider(self, value):
        self.set_volume(value)

    def set_volume(self, value, announce=False):
        value = max(0, min(100, int(value)))
        self.vol_slider.blockSignals(True)
        self.vol_slider.setValue(value)
        self.vol_slider.blockSignals(False)
        self.lbl_vol.setText("%d%%" % value)
        self.audio.setVolume(to_linear(value))
        self.db.set("volume", value)
        if announce:
            self.status("\U0001F50A %d%%" % value, 1500)

    def change_volume(self, delta):
        if delta > 0 and self.audio.isMuted():
            self.toggle_mute()
        self.set_volume(self.vol_slider.value() + delta, True)

    def toggle_mute(self):
        muted = not self.audio.isMuted()
        self.audio.setMuted(muted)
        self.db.set("muted", muted)
        self.btn_mute.setText(self.ic("mute") if muted else self.ic("vol"))
        self.status(tr("msg_muted") if muted else tr("msg_unmuted"), 1500)

    def on_speed(self, index):
        value = self.speed_combo.itemData(index)
        if value:
            self.player.setPlaybackRate(float(value))
            self.db.set("speed", float(value))

    def set_extra_visible(self, on):
        self.extra.setVisible(on)
        self.db.set("show_extra", bool(on))

    def set_details_visible(self, on):
        self.details.setVisible(on)

    def show_details(self, tab=None):
        self.btn_details.setChecked(True)
        names = {"bookmarks": 0, "notes": 1, "tags": 2}
        if tab in names:
            self.tabs.setCurrentIndex(names[tab])

    def toggle_details(self):
        self.btn_details.setChecked(not self.btn_details.isChecked())

    def toggle_extra(self):
        self.btn_extra.setChecked(not self.btn_extra.isChecked())

    def add_bookmark(self, ask=False):
        if not self.current:
            self.status(tr("msg_nothing_playing"))
            return
        position = self.player.position()
        comment = ""
        if ask or self.db.get("ask_bookmark_comment"):
            answer = ask_text(self, tr("bm_add"), tr("bm_comment_label", pos=fmt_time(position)))
            if answer is None:
                return
            comment = answer.strip()
        self.db.add_bookmark(self.current["id"], position, comment)
        self.refresh_bookmarks()
        self.status(tr("msg_bookmark_saved", pos=fmt_time(position)))
        self.invalidate()

    def refresh_bookmarks(self):
        self.bm_tree.clear()
        if not self.current:
            return
        for b in self.db.bookmarks(self.current["id"]):
            item = QTreeWidgetItem([fmt_time(b["position_ms"]), b["comment"] or "", b["created_at"]])
            item.setData(0, USER, b["id"])
            item.setData(0, USER + 1, b["position_ms"])
            item.setToolTip(1, b["comment"] or "")
            item.setToolTip(2, "%s %s\n%s %s" % (tr("created"), b["created_at"], tr("edited"), b["updated_at"]))
            self.bm_tree.addTopLevelItem(item)

    def bookmark_activated(self, item, column):
        self.seek_to(item.data(0, USER + 1), play=True)

    def edit_bookmark(self):
        item = self.bm_tree.currentItem()
        if not item:
            return
        answer = ask_text(self, tr("bm_edit"), tr("bm_comment_label", pos=item.text(0)), item.text(1))
        if answer is not None:
            self.db.update_bookmark(item.data(0, USER), answer.strip())
            self.refresh_bookmarks()
            self.invalidate()

    def delete_bookmark(self):
        item = self.bm_tree.currentItem()
        if item and confirm(self, tr("bm_delete"), tr("bm_delete_confirm", pos=item.text(0))):
            self.db.delete_bookmark(item.data(0, USER))
            self.refresh_bookmarks()
            self.invalidate()

    def open_notes(self):
        if not self.current:
            self.status(tr("msg_nothing_playing"))
            return
        self.show_details("notes")
        self.note_edit.setFocus()

    def refresh_notes(self, select_id=None):
        self.notes_list.blockSignals(True)
        self.notes_list.clear()
        if self.current:
            for n in self.db.notes(self.current["id"]):
                label = "%s  \u00B7  %s" % (n["updated_at"][:16], one_line(n["text"], 40))
                item = QListWidgetItem(label)
                item.setData(USER, n["id"])
                item.setToolTip("%s %s\n%s %s" % (tr("created"), n["created_at"], tr("edited"), n["updated_at"]))
                self.notes_list.addItem(item)
                if n["id"] == select_id:
                    self.notes_list.setCurrentItem(item)
        self.notes_list.blockSignals(False)

    def new_note(self, commit=True):
        if commit:
            self.commit_note()
        self.editing_note_id = None
        self.note_original = ""
        self.note_edit.clear()
        self.note_dates.setText("")
        self.notes_list.blockSignals(True)
        self.notes_list.clearSelection()
        self.notes_list.setCurrentRow(-1)
        self.notes_list.blockSignals(False)
        if commit:
            self.note_edit.setFocus()

    def on_note_selected(self, item, previous):
        if item is None or not self.current:
            return
        self.commit_note(keep_selection=True)
        note_id = item.data(USER)
        for n in self.db.notes(self.current["id"]):
            if n["id"] == note_id:
                self.editing_note_id = note_id
                self.note_original = n["text"]
                self.note_edit.setPlainText(n["text"])
                self.note_dates.setText(
                    "%s %s   \u2022   %s %s" % (tr("created"), n["created_at"], tr("edited"), n["updated_at"])
                )
                break

    def commit_note(self, keep_selection=False):
        if not self.current:
            return
        text = self.note_edit.toPlainText()
        if text.strip() and text != self.note_original:
            self.save_note(False, keep_selection)

    def save_note(self, announce=True, keep_selection=False):
        if not self.current:
            return
        text = self.note_edit.toPlainText()
        if not text.strip():
            return
        if self.editing_note_id:
            if text != self.note_original:
                self.db.update_note(self.editing_note_id, text)
            note_id = self.editing_note_id
        else:
            note_id = self.db.add_note(self.current["id"], text)
        self.editing_note_id = note_id
        self.note_original = text
        if not keep_selection:
            self.refresh_notes(note_id)
        self.note_dates.setText(
            "%s %s" % (tr("edited"), datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        )
        if announce:
            self.status(tr("msg_note_saved"))
        self.invalidate()

    def delete_note(self):
        if not self.editing_note_id:
            self.new_note(commit=False)
            return
        if confirm(self, tr("note_delete"), tr("note_delete_confirm")):
            self.db.delete_note(self.editing_note_id)
            self.new_note(commit=False)
            self.refresh_notes()
            self.invalidate()

    def start_scan(self, force=False):
        if self.scan_worker is not None and self.scan_worker.isRunning():
            self.scan_again = True
            return
        roots = [f["path"] for f in self.db.folders()]
        known = self.db.known_files()
        worker = ScanWorker(roots, known, self)
        worker.scan_finished.connect(self.on_scan_done)
        self.scan_worker = worker
        worker.start()

    def on_scan_done(self, result):
        changes = 0
        with self.db.batch():
            for info in result["changed"]:
                self.apply_info(info)
                changes += 1
            self.db.sync_missing(result["seen"], result["gone"])
        self.update_watcher(result["dirs"])
        worker = self.scan_worker
        self.scan_worker = None
        if worker is not None:
            worker.wait()
            worker.deleteLater()
        if changes:
            self.status(tr("msg_scan_changes", n=changes))
        self.invalidate()
        if self.startup_pending:
            self.startup_pending = False
            QTimer.singleShot(0, self.startup_resume)
        if self.scan_again:
            self.scan_again = False
            QTimer.singleShot(500, lambda: self.start_scan())

    def apply_info(self, info):
        existing = self.db.track_by_path(info["path"])
        if existing:
            self.db.update_track_file(existing["id"], info)
            return existing["id"]
        candidate = self.db.find_relink_candidate(info["fingerprint"], info["path"])
        if candidate:
            self.db.relink_track(candidate["id"], info)
            return candidate["id"]
        return self.db.add_track(info)

    def update_watcher(self, dirs):
        old = self.watcher.directories()
        if old:
            self.watcher.removePaths(old)
        roots = [f["path"] for f in self.db.folders() if os.path.isdir(f["path"])]
        paths = list(dict.fromkeys(roots + list(dirs)))[:200]
        if paths:
            self.watcher.addPaths(paths)

    def startup_resume(self):
        row = self.db.track(self.db.get("last_track_id"))
        if not row or row["missing"] or not os.path.exists(row["path"]):
            return
        saved = row["last_position_ms"] or 0
        if saved > RESUME_MIN_MS and not row["completed"]:
            choice = self.ask_resume(row, startup=True)
            if choice == "resume":
                self.load_track(row["id"], position=saved, autoplay=True, ask=False)
            elif choice == "restart":
                self.load_track(row["id"], position=0, autoplay=True, ask=False)
            elif choice == "load":
                self.load_track(row["id"], position=saved, autoplay=False, ask=False)

    def add_folder_dialog(self):
        start = self.db.get("last_dir") or os.path.expanduser("~")
        path = QFileDialog.getExistingDirectory(self, tr("lib_add_folder"), start)
        if path:
            self.add_folder(path)

    def add_folder(self, path):
        self.db.set("last_dir", os.path.dirname(os.path.normpath(path)))
        _, new = self.db.add_folder(path)
        self.status(tr("msg_folder_added") if new else tr("msg_folder_exists"))
        self.start_scan(True)
        self.invalidate()
        self.show_page(0)

    def remove_folder(self, folder_id):
        sub_ids = self.db.subfolder_ids(folder_id)
        if sub_ids:
            box = QMessageBox(self)
            box.setIcon(QMessageBox.Icon.Question)
            box.setWindowTitle(tr("lib_remove_folder"))
            box.setText(tr("lib_remove_subfolders_confirm", n=len(sub_ids)))
            b_with = box.addButton(tr("btn_remove_with_sub"), QMessageBox.ButtonRole.AcceptRole)
            b_only = box.addButton(tr("btn_remove_only_this"), QMessageBox.ButtonRole.ActionRole)
            box.addButton(tr("cancel"), QMessageBox.ButtonRole.RejectRole)
            box.exec()
            clicked = box.clickedButton()
            if clicked is b_with:
                self.db.remove_folder(folder_id, include_subfolders=True)
            elif clicked is b_only:
                self.db.remove_folder(folder_id, include_subfolders=False)
            else:
                return
            self.start_scan(True)
            self.invalidate()
        elif confirm(self, tr("lib_remove_folder"), tr("lib_remove_confirm")):
            self.db.remove_folder(folder_id, include_subfolders=False)
            self.start_scan(True)
            self.invalidate()

    def open_files_dialog(self):
        patterns = " ".join("*" + ext for ext in sorted(AUDIO_EXTENSIONS))
        start = self.db.get("last_dir") or os.path.expanduser("~")
        paths, _ = QFileDialog.getOpenFileNames(
            self, tr("side_open_files"), start, "%s (%s);;%s (*.*)" % (tr("audio_files"), patterns, tr("all_files"))
        )
        if paths:
            self.add_files(paths)

    def add_files(self, paths):
        ids = []
        new_folders = False
        with self.db.batch():
            for path in paths:
                try:
                    folder = os.path.dirname(os.path.normpath(path))
                    if folder and os.path.isdir(folder):
                        _, added_f = self.db.add_folder(folder)
                        if added_f:
                            new_folders = True
                    ids.append(self.apply_info(inspect_file(path)))
                except OSError:
                    continue
        if paths:
            self.db.set("last_dir", os.path.dirname(os.path.normpath(paths[0])))
        if new_folders:
            self.start_scan(True)
        self.invalidate()
        if ids:
            self.queue = ids
            self.load_track(ids[0])

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        files = []
        for url in event.mimeData().urls():
            path = url.toLocalFile()
            if os.path.isdir(path):
                self.add_folder(path)
            elif is_audio(path):
                files.append(path)
        if files:
            self.add_files(files)

    def show_track_menu(self, track_ids, pos):
        ids = [track_ids] if isinstance(track_ids, int) else list(track_ids)
        if not ids:
            return
        if len(ids) == 1:
            track_id = ids[0]
            row = self.db.track(track_id)
            if not row:
                return
            menu = QMenu(self)
            menu.addAction("\u25B6  " + tr("menu_play"), lambda: self.load_track(track_id))
            menu.addAction("\u23EE  " + tr("menu_play_start"), lambda: self.load_track(track_id, position=0, ask=False))
            tag_menu = menu.addMenu("\U0001F3F7  " + tr("menu_tags"))
            active = self.db.track_tag_dates(track_id)
            for d in self.tag_defs:
                action = tag_menu.addAction(
                    badge_icon(d["letter"], d["color"], 16), "%s  (Alt+%s)" % (d["name"], d["key"].upper())
                )
                action.setCheckable(True)
                action.setChecked(d["key"] in active)
                action.triggered.connect(lambda _=False, k=d["key"]: self.toggle_tag(k, track_id))
            menu.addSeparator()
            menu.addAction("\u270F  " + tr("menu_rename"), lambda: self.rename_track(track_id))
            menu.addAction("\U0001F4C2  " + tr("menu_move"), lambda: self.move_track(track_id))
            menu.addAction(tr("menu_reset"), lambda: self.reset_progress(track_id))
            menu.addAction(tr("menu_show_file"), lambda: self.show_in_folder(row["path"]))
            menu.addSeparator()
            menu.addAction(tr("menu_remove_lib"), lambda: self.remove_track_from_library(track_id))
            menu.addAction("\U0001F5D1  " + tr("menu_delete_file"), lambda: self.delete_track_file(track_id))
            menu.exec(pos)
            return

        tag_map = self.db.tag_map()
        menu = QMenu(self)
        menu.addAction("\u25B6  " + tr("menu_play_selected", n=len(ids)), lambda: self.play_ids(ids[0], ids))
        tag_menu = menu.addMenu("\U0001F3F7  " + tr("menu_tags"))
        for d in self.tag_defs:
            all_have = all(d["key"] in tag_map.get(tid, []) for tid in ids)
            action = tag_menu.addAction(
                badge_icon(d["letter"], d["color"], 16), "%s  (Alt+%s)" % (d["name"], d["key"].upper())
            )
            action.setCheckable(True)
            action.setChecked(all_have)
            action.triggered.connect(lambda _=False, k=d["key"], add=not all_have: self.set_tag_many(k, ids, add))
        menu.addSeparator()
        menu.addAction("\U0001F4C2  " + tr("menu_move_many", n=len(ids)), lambda: self.move_tracks(ids))
        menu.addAction(tr("menu_reset_many", n=len(ids)), lambda: self.reset_progress_many(ids))
        menu.addSeparator()
        menu.addAction(tr("menu_remove_lib_many", n=len(ids)), lambda: self.remove_tracks_from_library(ids))
        menu.addAction("\U0001F5D1  " + tr("menu_delete_file_many", n=len(ids)), lambda: self.delete_tracks_files(ids))
        menu.exec(pos)

    def set_tag_many(self, key, track_ids, add=True):
        if key not in self.tag_by_key:
            return
        with self.db.batch():
            for tid in track_ids:
                has = key in self.db.track_tag_dates(tid)
                if add and not has:
                    self.db.toggle_tag(tid, key)
                elif not add and has:
                    self.db.toggle_tag(tid, key)
        name = self.tag_by_key[key]["name"]
        self.status(tr("msg_tag_on", name=name) if add else tr("msg_tag_off", name=name))
        if self.current_id() in track_ids:
            self.refresh_tag_state()
        self.invalidate()

    def reset_progress_many(self, track_ids):
        with self.db.batch():
            for tid in track_ids:
                self.db.reset_progress(tid)
        self.invalidate()

    def move_tracks(self, track_ids):
        first = self.db.track(track_ids[0])
        start_dir = os.path.dirname(first["path"]) if first else (self.db.get("last_dir") or os.path.expanduser("~"))
        dest_dir = QFileDialog.getExistingDirectory(self, tr("move_title"), start_dir)
        if not dest_dir:
            return
        dest_dir = os.path.normpath(dest_dir)
        self.db.add_folder(dest_dir)
        for tid in track_ids:
            row = self.db.track(tid)
            if not row or not os.path.exists(row["path"]):
                continue
            dest_path = os.path.join(dest_dir, os.path.basename(row["path"]))
            if os.path.normcase(dest_path) == os.path.normcase(row["path"]):
                continue
            if os.path.exists(dest_path):
                self.status(tr("move_many_exists", name=os.path.basename(row["path"])), 5000)
                continue
            state = self.suspend_for_file_op(tid)
            try:
                shutil.move(row["path"], dest_path)
            except OSError as error:
                info_box(self, tr("menu_move"), str(error), QMessageBox.Icon.Warning)
                self.restore_after_file_op(tid, row["path"], state)
                continue
            self.db.move_track_record(tid, dest_path)
            self.restore_after_file_op(tid, dest_path, state)
        self.start_scan(True)
        self.invalidate()

    def remove_tracks_from_library(self, track_ids):
        if not confirm(self, tr("menu_remove_lib"), tr("remove_lib_many_confirm", n=len(track_ids))):
            return
        if self.current_id() in track_ids:
            self.clear_current_player()
        with self.db.batch():
            for tid in track_ids:
                self.db.remove_track_record(tid, deleted=False)
        self.invalidate()

    def delete_tracks_files(self, track_ids):
        if not confirm(self, tr("menu_delete_file"), tr("delete_file_many_confirm", n=len(track_ids))):
            return
        if self.current_id() in track_ids:
            self.clear_current_player()
        for tid in track_ids:
            row = self.db.track(tid)
            if not row:
                continue
            if os.path.exists(row["path"]):
                if not QFile.moveToTrash(row["path"]):
                    if not confirm(self, tr("menu_delete_file"), tr("delete_perm_confirm", name=row["name"])):
                        continue
                    try:
                        os.remove(row["path"])
                    except OSError as error:
                        info_box(self, tr("menu_delete_file"), str(error), QMessageBox.Icon.Warning)
                        continue
            self.db.remove_track_record(tid, deleted=True)
        self.invalidate()

    def suspend_for_file_op(self, track_id):
        if self.current_id() != track_id:
            return None
        was_playing = self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState
        pos = self.player.position()
        self.save_position()
        self.player.stop()
        self.player.setSource(QUrl())
        return pos, was_playing

    def restore_after_file_op(self, track_id, file_path, state):
        if state is None:
            return
        pos, was_playing = state
        row = self.db.track(track_id)
        self.current = row
        if row:
            self.title_label.setText(row["name"])
            self.details_title.setText(row["name"])
            self.setWindowTitle("%s \u2014 %s" % (row["name"], tr("app_title")))
        self.pending = (pos, was_playing)
        self.loaded = False
        self.player.setSource(QUrl.fromLocalFile(file_path))

    def clear_current_player(self):
        self.end_session()
        self.player.stop()
        self.player.setSource(QUrl())
        self.current = None
        self.pending = None
        self.loaded = False
        self.counted = False
        self.title_label.setText(tr("nothing_playing"))
        self.details_title.setText(tr("details_no_audio"))
        self.setWindowTitle(tr("app_title"))
        self.slider.setRange(0, 0)
        self.lbl_pos.setText("0:00")
        self.lbl_dur.setText("0:00")
        self.refresh_bookmarks()
        self.refresh_notes()
        self.refresh_tag_state()

    def rename_track(self, track_id):
        row = self.db.track(track_id)
        if not row or not os.path.exists(row["path"]):
            return
        old_dir = os.path.dirname(row["path"])
        old_base = os.path.basename(row["path"])
        stem, ext = os.path.splitext(old_base)
        new_stem = ask_text(self, tr("menu_rename"), tr("rename_prompt"), stem)
        if new_stem is None:
            return
        new_stem = new_stem.strip()
        if not new_stem or new_stem == stem:
            return
        if any(ch in new_stem for ch in '\\/:*?"<>|'):
            info_box(self, tr("menu_rename"), tr("rename_invalid"), QMessageBox.Icon.Warning)
            return
        new_path = os.path.join(old_dir, new_stem + ext)
        if os.path.exists(new_path):
            info_box(self, tr("menu_rename"), tr("rename_exists"), QMessageBox.Icon.Warning)
            return
        state = self.suspend_for_file_op(track_id)
        try:
            os.rename(row["path"], new_path)
        except OSError as error:
            info_box(self, tr("menu_rename"), str(error), QMessageBox.Icon.Warning)
            self.restore_after_file_op(track_id, row["path"], state)
            return
        self.db.rename_track_record(track_id, new_path)
        self.restore_after_file_op(track_id, new_path, state)
        self.invalidate()

    def move_track(self, track_id):
        row = self.db.track(track_id)
        if not row or not os.path.exists(row["path"]):
            return
        dest_dir = QFileDialog.getExistingDirectory(self, tr("move_title"), os.path.dirname(row["path"]))
        if not dest_dir:
            return
        dest_path = os.path.join(os.path.normpath(dest_dir), os.path.basename(row["path"]))
        if os.path.normcase(dest_path) == os.path.normcase(row["path"]):
            return
        if os.path.exists(dest_path):
            info_box(self, tr("menu_move"), tr("move_exists"), QMessageBox.Icon.Warning)
            return
        state = self.suspend_for_file_op(track_id)
        try:
            shutil.move(row["path"], dest_path)
        except OSError as error:
            info_box(self, tr("menu_move"), str(error), QMessageBox.Icon.Warning)
            self.restore_after_file_op(track_id, row["path"], state)
            return
        self.db.add_folder(dest_dir)
        self.db.move_track_record(track_id, dest_path)
        self.restore_after_file_op(track_id, dest_path, state)
        self.start_scan(True)
        self.invalidate()

    def remove_track_from_library(self, track_id):
        row = self.db.track(track_id)
        if not row:
            return
        if not confirm(self, tr("menu_remove_lib"), tr("remove_lib_confirm", name=row["name"])):
            return
        if self.current_id() == track_id:
            self.clear_current_player()
        self.db.remove_track_record(track_id, deleted=False)
        self.invalidate()

    def delete_track_file(self, track_id):
        row = self.db.track(track_id)
        if not row:
            return
        if not confirm(self, tr("menu_delete_file"), tr("delete_file_confirm", name=row["name"])):
            return
        was_current = self.current_id() == track_id
        if was_current:
            self.clear_current_player()
        if os.path.exists(row["path"]):
            if not QFile.moveToTrash(row["path"]):
                if not confirm(self, tr("menu_delete_file"), tr("delete_perm_confirm", name=row["name"])):
                    return
                try:
                    os.remove(row["path"])
                except OSError as error:
                    info_box(self, tr("menu_delete_file"), str(error), QMessageBox.Icon.Warning)
                    return
        self.db.remove_track_record(track_id, deleted=True)
        self.invalidate()

    def reset_progress(self, track_id):
        self.db.reset_progress(track_id)
        self.invalidate()

    def show_in_folder(self, path):
        path = os.path.normpath(path)
        if sys.platform == "win32":
            subprocess.Popen(["explorer", "/select,", path])
        else:
            QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(path)))

    def open_settings(self):
        self.in_settings = True
        dialog = SettingsDialog(self)
        accepted = dialog.exec() == dialog.DialogCode.Accepted
        self.in_settings = False
        if accepted:
            self.apply_settings()
        else:
            self.apply_appearance()

    def refresh_icons(self, icons=None):
        if icons is not None:
            self.icons = dict(icons)
        else:
            t = resolve_theme(
                self.db.get("theme"),
                self.db.get("custom_themes") or {},
                self.db.get("theme_overrides") or {},
            )
            self.icons = resolve_icons(
                self.ui_layout,
                self.db.get("icon_pack") or "auto",
                self.db.get("custom_icons") or {},
                t,
            )
        if hasattr(self, "logo_label"):
            self.logo_label.setText(self.ic("logo") if self.ui_layout == "minimal_zen" else (self.ic("logo") + tr("app_title")))
        nav_defs = (("lib", tr("nav_library")), ("rec", tr("nav_recent")), ("search", tr("nav_search")), ("hist", tr("nav_history")))
        for b, (ikey, label) in zip(self.nav_buttons, nav_defs):
            b.setText(self.ic(ikey) if self.ui_layout == "minimal_zen" else (self.ic(ikey) + label))
        for ikey, label, b in getattr(self, "side_action_buttons", []):
            b.setText(self.ic(ikey) if self.ui_layout == "minimal_zen" else (self.ic(ikey) + label))
        self.btn_extra.setText(self.ic("more") + tr("btn_more"))
        self.btn_details.setText(self.ic("details") + tr("btn_details"))
        self.btn_prev.setText(self.ic("prev"))
        self.btn_back.setText(self.ic("back"))
        playing = self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState
        self.btn_play.setText(self.ic("pause") if playing else self.ic("play"))
        self.btn_fwd.setText(self.ic("fwd"))
        self.btn_next.setText(self.ic("next"))
        muted = self.audio.isMuted()
        self.btn_mute.setText(self.ic("mute") if muted else self.ic("vol"))
        self.btn_bookmark.setText(self.ic("bm") + tr("btn_bookmark"))
        self.btn_notes.setText(self.ic("note") + tr("btn_notes"))

    def apply_preview_config(self, cfg=None):
        if cfg is None:
            cfg = {
                "theme": self.db.get("theme"),
                "custom_themes": self.db.get("custom_themes") or {},
                "theme_overrides": self.db.get("theme_overrides") or {},
                "accent_color": self.db.get("accent_color") or "",
                "font_size": self.db.get("font_size"),
                "density": self.db.get("density") or "comfortable",
                "layout_style": self.ui_layout,
                "track_view": self.db.get("track_view") or "auto",
                "icon_pack": self.db.get("icon_pack") or "auto",
                "custom_icons": self.db.get("custom_icons") or {},
            }
        t = resolve_theme(cfg["theme"], cfg.get("custom_themes"), cfg.get("theme_overrides"))
        layout_style = cfg.get("layout_style") or self.ui_layout
        QApplication.instance().setStyleSheet(
            build_style(
                cfg["theme"],
                cfg.get("accent_color") or "",
                cfg.get("font_size", 13),
                cfg.get("density") or "comfortable",
                rtl=is_rtl(),
                layout_style=self.ui_layout,
                theme_dict=t,
            )
        )
        if self.ui_layout not in ("modern_cards", "minimal_zen"):
            self.sidebar.setFixedWidth(int(t.get("sidebar_width", 210)))
        self.details.setFixedWidth(int(t.get("details_width", 380)))
        track_view = cfg.get("track_view") or "auto"
        for table in (self.pages[0].table, self.pages[1].table):
            table.setProperty("theme_key", cfg["theme"])
            table.setProperty("theme_dict", t)
            table.set_layout_style(self.ui_layout, track_view)
        for w in (self.pages[2].tree, self.pages[3].tree, self.bm_tree):
            w.setProperty("theme_key", cfg["theme"])
            w.setProperty("theme_dict", t)
        self.refresh_icons(resolve_icons(layout_style, cfg.get("icon_pack") or "auto", cfg.get("custom_icons") or {}, t))
        self.pages[self.stack.currentIndex()].refresh()

    def apply_appearance(self):
        self.apply_preview_config(None)

    def apply_settings(self):
        if self.db.get("language") != self.ui_lang or (self.db.get("layout_style") or "studio") != self.ui_layout:
            QTimer.singleShot(0, self.language_changed.emit)
            return
        self.apply_appearance()
        self.apply_audio_settings()
        self.refresh_tag_ui()
        self.scan_timer.start(max(10, int(self.db.get("scan_interval"))) * 1000)
        self.invalidate()

    def show_shortcuts(self):
        theme_key = self.db.get("theme")
        t = THEMES.get(theme_key, THEMES["indigo_night"])
        accent = self.db.get("accent_color") or t["accent"]
        rows = [
            ("Space", tr("sc_play")),
            ("\u2190 / Alt+1", tr("sc_back", n=int(self.db.get("seek_step")))),
            ("\u2192 / Alt+2", tr("sc_forward", n=int(self.db.get("seek_step")))),
            ("1", tr("sc_vol_down", n=int(self.db.get("volume_step")))),
            ("2", tr("sc_vol_up", n=int(self.db.get("volume_step")))),
            ("M", tr("sc_mute")),
            ("B", tr("sc_bookmark")),
            ("Alt+B", tr("sc_moments_panel")),
            ("N", tr("sc_notes")),
            ("D", tr("sc_details")),
            ("E", tr("sc_extra")),
            ("PageUp / PageDown", tr("sc_prev_next")),
            ("Esc", tr("sc_escape")),
            ("Ctrl+O / Ctrl+Shift+O", tr("sc_open")),
            ("F5", tr("sc_rescan")),
            ("Ctrl+,", tr("sc_settings")),
        ]
        for d in self.tag_defs:
            rows.append(("Alt+%s" % d["key"].upper(), tr("sc_tag", name=d["name"])))
        html = "<table cellpadding='5'>"
        for keys, text in rows:
            html += "<tr><td><b style='color:%s'>%s</b></td><td>%s</td></tr>" % (accent, keys, text)
        html += "</table><p>%s</p>" % tr("sc_arabic_note")
        info_box(self, tr("side_shortcuts"), html)

    def export_backup(self):
        start = self.db.get("last_dir") or os.path.expanduser("~")
        default = os.path.join(start, "audio-notes-backup-%s.json" % datetime.now().strftime("%Y-%m-%d_%H-%M-%S"))
        path, _ = QFileDialog.getSaveFileName(self, tr("backup_export"), default, "JSON (*.json)")
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as handle:
                json.dump(self.db.export_all(), handle, ensure_ascii=False, indent=1)
        except OSError as error:
            info_box(self, tr("backup_export"), str(error), QMessageBox.Icon.Warning)
            return
        self.db.log("backup_exported", details=path)
        self.invalidate()
        info_box(self, tr("backup_export"), tr("backup_export_done", path=path))

    def import_backup(self):
        start = self.db.get("last_dir") or os.path.expanduser("~")
        path, _ = QFileDialog.getOpenFileName(self, tr("backup_import"), start, "JSON (*.json)")
        if not path:
            return False
        try:
            with open(path, "r", encoding="utf-8") as handle:
                payload = json.load(handle)
            if not isinstance(payload, dict) or "tables" not in payload:
                raise ValueError("invalid")
        except (OSError, ValueError):
            info_box(self, tr("backup_import"), tr("backup_import_bad"), QMessageBox.Icon.Warning)
            return False
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle(tr("backup_import"))
        box.setText(tr("backup_import_mode", date=payload.get("exported_at", "?")))
        merge = box.addButton(tr("backup_merge"), QMessageBox.ButtonRole.AcceptRole)
        replace = box.addButton(tr("backup_replace"), QMessageBox.ButtonRole.DestructiveRole)
        box.addButton(tr("cancel"), QMessageBox.ButtonRole.RejectRole)
        box.exec()
        clicked = box.clickedButton()
        if clicked is merge:
            mode = "merge"
        elif clicked is replace:
            mode = "replace"
            try:
                self.db.auto_backup()
            except OSError:
                pass
        else:
            return False
        try:
            self.db.import_all(payload, mode)
        except (ValueError, KeyError) as error:
            info_box(self, tr("backup_import"), "%s\n%s" % (tr("backup_import_bad"), error), QMessageBox.Icon.Warning)
            return False
        self.db.log("backup_imported", details="%s (%s)" % (path, mode))
        self.load_tag_defs()
        self.start_scan(True)
        self.invalidate()
        info_box(self, tr("backup_import"), tr("backup_import_done"))
        if not self.in_settings:
            self.apply_settings()
        return True

    def is_typing(self):
        widget = QApplication.focusWidget()
        return isinstance(widget, (QLineEdit, QTextEdit, QPlainTextEdit, QAbstractSpinBox))

    def eventFilter(self, obj, event):
        if (
            event.type() == QEvent.Type.KeyPress
            and QApplication.activeWindow() is self
            and QApplication.activePopupWidget() is None
            and QApplication.activeModalWidget() is None
        ):
            if self.handle_key(event):
                return True
        return super().eventFilter(obj, event)

    def handle_key(self, event):
        mods = event.modifiers()
        if mods & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.MetaModifier):
            return False
        alt = bool(mods & Qt.KeyboardModifier.AltModifier)
        key = event.key()
        letter = physical_key(event)
        repeat = event.isAutoRepeat()
        if alt:
            if letter == "1":
                self.seek_by(-1)
                return True
            if letter == "2":
                self.seek_by(1)
                return True
            if letter == "b":
                if not repeat:
                    if self.details.isVisible() and self.tabs.currentIndex() == 0:
                        self.btn_details.setChecked(False)
                    else:
                        self.show_details("bookmarks")
                return True
            if letter in self.tag_by_key:
                if not repeat:
                    self.toggle_tag(letter)
                return True
            return False
        if self.is_typing():
            if key == Qt.Key.Key_Escape:
                QApplication.focusWidget().clearFocus()
                self.setFocus()
                return True
            return False
        if key == Qt.Key.Key_Escape:
            return False
        if key == Qt.Key.Key_Left:
            self.seek_by(-1)
            return True
        if key == Qt.Key.Key_Right:
            self.seek_by(1)
            return True
        if letter == "1":
            self.change_volume(-int(self.db.get("volume_step")))
            return True
        if letter == "2":
            self.change_volume(int(self.db.get("volume_step")))
            return True
        if repeat:
            return key == Qt.Key.Key_Space or letter in ("n", "m", "b", "d", "e")
        if key == Qt.Key.Key_Space:
            self.toggle_play()
            return True
        if letter == "n":
            self.open_notes()
            return True
        if letter == "m":
            self.toggle_mute()
            return True
        if letter == "b":
            self.add_bookmark()
            return True
        if letter == "d":
            self.toggle_details()
            return True
        if letter == "e":
            self.toggle_extra()
            return True
        if key == Qt.Key.Key_PageDown:
            self.next_track(1)
            return True
        if key == Qt.Key.Key_PageUp:
            self.next_track(-1)
            return True
        return False

    def snapshot_state(self):
        return {
            "track_id": self.current_id(),
            "position": self.player.position() if self.current else 0,
            "page": self.stack.currentIndex(),
            "details": self.details.isVisible(),
            "queue": list(self.queue),
        }

    def restore_state(self, state):
        self.queue = state.get("queue", [])
        if state.get("track_id"):
            self.load_track(state["track_id"], position=state.get("position", 0), autoplay=False, ask=False)
        self.show_page(state.get("page", 0))
        if state.get("details"):
            self.show_details()

    def shutdown(self):
        self.commit_note()
        self.save_position()
        self.end_session()
        self.player.stop()
        self.save_timer.stop()
        self.sleep_timer.stop()
        self.scan_timer.stop()
        self.scan_debounce.stop()
        QApplication.instance().removeEventFilter(self)
        if self.scan_worker is not None:
            try:
                self.scan_worker.scan_finished.disconnect(self.on_scan_done)
            except (RuntimeError, TypeError):
                pass
            self.scan_worker.wait(5000)

    def closeEvent(self, event):
        if not self.rebuilding:
            self.shutdown()
            if self.db.get("auto_backup"):
                try:
                    self.db.auto_backup()
                except OSError:
                    pass
        super().closeEvent(event)