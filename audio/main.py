import os
import sys
import shutil
from datetime import datetime
from pathlib import Path

os.environ.setdefault("QT_MEDIA_BACKEND", "ffmpeg")

from PySide6.QtCore import Qt, QUrl, QTimer, QEvent, QFile, QFileSystemWatcher
from PySide6.QtGui import QColor, QAction, QFont
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QStackedWidget,
    QTableWidgetItem, QHeaderView, QPushButton, QLabel, QLineEdit, QSlider,
    QComboBox, QPlainTextEdit, QGroupBox, QCheckBox, QDateEdit, QFileDialog,
    QMessageBox, QInputDialog, QSplitter, QListWidget, QListWidgetItem, QSpinBox,
    QFrame, QMenu, QFormLayout, QButtonGroup
)

from translations import TRANSLATIONS, HISTORY_ACTION_KEYS
from styles import THEMES, build_stylesheet
from database import AUDIO_EXT, DB_PATH, Database, fmt_ms, fingerprint, normalize_action
from components import (
    SeekSlider, DateRange, make_table, AudioTable, NoteHistoryDialog,
    SettingsDialog, ShortcutsDialog
)


class MainWindow(QMainWindow):
    def __init__(self, db):
        super().__init__()
        self.db = db
        self.lang = self.db.get_setting("language", "en")
        self.skip_seconds = int(self.db.get_setting("skip_seconds", "5"))
        self.ask_on_startup = self.db.get_setting("ask_on_startup", "1") == "1"
        self.hidden_history_actions = set(self.db.get_json_setting("hidden_history_actions", []))
        self.playback_mode = self.db.get_setting("playback_mode", "stop")
        self.theme_key = self.db.get_setting("theme_key", "obsidian")
        self.custom_accent = self.db.get_setting("custom_accent", "")
        self.font_size = int(self.db.get_setting("font_size", "10"))
        self.row_density = self.db.get_setting("row_density", "comfortable")

        self.current_id = None
        self.pending_seek = None
        self.autoplay = False
        self.counted = False
        self.seeking = False
        self.active_folder_filter = None
        self.active_folder_mode = "all"
        self.active_tag_filter = None
        self.playlist_ids = []
        self.sleep_remaining_sec = 0
        self.sleep_after_track = False
        self.pending_watch_dirs = set()

        self.player = QMediaPlayer(self)
        self.audio_output = QAudioOutput(self)
        self.player.setAudioOutput(self.audio_output)
        vol = int(self.db.get_setting("volume", "80"))
        self.audio_output.setVolume(vol / 100)

        self.count_timer = QTimer(self)
        self.count_timer.setSingleShot(True)
        self.count_timer.timeout.connect(self.on_counted)

        self.save_timer = QTimer(self)
        self.save_timer.setInterval(3000)
        self.save_timer.timeout.connect(self.on_save_tick)
        self.save_timer.start()

        self.sleep_timer = QTimer(self)
        self.sleep_timer.setInterval(1000)
        self.sleep_timer.timeout.connect(self.on_sleep_tick)

        self.watch_debounce = QTimer(self)
        self.watch_debounce.setSingleShot(True)
        self.watch_debounce.timeout.connect(self.process_watched_changes)

        self.watcher = QFileSystemWatcher(self)
        self.watcher.directoryChanged.connect(self.on_directory_changed)

        self.resize(1380, 840)
        self.build_menu()
        self.build_ui()

        self.player.positionChanged.connect(self.on_position)
        self.player.durationChanged.connect(self.on_duration)
        self.player.playbackStateChanged.connect(self.on_state)
        self.player.mediaStatusChanged.connect(self.on_status)
        self.player.errorOccurred.connect(self.on_error)

        QApplication.instance().installEventFilter(self)
        self.apply_appearance()
        self.apply_language(self.lang, initial=True)
        self.sync_watcher()
        self.refresh_all()
        QTimer.singleShot(250, self.check_startup_resume)
        QTimer.singleShot(700, self.scan_all_saved_folders_quietly)

    def tr_fn(self, key, **kwargs):
        text = TRANSLATIONS.get(self.lang, TRANSLATIONS["en"]).get(key, key)
        if kwargs:
            return text.format(**kwargs)
        return text

    def apply_appearance(self):
        QApplication.instance().setStyleSheet(
            build_stylesheet(self.theme_key, self.custom_accent, self.font_size, is_rtl=(self.lang == "ar"))
        )
        self.lib_table.set_row_density(self.row_density)
        self.recent_table.set_row_density(self.row_density)

    def build_menu(self):
        self.backup_menu = self.menuBar().addMenu("")
        self.export_action = QAction(self)
        self.import_action = QAction(self)
        self.export_action.triggered.connect(self.export_backup)
        self.import_action.triggered.connect(self.import_backup)
        self.backup_menu.addAction(self.export_action)
        self.backup_menu.addAction(self.import_action)

    def build_ui(self):
        outer = QWidget()
        outer_layout = QVBoxLayout(outer)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.setSpacing(0)
        self.setCentralWidget(outer)

        body_splitter = QSplitter(Qt.Horizontal)
        body_splitter.setHandleWidth(1)
        outer_layout.addWidget(body_splitter, 1)

        body_splitter.addWidget(self.build_sidebar())
        body_splitter.addWidget(self.build_workspace())
        body_splitter.addWidget(self.build_inspector_drawer())
        body_splitter.setStretchFactor(0, 0)
        body_splitter.setStretchFactor(1, 1)
        body_splitter.setStretchFactor(2, 0)

        outer_layout.addWidget(self.build_player_bar())

    def build_sidebar(self):
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(235)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(12, 14, 12, 12)
        layout.setSpacing(6)

        brand = QLabel("AudioNotes")
        brand_font = QFont()
        brand_font.setPointSize(13)
        brand_font.setBold(True)
        brand.setFont(brand_font)
        layout.addWidget(brand)
        layout.addSpacing(6)

        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        self.nav_buttons = []
        for idx in range(4):
            btn = QPushButton()
            btn.setObjectName("NavBtn")
            btn.setCheckable(True)
            btn.clicked.connect(lambda checked, i=idx: self.switch_page(i))
            self.nav_group.addButton(btn, idx)
            self.nav_buttons.append(btn)
            layout.addWidget(btn)
        self.nav_buttons[0].setChecked(True)

        layout.addSpacing(10)
        self.lbl_saved_folders = QLabel()
        self.lbl_saved_folders.setObjectName("SectionTitle")
        layout.addWidget(self.lbl_saved_folders)

        self.folder_list = QListWidget()
        self.folder_list.setObjectName("SidebarList")
        self.folder_list.currentItemChanged.connect(self.on_folder_selected)
        layout.addWidget(self.folder_list, 1)

        side_btns = QHBoxLayout()
        side_btns.setSpacing(6)
        self.btn_add_folder_side = QPushButton()
        self.btn_add_folder_side.setObjectName("SubtleBtn")
        self.btn_rescan_folder = QPushButton()
        self.btn_rescan_folder.setObjectName("SubtleBtn")
        self.btn_unsave_folder = QPushButton()
        self.btn_unsave_folder.setObjectName("SubtleBtn")
        self.btn_add_folder_side.clicked.connect(self.add_folder)
        self.btn_rescan_folder.clicked.connect(self.rescan_selected_folder)
        self.btn_unsave_folder.clicked.connect(self.unsave_selected_folder)
        side_btns.addWidget(self.btn_add_folder_side)
        side_btns.addWidget(self.btn_rescan_folder)
        layout.addLayout(side_btns)
        layout.addWidget(self.btn_unsave_folder)

        layout.addSpacing(8)
        self.lbl_tags_filter = QLabel()
        self.lbl_tags_filter.setObjectName("SectionTitle")
        layout.addWidget(self.lbl_tags_filter)

        self.tag_filter_row = QHBoxLayout()
        self.tag_filter_row.setSpacing(6)
        layout.addLayout(self.tag_filter_row)

        layout.addSpacing(10)
        bottom_row = QHBoxLayout()
        bottom_row.setSpacing(6)
        self.btn_settings = QPushButton()
        self.btn_settings.setObjectName("SubtleBtn")
        self.btn_settings.clicked.connect(self.open_settings)
        self.btn_shortcuts = QPushButton()
        self.btn_shortcuts.setObjectName("SubtleBtn")
        self.btn_shortcuts.clicked.connect(self.open_shortcuts)
        bottom_row.addWidget(self.btn_settings)
        bottom_row.addWidget(self.btn_shortcuts)
        layout.addLayout(bottom_row)

        self.btn_lang = QPushButton()
        self.btn_lang.setObjectName("SubtleBtn")
        self.btn_lang.clicked.connect(self.toggle_language)
        layout.addWidget(self.btn_lang)
        return sidebar

    def build_workspace(self):
        workspace = QWidget()
        layout = QVBoxLayout(workspace)
        layout.setContentsMargins(18, 16, 18, 14)
        layout.setSpacing(12)

        self.resume_banner = QFrame()
        self.resume_banner.setObjectName("ResumeBanner")
        rb_layout = QHBoxLayout(self.resume_banner)
        rb_layout.setContentsMargins(14, 10, 14, 10)
        self.resume_banner_label = QLabel()
        self.btn_resume_banner = QPushButton()
        self.btn_resume_banner.setObjectName("PrimaryBtn")
        self.btn_resume_banner.clicked.connect(self.resume_last_from_banner)
        self.btn_dismiss_banner = QPushButton()
        self.btn_dismiss_banner.setObjectName("SubtleBtn")
        self.btn_dismiss_banner.clicked.connect(self.resume_banner.hide)
        rb_layout.addWidget(self.resume_banner_label, 1)
        rb_layout.addWidget(self.btn_resume_banner)
        rb_layout.addWidget(self.btn_dismiss_banner)
        self.resume_banner.hide()
        layout.addWidget(self.resume_banner)

        self.stack = QStackedWidget()
        layout.addWidget(self.stack, 1)

        self.stack.addWidget(self.build_library_page())
        self.stack.addWidget(self.build_recent_page())
        self.stack.addWidget(self.build_search_page())
        self.stack.addWidget(self.build_history_page())
        return workspace

    def build_library_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        header = QHBoxLayout()
        header.setSpacing(10)
        self.filter_edit = QLineEdit()
        self.filter_edit.textChanged.connect(self.refresh_library)

        self.btn_open_play = QPushButton()
        self.btn_open_play.clicked.connect(self.open_and_play_file)

        self.btn_add_menu = QPushButton()
        self.btn_add_menu.setObjectName("PrimaryBtn")
        self.btn_add_menu.clicked.connect(self.open_add_menu)

        self.btn_actions_menu = QPushButton()
        self.btn_actions_menu.clicked.connect(self.open_actions_menu)

        header.addWidget(self.filter_edit, 1)
        header.addWidget(self.btn_open_play)
        header.addWidget(self.btn_add_menu)
        header.addWidget(self.btn_actions_menu)
        layout.addLayout(header)

        self.lib_table = AudioTable(self.tr_fn)
        self.lib_table.cellDoubleClicked.connect(lambda *_: self.play_from_table(self.lib_table))
        self.lib_table.customContextMenuRequested.connect(
            lambda pos: self.show_table_context_menu(self.lib_table, pos)
        )
        layout.addWidget(self.lib_table)
        return page

    def build_recent_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        self.recent_combo = QComboBox()
        self.recent_combo.setMaximumWidth(280)
        self.recent_combo.currentIndexChanged.connect(self.refresh_recent)
        layout.addWidget(self.recent_combo)
        self.recent_table = AudioTable(self.tr_fn)
        self.recent_table.cellDoubleClicked.connect(lambda *_: self.play_from_table(self.recent_table))
        self.recent_table.customContextMenuRequested.connect(
            lambda pos: self.show_table_context_menu(self.recent_table, pos)
        )
        layout.addWidget(self.recent_table)
        return page

    def build_search_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        row = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.returnPressed.connect(self.run_search)
        self.btn_search = QPushButton()
        self.btn_search.setObjectName("PrimaryBtn")
        self.btn_search.clicked.connect(self.run_search)
        row.addWidget(self.search_edit, 1)
        row.addWidget(self.btn_search)
        layout.addLayout(row)

        scope = QHBoxLayout()
        self.scope_names = QCheckBox()
        self.scope_notes = QCheckBox()
        self.scope_marks = QCheckBox()
        for box in (self.scope_names, self.scope_notes, self.scope_marks):
            box.setChecked(True)
            scope.addWidget(box)
        scope.addSpacing(20)
        self.search_dates = DateRange(self.tr_fn)
        scope.addWidget(self.search_dates)
        scope.addStretch()
        layout.addLayout(scope)

        self.search_table = make_table(5, row_height=38)
        self.search_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.search_table.cellDoubleClicked.connect(self.open_search_result)
        layout.addWidget(self.search_table)
        return page

    def build_history_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        row = QHBoxLayout()
        self.history_edit = QLineEdit()
        self.history_edit.textChanged.connect(self.refresh_history)
        self.history_current_only = QCheckBox()
        self.history_current_only.toggled.connect(self.refresh_history)
        self.btn_history_filters = QPushButton()
        self.btn_history_filters.clicked.connect(self.open_history_filter_menu)
        self.btn_refresh_history = QPushButton()
        self.btn_refresh_history.clicked.connect(self.refresh_history)
        row.addWidget(self.history_edit, 1)
        row.addWidget(self.history_current_only)
        row.addWidget(self.btn_history_filters)
        row.addWidget(self.btn_refresh_history)
        layout.addLayout(row)

        sub_row = QHBoxLayout()
        self.history_dates = DateRange(self.tr_fn)
        self.history_dates.check.toggled.connect(self.refresh_history)
        self.history_dates.d_from.dateChanged.connect(self.refresh_history)
        self.history_dates.d_to.dateChanged.connect(self.refresh_history)
        self.history_hint_label = QLabel()
        self.history_hint_label.setObjectName("MutedLabel")
        sub_row.addWidget(self.history_dates)
        sub_row.addStretch()
        sub_row.addWidget(self.history_hint_label)
        layout.addLayout(sub_row)

        self.history_table = make_table(4, row_height=38)
        self.history_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.history_table.cellDoubleClicked.connect(self.open_history_row)
        layout.addWidget(self.history_table)
        return page

    def build_inspector_drawer(self):
        self.drawer = QFrame()
        self.drawer.setObjectName("InspectorDrawer")
        self.drawer.setMinimumWidth(330)
        self.drawer.setMaximumWidth(440)
        layout = QVBoxLayout(self.drawer)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)

        self.drawer_header_label = QLabel()
        h_font = QFont()
        h_font.setPointSize(11)
        h_font.setBold(True)
        self.drawer_header_label.setFont(h_font)
        layout.addWidget(self.drawer_header_label)

        self.options_box = QGroupBox()
        opt_layout = QFormLayout(self.options_box)
        self.end_mode_combo = QComboBox()
        self.end_mode_combo.currentIndexChanged.connect(self.on_end_mode_changed)
        self.sleep_combo = QComboBox()
        self.sleep_combo.currentIndexChanged.connect(self.on_sleep_combo_changed)
        self.inline_skip_spin = QSpinBox()
        self.inline_skip_spin.setRange(1, 300)
        self.inline_skip_spin.setValue(self.skip_seconds)
        self.inline_skip_spin.valueChanged.connect(self.set_skip_seconds)
        self.lbl_end_mode = QLabel()
        self.lbl_sleep = QLabel()
        self.lbl_skip_step = QLabel()
        opt_layout.addRow(self.lbl_end_mode, self.end_mode_combo)
        opt_layout.addRow(self.lbl_sleep, self.sleep_combo)
        opt_layout.addRow(self.lbl_skip_step, self.inline_skip_spin)
        self.options_box.hide()
        layout.addWidget(self.options_box)

        self.note_box = QGroupBox()
        note_layout = QVBoxLayout(self.note_box)
        self.note_edit = QPlainTextEdit()
        self.note_edit.setMinimumHeight(160)
        note_layout.addWidget(self.note_edit)
        note_row = QHBoxLayout()
        self.note_info = QLabel("")
        self.note_info.setObjectName("MutedLabel")
        self.btn_save_note = QPushButton()
        self.btn_save_note.setObjectName("PrimaryBtn")
        self.btn_note_history = QPushButton()
        self.btn_save_note.clicked.connect(self.save_note)
        self.btn_note_history.clicked.connect(self.show_note_history)
        note_row.addWidget(self.note_info, 1)
        note_row.addWidget(self.btn_note_history)
        note_row.addWidget(self.btn_save_note)
        note_layout.addLayout(note_row)
        self.note_box.hide()
        layout.addWidget(self.note_box)

        self.marks_box = QGroupBox()
        marks_layout = QVBoxLayout(self.marks_box)
        mark_buttons = QHBoxLayout()
        self.btn_add_mark = QPushButton()
        self.btn_add_mark.setObjectName("PrimaryBtn")
        self.btn_edit_mark = QPushButton()
        self.btn_del_mark = QPushButton()
        self.btn_del_mark.setObjectName("DangerBtn")
        self.btn_add_mark.clicked.connect(self.add_bookmark)
        self.btn_edit_mark.clicked.connect(self.edit_bookmark)
        self.btn_del_mark.clicked.connect(self.delete_bookmark)
        mark_buttons.addWidget(self.btn_add_mark)
        mark_buttons.addWidget(self.btn_edit_mark)
        mark_buttons.addWidget(self.btn_del_mark)
        marks_layout.addLayout(mark_buttons)
        self.marks_table = make_table(3, row_height=34)
        self.marks_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.marks_table.cellDoubleClicked.connect(self.jump_bookmark)
        marks_layout.addWidget(self.marks_table)
        self.marks_box.hide()
        layout.addWidget(self.marks_box)

        layout.addStretch()
        self.drawer.hide()
        return self.drawer

    def build_player_bar(self):
        bar = QFrame()
        bar.setObjectName("PlayerBar")
        bar.setFixedHeight(94)
        outer = QHBoxLayout(bar)
        outer.setContentsMargins(18, 10, 18, 10)
        outer.setSpacing(18)

        left_box = QVBoxLayout()
        left_box.setSpacing(4)
        self.title_label = QLabel()
        title_font = QFont()
        title_font.setPointSize(11)
        title_font.setBold(True)
        self.title_label.setFont(title_font)
        self.title_label.setMaximumWidth(300)

        self.sleep_status_label = QLabel("")
        self.sleep_status_label.setObjectName("MutedLabel")
        left_box.addWidget(self.title_label)
        left_box.addWidget(self.sleep_status_label)
        left_widget = QWidget()
        left_widget.setLayout(left_box)
        left_widget.setMinimumWidth(220)
        left_widget.setMaximumWidth(300)

        center_box = QVBoxLayout()
        center_box.setSpacing(6)

        transport = QHBoxLayout()
        transport.setSpacing(10)
        self.back_button = QPushButton()
        self.back_button.setObjectName("SubtleBtn")
        self.play_button = QPushButton()
        self.play_button.setObjectName("PlayCircleBtn")
        self.forward_button = QPushButton()
        self.forward_button.setObjectName("SubtleBtn")
        self.back_button.clicked.connect(lambda: self.skip(-self.skip_seconds * 1000))
        self.forward_button.clicked.connect(lambda: self.skip(self.skip_seconds * 1000))
        self.play_button.clicked.connect(self.toggle_play)

        transport.addStretch()
        transport.addWidget(self.back_button)
        transport.addWidget(self.play_button)
        transport.addWidget(self.forward_button)
        transport.addStretch()

        seek_container = QWidget()
        seek_container.setLayoutDirection(Qt.LeftToRight)
        seek_row = QHBoxLayout(seek_container)
        seek_row.setContentsMargins(0, 0, 0, 0)
        seek_row.setSpacing(10)
        self.pos_label = QLabel("00:00")
        self.pos_label.setObjectName("MutedLabel")
        self.seek_slider = SeekSlider(Qt.Horizontal)
        self.seek_slider.setLayoutDirection(Qt.LeftToRight)
        self.seek_slider.setRange(0, 0)
        self.seek_slider.sliderPressed.connect(self.on_seek_pressed)
        self.seek_slider.sliderMoved.connect(self.on_seek_moved)
        self.seek_slider.sliderReleased.connect(self.on_seek_released)
        self.dur_label = QLabel("00:00")
        self.dur_label.setObjectName("MutedLabel")

        seek_row.addWidget(self.pos_label)
        seek_row.addWidget(self.seek_slider, 1)
        seek_row.addWidget(self.dur_label)

        center_box.addLayout(transport)
        center_box.addWidget(seek_container)

        right_box = QVBoxLayout()
        right_box.setSpacing(6)

        top_right = QHBoxLayout()
        top_right.setSpacing(6)
        self.btn_toggle_notes = QPushButton()
        self.btn_toggle_notes.setCheckable(True)
        self.btn_toggle_notes.toggled.connect(self.update_drawer_visibility)

        self.btn_toggle_bookmarks = QPushButton()
        self.btn_toggle_bookmarks.setCheckable(True)
        self.btn_toggle_bookmarks.toggled.connect(self.update_drawer_visibility)

        self.btn_toggle_options = QPushButton()
        self.btn_toggle_options.setCheckable(True)
        self.btn_toggle_options.toggled.connect(self.update_drawer_visibility)

        self.btn_quick_bookmark = QPushButton()
        self.btn_quick_bookmark.clicked.connect(lambda checked=False: self.add_bookmark(quick=True))

        top_right.addWidget(self.btn_toggle_notes)
        top_right.addWidget(self.btn_toggle_bookmarks)
        top_right.addWidget(self.btn_toggle_options)
        top_right.addWidget(self.btn_quick_bookmark)

        bot_right = QHBoxLayout()
        bot_right.setSpacing(8)
        self.speed_combo = QComboBox()
        for speed in (0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0, 2.5):
            self.speed_combo.addItem(f"{speed}x", speed)
        self.speed_combo.setCurrentIndex(2)
        self.speed_combo.currentIndexChanged.connect(
            lambda: self.player.setPlaybackRate(self.speed_combo.currentData())
        )

        self.mute_button = QPushButton()
        self.mute_button.setObjectName("SubtleBtn")
        self.mute_button.setCheckable(True)
        self.mute_button.clicked.connect(self.toggle_mute)

        self.volume_slider = QSlider(Qt.Horizontal)
        self.volume_slider.setLayoutDirection(Qt.LeftToRight)
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setValue(int(self.audio_output.volume() * 100))
        self.volume_slider.setFixedWidth(95)
        self.volume_slider.valueChanged.connect(self.on_volume_changed)

        bot_right.addStretch()
        bot_right.addWidget(self.speed_combo)
        bot_right.addWidget(self.mute_button)
        bot_right.addWidget(self.volume_slider)

        right_box.addLayout(top_right)
        right_box.addLayout(bot_right)

        outer.addWidget(left_widget)
        outer.addLayout(center_box, 1)
        outer.addLayout(right_box)
        return bar

    def update_drawer_visibility(self):
        show_notes = self.btn_toggle_notes.isChecked()
        show_marks = self.btn_toggle_bookmarks.isChecked()
        show_opts = self.btn_toggle_options.isChecked()
        self.note_box.setVisible(show_notes)
        self.marks_box.setVisible(show_marks)
        self.options_box.setVisible(show_opts)
        self.drawer.setVisible(show_notes or show_marks or show_opts)
        if show_notes and not show_marks and not show_opts:
            self.note_edit.setFocus()

    def switch_page(self, index):
        self.stack.setCurrentIndex(index)
        if index == 1:
            self.refresh_recent()
        elif index == 3:
            self.refresh_history()

    def apply_language(self, lang, initial=False):
        self.lang = lang
        self.db.set_setting("language", lang)
        app = QApplication.instance()
        app.setLayoutDirection(Qt.RightToLeft if lang == "ar" else Qt.LeftToRight)
        self.apply_appearance()
        self.retranslate_ui()
        if not initial:
            self.refresh_all()

    def toggle_language(self):
        self.apply_language("ar" if self.lang == "en" else "en")

    def retranslate_ui(self):
        self.setWindowTitle(self.tr_fn("app_title"))
        self.backup_menu.setTitle(self.tr_fn("menu_backup"))
        self.export_action.setText(self.tr_fn("menu_export"))
        self.import_action.setText(self.tr_fn("menu_import"))

        nav_keys = ["nav_library", "nav_recent", "nav_search", "nav_history"]
        for btn, key in zip(self.nav_buttons, nav_keys):
            btn.setText(self.tr_fn(key))

        self.lbl_saved_folders.setText(self.tr_fn("saved_folders"))
        self.btn_add_folder_side.setText(self.tr_fn("btn_add_folder_side"))
        self.btn_rescan_folder.setText(self.tr_fn("btn_rescan_folder"))
        self.btn_unsave_folder.setText(self.tr_fn("btn_unsave_folder"))
        self.lbl_tags_filter.setText(self.tr_fn("tags_filter"))

        self.btn_settings.setText(self.tr_fn("btn_settings"))
        self.btn_shortcuts.setText(self.tr_fn("btn_shortcuts"))
        self.btn_lang.setText(self.tr_fn("btn_lang"))
        self.btn_dismiss_banner.setText(self.tr_fn("btn_dismiss"))

        self.filter_edit.setPlaceholderText(self.tr_fn("filter_placeholder"))
        self.btn_open_play.setText(self.tr_fn("btn_open_play"))
        self.btn_add_menu.setText(self.tr_fn("btn_add_menu"))
        self.btn_actions_menu.setText(self.tr_fn("btn_actions_menu"))

        self.lib_table.retranslate()
        self.recent_table.retranslate()

        curr_recent = self.recent_combo.currentData() or "added"
        self.recent_combo.blockSignals(True)
        self.recent_combo.clear()
        self.recent_combo.addItem(self.tr_fn("recent_added"), "added")
        self.recent_combo.addItem(self.tr_fn("recent_last_played"), "last_played")
        self.recent_combo.addItem(self.tr_fn("recent_most_played"), "most_played")
        self.recent_combo.addItem(self.tr_fn("recent_incomplete"), "incomplete")
        idx = self.recent_combo.findData(curr_recent)
        self.recent_combo.setCurrentIndex(max(0, idx))
        self.recent_combo.blockSignals(False)

        self.search_edit.setPlaceholderText(self.tr_fn("search_placeholder"))
        self.btn_search.setText(self.tr_fn("btn_search"))
        self.scope_names.setText(self.tr_fn("scope_names"))
        self.scope_notes.setText(self.tr_fn("scope_notes"))
        self.scope_marks.setText(self.tr_fn("scope_marks"))
        self.search_dates.retranslate()
        self.search_table.setHorizontalHeaderLabels([
            self.tr_fn("col_type"), self.tr_fn("col_file"), self.tr_fn("col_text"),
            self.tr_fn("col_position"), self.tr_fn("col_date")
        ])

        self.history_edit.setPlaceholderText(self.tr_fn("history_placeholder"))
        self.history_current_only.setText(self.tr_fn("history_current_only"))
        self.btn_history_filters.setText(self.tr_fn("btn_history_filters"))
        self.btn_refresh_history.setText(self.tr_fn("btn_refresh"))
        self.history_dates.retranslate()
        self.history_hint_label.setText(self.tr_fn("history_hint"))
        self.history_table.setHorizontalHeaderLabels([
            self.tr_fn("col_date"), self.tr_fn("col_file"),
            self.tr_fn("col_action"), self.tr_fn("col_details")
        ])

        if self.current_id is None:
            self.title_label.setText(self.tr_fn("no_file"))
            self.note_info.setText("")

        self.update_skip_buttons_text()
        playing = self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState
        self.play_button.setText(self.tr_fn("btn_pause") if playing else self.tr_fn("btn_play"))
        self.mute_button.setText(self.tr_fn("btn_unmute") if self.audio_output.isMuted() else self.tr_fn("btn_mute"))

        self.btn_toggle_notes.setText(self.tr_fn("toggle_notes"))
        self.btn_toggle_bookmarks.setText(self.tr_fn("toggle_bookmarks"))
        self.btn_toggle_options.setText(self.tr_fn("toggle_options"))
        self.btn_quick_bookmark.setText(self.tr_fn("quick_bookmark"))
        self.drawer_header_label.setText(self.tr_fn("drawer_title"))

        self.options_box.setTitle(self.tr_fn("box_options"))
        self.lbl_end_mode.setText(self.tr_fn("lbl_end_mode"))
        self.lbl_sleep.setText(self.tr_fn("lbl_sleep"))
        self.lbl_skip_step.setText(self.tr_fn("lbl_skip_step"))

        self.end_mode_combo.blockSignals(True)
        self.end_mode_combo.clear()
        self.end_mode_combo.addItem(self.tr_fn("mode_stop"), "stop")
        self.end_mode_combo.addItem(self.tr_fn("mode_repeat"), "repeat")
        self.end_mode_combo.addItem(self.tr_fn("mode_next"), "next")
        em_idx = self.end_mode_combo.findData(self.playback_mode)
        self.end_mode_combo.setCurrentIndex(max(0, em_idx))
        self.end_mode_combo.blockSignals(False)

        curr_sleep = self.sleep_combo.currentData()
        self.sleep_combo.blockSignals(True)
        self.sleep_combo.clear()
        self.sleep_combo.addItem(self.tr_fn("sleep_off"), 0)
        for m in (5, 10, 15, 30, 45, 60):
            self.sleep_combo.addItem(self.tr_fn("sleep_mins", m=m), m * 60)
        self.sleep_combo.addItem(self.tr_fn("sleep_end"), -1)
        if curr_sleep is not None:
            s_idx = self.sleep_combo.findData(curr_sleep)
            self.sleep_combo.setCurrentIndex(max(0, s_idx))
        self.sleep_combo.blockSignals(False)

        self.note_box.setTitle(self.tr_fn("box_note"))
        self.note_edit.setPlaceholderText(self.tr_fn("note_placeholder"))
        self.btn_save_note.setText(self.tr_fn("btn_save_note"))
        self.btn_note_history.setText(self.tr_fn("btn_note_history"))

        self.marks_box.setTitle(self.tr_fn("box_bookmarks"))
        self.btn_add_mark.setText(self.tr_fn("btn_add_mark"))
        self.btn_edit_mark.setText(self.tr_fn("btn_edit_mark"))
        self.btn_del_mark.setText(self.tr_fn("btn_del_mark"))
        self.marks_table.setHorizontalHeaderLabels([
            self.tr_fn("col_time"), self.tr_fn("col_comment"), self.tr_fn("col_added")
        ])

        self.refresh_tag_filter_pills()
        self.update_resume_banner()
        self.update_sleep_label()

    def refresh_tag_filter_pills(self):
        while self.tag_filter_row.count():
            item = self.tag_filter_row.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

        btn_all = QPushButton(self.tr_fn("tag_all"))
        btn_all.setCheckable(True)
        btn_all.setChecked(self.active_tag_filter is None)
        btn_all.setObjectName("SubtleBtn")
        btn_all.clicked.connect(lambda: self.set_tag_filter(None))
        self.tag_filter_row.addWidget(btn_all)

        for tag in self.db.list_tags():
            b = QPushButton(tag["code"])
            b.setCheckable(True)
            b.setChecked(self.active_tag_filter == tag["id"])
            b.setToolTip(f"{tag['name']} (Alt+{tag['shortcut']})")
            b.setFixedSize(30, 28)
            if self.active_tag_filter == tag["id"]:
                b.setStyleSheet(
                    f"background-color: {tag['color']}; color: #ffffff; border: 2px solid #ffffff; border-radius: 6px; padding: 0px;"
                )
            else:
                b.setStyleSheet(
                    f"background-color: transparent; color: {tag['color']}; border: 1px solid {tag['color']}; border-radius: 6px; padding: 0px;"
                )
            tid = tag["id"]
            b.clicked.connect(lambda checked, t_id=tid: self.set_tag_filter(t_id))
            self.tag_filter_row.addWidget(b)
        self.tag_filter_row.addStretch()

    def set_tag_filter(self, tag_id):
        self.active_tag_filter = tag_id
        self.refresh_tag_filter_pills()
        self.refresh_library()
        if self.stack.currentIndex() != 0:
            self.nav_buttons[0].setChecked(True)
            self.switch_page(0)

    def open_add_menu(self):
        menu = QMenu(self)
        act_files = menu.addAction(self.tr_fn("btn_add_files"))
        act_folder = menu.addAction(self.tr_fn("btn_add_folder"))
        chosen = menu.exec(self.btn_add_menu.mapToGlobal(self.btn_add_menu.rect().bottomLeft()))
        if chosen == act_files:
            self.add_files()
        elif chosen == act_folder:
            self.add_folder()

    def open_actions_menu(self):
        menu = QMenu(self)
        act_ren = menu.addAction(self.tr_fn("btn_rename"))
        act_mov = menu.addAction(self.tr_fn("btn_move"))
        act_rel = menu.addAction(self.tr_fn("btn_relink"))
        menu.addSeparator()
        act_rem = menu.addAction(self.tr_fn("btn_remove"))
        act_del = menu.addAction(self.tr_fn("btn_delete_disk"))
        chosen = menu.exec(self.btn_actions_menu.mapToGlobal(self.btn_actions_menu.rect().bottomLeft()))
        if chosen == act_ren:
            self.rename_selected()
        elif chosen == act_mov:
            self.move_selected()
        elif chosen == act_rel:
            self.relocate_missing()
        elif chosen == act_rem:
            self.remove_selected()
        elif chosen == act_del:
            self.delete_selected_from_disk()

    def show_table_context_menu(self, table, pos):
        item = table.itemAt(pos)
        if item is None:
            return
        audio_id = table.item(item.row(), 0).data(Qt.UserRole)
        if not audio_id:
            return
        menu = QMenu(self)
        act_play = menu.addAction(self.tr_fn("ctx_play"))
        tags_menu = menu.addMenu(self.tr_fn("ctx_tags"))
        current_tags = {t["id"] for t in self.db.get_audio_tags_map().get(audio_id, [])}
        tag_actions = {}
        for tg in self.db.list_tags():
            ta = tags_menu.addAction(f"[{tg['code']}] {tg['name']}  (Alt+{tg['shortcut']})")
            ta.setCheckable(True)
            ta.setChecked(tg["id"] in current_tags)
            tag_actions[ta] = tg["id"]

        menu.addSeparator()
        act_ren = menu.addAction(self.tr_fn("btn_rename"))
        act_mov = menu.addAction(self.tr_fn("btn_move"))
        menu.addSeparator()
        act_rem = menu.addAction(self.tr_fn("btn_remove"))
        act_del = menu.addAction(self.tr_fn("btn_delete_disk"))

        chosen = menu.exec(table.viewport().mapToGlobal(pos))
        if not chosen:
            return
        if chosen == act_play:
            self.play_from_table(table)
        elif chosen in tag_actions:
            self.toggle_tag_on_audio(audio_id, tag_actions[chosen])
        elif chosen == act_ren:
            self.rename_selected(audio_id)
        elif chosen == act_mov:
            self.move_selected(audio_id)
        elif chosen == act_rem:
            self.remove_selected(audio_id)
        elif chosen == act_del:
            self.delete_selected_from_disk(audio_id)

    def toggle_tag_on_audio(self, audio_id, tag_id):
        added, tag = self.db.toggle_audio_tag(audio_id, tag_id)
        row = self.db.get_audio(audio_id)
        state = self.tr_fn("tag_added") if added else self.tr_fn("tag_removed")
        self.statusBar().showMessage(
            self.tr_fn("msg_tag_toggled", code=tag["code"], state=state, name=row["name"]), 5000
        )
        self.refresh_lists()

    def sync_watcher(self):
        existing = self.watcher.directories()
        if existing:
            self.watcher.removePaths(existing)
        to_watch = []
        for f in self.db.list_saved_folders():
            p = f["path"]
            if os.path.isdir(p):
                to_watch.append(p)
                for root, dirs, _ in os.walk(p):
                    for d in dirs:
                        to_watch.append(os.path.join(root, d))
        if to_watch:
            self.watcher.addPaths(to_watch[:256])

    def on_directory_changed(self, path):
        self.pending_watch_dirs.add(path)
        self.watch_debounce.start(900)

    def process_watched_changes(self):
        dirs = list(self.pending_watch_dirs)
        self.pending_watch_dirs.clear()
        total_new = 0
        for d in dirs:
            total_new += self.scan_dir_for_new_audios(d)
        if total_new > 0:
            self.sync_watcher()
            self.refresh_all()
            self.statusBar().showMessage(self.tr_fn("msg_auto_detected", new=total_new), 7000)

    def scan_dir_for_new_audios(self, folder):
        if not os.path.isdir(folder):
            return 0
        known = self.db.known_paths_set()
        added = 0
        for root, _, files in os.walk(folder):
            for name in files:
                if Path(name).suffix.lower() not in AUDIO_EXT:
                    continue
                full = os.path.abspath(os.path.join(root, name))
                if os.path.normcase(full) in known:
                    continue
                try:
                    _, status = self.db.add_audio(full)
                    if status == "new":
                        added += 1
                    known.add(os.path.normcase(full))
                except OSError:
                    pass
        return added

    def scan_all_saved_folders_quietly(self):
        total_new = 0
        for f in self.db.list_saved_folders():
            total_new += self.scan_dir_for_new_audios(f["path"])
        if total_new > 0:
            self.sync_watcher()
            self.refresh_all()
            self.statusBar().showMessage(self.tr_fn("msg_auto_detected", new=total_new), 7000)

    def update_skip_buttons_text(self):
        self.back_button.setText(f"-{self.skip_seconds}s")
        self.forward_button.setText(f"+{self.skip_seconds}s")

    def set_skip_seconds(self, seconds):
        self.skip_seconds = max(1, int(seconds))
        self.db.set_setting("skip_seconds", str(self.skip_seconds))
        if self.inline_skip_spin.value() != self.skip_seconds:
            self.inline_skip_spin.blockSignals(True)
            self.inline_skip_spin.setValue(self.skip_seconds)
            self.inline_skip_spin.blockSignals(False)
        self.update_skip_buttons_text()

    def on_end_mode_changed(self):
        mode = self.end_mode_combo.currentData()
        if mode:
            self.playback_mode = mode
            self.db.set_setting("playback_mode", mode)

    def on_sleep_combo_changed(self):
        val = self.sleep_combo.currentData()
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
            self.statusBar().showMessage(self.tr_fn("msg_sleep_done"), 8000)
            return
        self.sleep_remaining_sec -= 1
        self.update_sleep_label()

    def update_sleep_label(self):
        if self.sleep_after_track:
            self.sleep_status_label.setText(self.tr_fn("sleep_after_track"))
        elif self.sleep_remaining_sec > 0:
            m, s = divmod(self.sleep_remaining_sec, 60)
            self.sleep_status_label.setText(self.tr_fn("sleep_remaining", t=f"{m:02d}:{s:02d}"))
        else:
            self.sleep_status_label.setText("")

    def update_resume_banner(self):
        last = self.db.get_last_played_audio()
        if not last or not os.path.exists(last["path"]) or last["last_position_ms"] <= 2000:
            self.resume_banner.hide()
            return
        if self.current_id == last["id"]:
            self.resume_banner.hide()
            return
        dur = last["duration_ms"]
        pos = last["last_position_ms"]
        pct = min(100, int(pos * 100 / dur)) if dur > 0 else 0
        pos_s = fmt_ms(pos)
        dur_s = fmt_ms(dur) if dur > 0 else "—"
        self.resume_banner_label.setText(
            self.tr_fn("resume_banner", name=last["name"], pos=pos_s, dur=dur_s, pct=pct)
        )
        self.btn_resume_banner.setText(self.tr_fn("btn_resume_banner", pos=pos_s))
        self.resume_banner.show()

    def resume_last_from_banner(self):
        last = self.db.get_last_played_audio()
        if last:
            self.open_audio(last["id"], start_ms=last["last_position_ms"], play=True)
            self.resume_banner.hide()

    def check_startup_resume(self):
        self.update_resume_banner()
        if not self.ask_on_startup:
            return
        last = self.db.get_last_played_audio()
        if not last or not os.path.exists(last["path"]):
            return
        pos = last["last_position_ms"]
        dur = last["duration_ms"]
        if pos <= 2000:
            return
        if dur > 0 and pos >= dur - 3000:
            return
        pct = min(100, int(pos * 100 / dur)) if dur > 0 else 0
        box = QMessageBox(self)
        box.setWindowTitle(self.tr_fn("resume_dialog_title"))
        box.setText(
            self.tr_fn(
                "resume_dialog_body",
                name=last["name"],
                pos=fmt_ms(pos),
                dur=fmt_ms(dur) if dur > 0 else "—",
                pct=pct,
            )
        )
        btn_play = box.addButton(self.tr_fn("btn_resume_play"), QMessageBox.AcceptRole)
        btn_load = box.addButton(self.tr_fn("btn_resume_load"), QMessageBox.ActionRole)
        box.addButton(self.tr_fn("btn_not_now"), QMessageBox.RejectRole)
        box.exec()
        clicked = box.clickedButton()
        if clicked == btn_play:
            self.open_audio(last["id"], start_ms=pos, play=True)
        elif clicked == btn_load:
            self.open_audio(last["id"], start_ms=pos, play=False)

    def refresh_folders(self):
        current_data = None
        curr_item = self.folder_list.currentItem()
        if curr_item:
            current_data = curr_item.data(Qt.UserRole)

        self.folder_list.blockSignals(True)
        self.folder_list.clear()

        all_count = len(self.db.list_audios("library"))
        prog_count = len(self.db.list_audios("incomplete"))

        it_all = QListWidgetItem(f"{self.tr_fn('folder_all')}  ({all_count})")
        it_all.setData(Qt.UserRole, ("mode", "all"))
        self.folder_list.addItem(it_all)

        it_prog = QListWidgetItem(f"{self.tr_fn('folder_in_progress')}  ({prog_count})")
        it_prog.setData(Qt.UserRole, ("mode", "incomplete"))
        self.folder_list.addItem(it_prog)

        all_audios = self.db.q("SELECT path FROM audios")
        counts = {}
        for r in all_audios:
            d = os.path.normcase(os.path.dirname(r["path"]))
            counts[d] = counts.get(d, 0) + 1

        for folder in self.db.list_saved_folders():
            c = counts.get(os.path.normcase(folder["path"]), 0)
            item = QListWidgetItem(f"📁  {folder['name']}  ({c})")
            item.setToolTip(folder["path"])
            item.setData(Qt.UserRole, ("folder", folder["path"]))
            self.folder_list.addItem(item)

        restored = False
        if current_data:
            for i in range(self.folder_list.count()):
                if self.folder_list.item(i).data(Qt.UserRole) == current_data:
                    self.folder_list.setCurrentRow(i)
                    restored = True
                    break
        if not restored:
            self.folder_list.setCurrentRow(0)
        self.folder_list.blockSignals(False)

    def on_folder_selected(self, current, previous):
        if not current:
            return
        kind, val = current.data(Qt.UserRole)
        if kind == "mode":
            self.active_folder_filter = None
            self.active_folder_mode = val
        else:
            self.active_folder_filter = val
            self.active_folder_mode = "folder"
        if self.stack.currentIndex() != 0:
            self.nav_buttons[0].setChecked(True)
            self.switch_page(0)
        self.refresh_library()

    def rescan_selected_folder(self):
        target = self.active_folder_filter
        if target and os.path.isdir(target):
            new_count = self.scan_dir_for_new_audios(target)
        else:
            new_count = 0
            for f in self.db.list_saved_folders():
                new_count += self.scan_dir_for_new_audios(f["path"])
        self.sync_watcher()
        self.refresh_all()
        self.statusBar().showMessage(self.tr_fn("msg_rescanned", new=new_count), 6000)

    def unsave_selected_folder(self):
        if not self.active_folder_filter:
            return
        self.db.remove_saved_folder(self.active_folder_filter)
        self.active_folder_filter = None
        self.active_folder_mode = "all"
        self.sync_watcher()
        self.refresh_all()

    def refresh_all(self):
        self.refresh_folders()
        self.refresh_library()
        self.refresh_recent()
        self.refresh_history()
        self.load_bookmarks()

    def refresh_lists(self):
        self.refresh_folders()
        self.refresh_library()
        self.refresh_recent()

    def refresh_library(self):
        mode = "incomplete" if self.active_folder_mode == "incomplete" else "library"
        rows = self.db.list_audios(
            mode, self.filter_edit.text().strip(), self.active_folder_filter, self.active_tag_filter
        )
        tags_map = self.db.get_audio_tags_map()
        self.lib_table.populate(rows, tags_map, self.current_id, self.theme_key)

    def refresh_recent(self):
        mode = self.recent_combo.currentData() or "added"
        rows = self.db.list_audios(mode)
        tags_map = self.db.get_audio_tags_map()
        self.recent_table.populate(rows, tags_map, self.current_id, self.theme_key)

    def refresh_history(self):
        t = THEMES.get(self.theme_key, THEMES["obsidian"])
        d_from, d_to = self.history_dates.values()
        audio_id = self.current_id if self.history_current_only.isChecked() else None
        rows = self.db.history(self.history_edit.text().strip(), audio_id, d_from, d_to)
        table = self.history_table
        table.setRowCount(0)
        for row in rows:
            act_key = normalize_action(row["action"])
            if act_key in self.hidden_history_actions:
                continue
            index = table.rowCount()
            table.insertRow(index)
            act_label = self.tr_fn(f"act_{act_key}") if f"act_{act_key}" in TRANSLATIONS["en"] else row["action"]
            date_item = QTableWidgetItem(row["created_at"])
            date_item.setData(Qt.UserRole, row["audio_id"])
            table.setItem(index, 0, date_item)
            table.setItem(index, 1, QTableWidgetItem(row["audio_name"]))
            act_item = QTableWidgetItem(act_label)
            if act_key == "play":
                act_item.setForeground(QColor(t["accent"]))
            elif act_key == "finish":
                act_item.setForeground(QColor(t["success"]))
            elif act_key in ("save_note", "add_bookmark", "tag"):
                act_item.setForeground(QColor(t["warn"]))
            elif act_key in ("remove", "delete_disk", "delete_bookmark"):
                act_item.setForeground(QColor(t["danger"]))
            table.setItem(index, 2, act_item)
            table.setItem(index, 3, QTableWidgetItem(row["details"]))

    def open_history_filter_menu(self):
        menu = QMenu(self)
        show_all = menu.addAction(self.tr_fn("lbl_show_all_actions"))
        hide_all = menu.addAction(self.tr_fn("lbl_hide_all_actions"))
        menu.addSeparator()
        action_boxes = {}
        for key in HISTORY_ACTION_KEYS:
            act = menu.addAction(self.tr_fn(f"act_{key}"))
            act.setCheckable(True)
            act.setChecked(key not in self.hidden_history_actions)
            action_boxes[act] = key

        chosen = menu.exec(self.btn_history_filters.mapToGlobal(self.btn_history_filters.rect().bottomLeft()))
        if not chosen:
            return
        if chosen == show_all:
            self.hidden_history_actions.clear()
        elif chosen == hide_all:
            self.hidden_history_actions = set(HISTORY_ACTION_KEYS)
        elif chosen in action_boxes:
            key = action_boxes[chosen]
            if key in self.hidden_history_actions:
                self.hidden_history_actions.remove(key)
            else:
                self.hidden_history_actions.add(key)
        self.db.set_json_setting("hidden_history_actions", sorted(self.hidden_history_actions))
        self.refresh_history()

    def open_history_row(self, row, column):
        item = self.history_table.item(row, 0)
        if item is None:
            return
        audio_id = item.data(Qt.UserRole)
        if audio_id:
            self.open_audio(audio_id, play=True)

    def play_from_table(self, table):
        audio_id = table.current_id()
        if not audio_id:
            return
        self.playlist_ids = table.all_ids()
        self.open_audio(audio_id)

    def open_and_play_file(self):
        patterns = " ".join(f"*{ext}" for ext in sorted(AUDIO_EXT))
        path, _ = QFileDialog.getOpenFileName(
            self, self.tr_fn("msg_pick_audio_play"), "",
            self.tr_fn("msg_audio_filter", patterns=patterns)
        )
        if not path:
            return
        try:
            audio_id, _ = self.db.add_audio(path)
        except OSError as err:
            QMessageBox.critical(self, self.tr_fn("msg_failed"), str(err))
            return
        self.sync_watcher()
        self.refresh_all()
        self.open_audio(audio_id, play=True)

    def process_paths(self, paths):
        counts = {"new": 0, "relinked": 0, "existing": 0, "error": 0}
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            for path in paths:
                try:
                    _, status = self.db.add_audio(path)
                    counts[status] += 1
                except OSError:
                    counts["error"] += 1
        finally:
            QApplication.restoreOverrideCursor()
        self.sync_watcher()
        self.refresh_all()
        self.statusBar().showMessage(self.tr_fn("msg_added_stats", **counts), 10000)

    def add_files(self):
        patterns = " ".join(f"*{ext}" for ext in sorted(AUDIO_EXT))
        paths, _ = QFileDialog.getOpenFileNames(
            self, self.tr_fn("msg_pick_files"), "",
            self.tr_fn("msg_audio_filter", patterns=patterns)
        )
        if paths:
            self.process_paths(paths)

    def add_folder(self):
        folder = QFileDialog.getExistingDirectory(self, self.tr_fn("msg_pick_folder"))
        if not folder:
            return
        self.db.save_folder(folder)
        paths = []
        for root, _, files in os.walk(folder):
            for name in files:
                if Path(name).suffix.lower() in AUDIO_EXT:
                    paths.append(os.path.join(root, name))
        self.sync_watcher()
        if not paths:
            self.refresh_folders()
            QMessageBox.information(self, self.tr_fn("msg_no_files"), self.tr_fn("msg_no_audio_folder"))
            return
        self.process_paths(paths)

    def release_if_current(self, audio_id):
        if self.current_id != audio_id:
            return None
        position = self.player.position()
        self.save_position()
        self.player.stop()
        self.player.setSource(QUrl())
        self.current_id = None
        return position

    def restore_current(self, audio_id, position):
        if position is not None:
            self.open_audio(audio_id, start_ms=position, play=False)

    def rename_selected(self, audio_id=None):
        audio_id = audio_id or self.lib_table.current_id()
        if not audio_id:
            QMessageBox.information(self, self.tr_fn("msg_notice"), self.tr_fn("msg_select_first"))
            return
        row = self.db.get_audio(audio_id)
        if not os.path.exists(row["path"]):
            QMessageBox.warning(self, self.tr_fn("msg_missing"), self.tr_fn("msg_missing_desc"))
            return
        old = Path(row["path"])
        text, ok = QInputDialog.getText(self, self.tr_fn("msg_rename_title"), self.tr_fn("msg_rename_prompt"), text=old.stem)
        text = text.strip()
        if not ok or not text or text == old.stem:
            return
        if any(char in text for char in '\\/:*?"<>|'):
            QMessageBox.warning(self, self.tr_fn("msg_invalid_name"), self.tr_fn("msg_invalid_chars"))
            return
        target = old.with_name(text + old.suffix)
        if target.exists():
            QMessageBox.warning(self, self.tr_fn("msg_exists"), self.tr_fn("msg_exists_same"))
            return
        position = self.release_if_current(audio_id)
        try:
            os.rename(old, target)
        except OSError as error:
            QMessageBox.critical(self, self.tr_fn("msg_failed"), str(error))
            self.restore_current(audio_id, position)
            return
        self.db.relink(audio_id, str(target), "rename")
        self.restore_current(audio_id, position)
        self.refresh_all()

    def move_selected(self, audio_id=None):
        audio_id = audio_id or self.lib_table.current_id()
        if not audio_id:
            QMessageBox.information(self, self.tr_fn("msg_notice"), self.tr_fn("msg_select_first"))
            return
        row = self.db.get_audio(audio_id)
        if not os.path.exists(row["path"]):
            QMessageBox.warning(self, self.tr_fn("msg_missing"), self.tr_fn("msg_missing_desc"))
            return
        folder = QFileDialog.getExistingDirectory(self, self.tr_fn("msg_move_title"), os.path.dirname(row["path"]))
        if not folder:
            return
        target = os.path.join(folder, os.path.basename(row["path"]))
        if os.path.normcase(target) == os.path.normcase(row["path"]):
            return
        if os.path.exists(target):
            QMessageBox.warning(self, self.tr_fn("msg_exists"), self.tr_fn("msg_exists_target"))
            return
        position = self.release_if_current(audio_id)
        try:
            shutil.move(row["path"], target)
        except OSError as error:
            QMessageBox.critical(self, self.tr_fn("msg_failed"), str(error))
            self.restore_current(audio_id, position)
            return
        self.db.relink(audio_id, target, "move")
        self.sync_watcher()
        self.restore_current(audio_id, position)
        self.refresh_all()

    def remove_selected(self, audio_id=None):
        audio_id = audio_id or self.lib_table.current_id()
        if not audio_id:
            QMessageBox.information(self, self.tr_fn("msg_notice"), self.tr_fn("msg_select_first"))
            return
        row = self.db.get_audio(audio_id)
        answer = QMessageBox.question(self, self.tr_fn("msg_confirm"), self.tr_fn("msg_remove_confirm", name=row["name"]))
        if answer != QMessageBox.Yes:
            return
        self.release_if_current(audio_id)
        self.db.remove_audio(audio_id, "remove")
        self.clear_player_ui()
        self.refresh_all()

    def delete_selected_from_disk(self, audio_id=None):
        audio_id = audio_id or self.lib_table.current_id()
        if not audio_id:
            QMessageBox.information(self, self.tr_fn("msg_notice"), self.tr_fn("msg_select_first"))
            return
        row = self.db.get_audio(audio_id)
        answer = QMessageBox.question(self, self.tr_fn("msg_confirm"), self.tr_fn("msg_delete_disk_confirm", name=row["name"]))
        if answer != QMessageBox.Yes:
            return
        self.release_if_current(audio_id)
        if os.path.exists(row["path"]):
            moved = QFile.moveToTrash(row["path"])
            if not moved:
                perm = QMessageBox.question(self, self.tr_fn("msg_confirm"), self.tr_fn("msg_delete_perm_confirm", name=row["name"]))
                if perm != QMessageBox.Yes:
                    return
                try:
                    os.remove(row["path"])
                except OSError as err:
                    QMessageBox.critical(self, self.tr_fn("msg_failed"), str(err))
                    return
        self.db.remove_audio(audio_id, "delete_disk")
        self.clear_player_ui()
        self.refresh_all()

    def clear_player_ui(self):
        self.title_label.setText(self.tr_fn("no_file"))
        self.note_edit.clear()
        self.note_info.setText("")
        self.pos_label.setText("00:00")
        self.dur_label.setText("00:00")
        self.seek_slider.setRange(0, 0)

    def relocate_missing(self):
        missing = [row for row in self.db.q("SELECT * FROM audios") if not os.path.exists(row["path"])]
        if not missing:
            QMessageBox.information(self, self.tr_fn("msg_all_good"), self.tr_fn("msg_no_missing"))
            return
        folder = QFileDialog.getExistingDirectory(self, self.tr_fn("msg_relocate_folder", n=len(missing)))
        if not folder:
            return
        by_fingerprint = {row["fingerprint"]: row for row in missing}
        sizes = {row["size"] for row in missing}
        found = 0
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            for root, _, files in os.walk(folder):
                for name in files:
                    if Path(name).suffix.lower() not in AUDIO_EXT:
                        continue
                    path = os.path.join(root, name)
                    try:
                        if os.path.getsize(path) not in sizes:
                            continue
                        fp = fingerprint(path)
                    except OSError:
                        continue
                    row = by_fingerprint.get(fp)
                    if row:
                        self.db.relink(row["id"], path, "relink")
                        del by_fingerprint[fp]
                        found += 1
        finally:
            QApplication.restoreOverrideCursor()
        self.sync_watcher()
        self.refresh_all()
        QMessageBox.information(self, self.tr_fn("msg_done"), self.tr_fn("msg_relocated_res", found=found, left=len(by_fingerprint)))

    def open_audio(self, audio_id, start_ms=None, play=True):
        if not audio_id:
            return
        row = self.db.get_audio(audio_id)
        if not row:
            return
        if not os.path.exists(row["path"]):
            QMessageBox.warning(self, self.tr_fn("msg_missing"), self.tr_fn("msg_missing_desc"))
            return
        if self.current_id == audio_id:
            if start_ms is not None:
                self.player.setPosition(start_ms)
            if play:
                self.player.play()
            return
        self.save_position()
        self.current_id = audio_id
        self.counted = False
        self.pending_seek = row["last_position_ms"] if start_ms is None else start_ms
        self.autoplay = play
        self.player.setSource(QUrl.fromLocalFile(row["path"]))
        self.title_label.setText(row["name"])
        self.title_label.setToolTip(row["name"])
        self.note_edit.setPlainText(row["note"] or "")
        self.note_info.setText(
            self.tr_fn("note_last_edit", date=row["note_updated_at"]) if row["note_updated_at"] else self.tr_fn("note_no_saved")
        )
        self.load_bookmarks()
        self.resume_banner.hide()
        if self.history_current_only.isChecked():
            self.refresh_history()
        self.refresh_library()
        self.refresh_recent()

    def toggle_play(self):
        if self.current_id is None:
            selected = self.lib_table.current_id() or self.recent_table.current_id()
            if selected:
                self.open_audio(selected)
            return
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        else:
            self.player.play()

    def toggle_mute(self):
        muted = not self.audio_output.isMuted()
        self.audio_output.setMuted(muted)
        self.mute_button.setChecked(muted)
        self.mute_button.setText(self.tr_fn("btn_unmute") if muted else self.tr_fn("btn_mute"))

    def on_volume_changed(self, value):
        self.audio_output.setVolume(value / 100)
        self.db.set_setting("volume", str(value))
        if value > 0 and self.audio_output.isMuted():
            self.audio_output.setMuted(False)
            self.mute_button.setChecked(False)
            self.mute_button.setText(self.tr_fn("btn_mute"))

    def adjust_volume(self, delta):
        val = max(0, min(100, self.volume_slider.value() + delta))
        self.volume_slider.setValue(val)

    def skip(self, delta):
        if self.current_id is None:
            return
        target = max(0, min(self.player.duration(), self.player.position() + delta))
        self.player.setPosition(target)

    def save_position(self):
        if self.current_id is None:
            return
        if self.player.playbackState() == QMediaPlayer.PlaybackState.StoppedState:
            return
        self.db.set_position(self.current_id, self.player.position())

    def on_save_tick(self):
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.save_position()

    def on_seek_pressed(self):
        self.seeking = True

    def on_seek_moved(self, value):
        self.pos_label.setText(fmt_ms(value))
        if not self.seek_slider.isSliderDown():
            self.player.setPosition(value)

    def on_seek_released(self):
        self.player.setPosition(self.seek_slider.value())
        self.seeking = False

    def on_position(self, position):
        if not self.seeking:
            self.seek_slider.setValue(position)
            self.pos_label.setText(fmt_ms(position))

    def on_duration(self, duration):
        self.seek_slider.setRange(0, duration)
        self.dur_label.setText(fmt_ms(duration))
        if self.current_id and duration > 0:
            row = self.db.get_audio(self.current_id)
            if row and abs(row["duration_ms"] - duration) > 1000:
                self.db.set_duration(self.current_id, duration)

    def on_state(self, state):
        playing = state == QMediaPlayer.PlaybackState.PlayingState
        self.play_button.setText(self.tr_fn("btn_pause") if playing else self.tr_fn("btn_play"))
        if playing:
            if self.current_id:
                self.db.touch_played(self.current_id)
            self.count_timer.start(5000)
        else:
            self.count_timer.stop()
            if state == QMediaPlayer.PlaybackState.PausedState:
                self.save_position()
                self.refresh_lists()

    def on_counted(self):
        if self.current_id is None or self.counted:
            return
        if self.player.playbackState() != QMediaPlayer.PlaybackState.PlayingState:
            return
        self.counted = True
        count = self.db.increment_play(self.current_id)
        self.db.log("play", f"#{count}", self.current_id)
        self.refresh_lists()

    def on_status(self, status):
        statuses = QMediaPlayer.MediaStatus
        if status in (statuses.LoadedMedia, statuses.BufferedMedia) and self.pending_seek is not None:
            position = self.pending_seek
            self.pending_seek = None
            if position > 0:
                self.player.setPosition(position)
            if self.autoplay:
                self.player.play()
        elif status == statuses.EndOfMedia and self.current_id:
            finished_id = self.current_id
            self.db.set_position(finished_id, 0)
            self.db.log("finish", "", finished_id)
            self.counted = False
            self.refresh_lists()

            if self.sleep_after_track:
                self.sleep_after_track = False
                self.sleep_combo.setCurrentIndex(0)
                self.update_sleep_label()
                self.statusBar().showMessage(self.tr_fn("msg_sleep_done"), 8000)
                return

            if self.playback_mode == "repeat":
                self.player.setPosition(0)
                self.player.play()
            elif self.playback_mode == "next":
                next_id = self.find_next_audio(finished_id)
                if next_id:
                    self.open_audio(next_id, start_ms=0, play=True)

    def find_next_audio(self, current_id):
        ids = self.playlist_ids or self.lib_table.all_ids()
        if current_id in ids:
            idx = ids.index(current_id)
            if idx + 1 < len(ids):
                return ids[idx + 1]
        return None

    def on_error(self, error, message):
        if message:
            self.statusBar().showMessage(self.tr_fn("msg_play_error", err=message), 10000)

    def save_note(self):
        if self.current_id is None:
            QMessageBox.information(self, self.tr_fn("msg_notice"), self.tr_fn("msg_open_first"))
            return
        text = self.note_edit.toPlainText()
        row = self.db.get_audio(self.current_id)
        if text == (row["note"] or ""):
            self.statusBar().showMessage(self.tr_fn("msg_no_changes"), 4000)
            return
        stamp = self.db.save_note(self.current_id, text)
        self.note_info.setText(self.tr_fn("note_last_edit", date=stamp))
        self.statusBar().showMessage(self.tr_fn("msg_note_saved"), 4000)

    def show_note_history(self):
        if self.current_id is None:
            return
        revisions = self.db.note_revisions(self.current_id)
        if not revisions:
            QMessageBox.information(self, self.tr_fn("dlg_note_history"), self.tr_fn("msg_no_revs"))
            return
        dialog = NoteHistoryDialog(self, revisions, self.tr_fn)
        if dialog.exec() and dialog.restored is not None:
            self.note_edit.setPlainText(dialog.restored)

    def load_bookmarks(self):
        t = THEMES.get(self.theme_key, THEMES["obsidian"])
        table = self.marks_table
        table.setRowCount(0)
        if self.current_id is None:
            return
        for row in self.db.bookmarks(self.current_id):
            index = table.rowCount()
            table.insertRow(index)
            time_item = QTableWidgetItem(fmt_ms(row["position_ms"]))
            time_item.setForeground(QColor(t["warn"]))
            time_item.setData(Qt.UserRole, row["id"])
            time_item.setData(Qt.UserRole + 1, row["position_ms"])
            table.setItem(index, 0, time_item)
            table.setItem(index, 1, QTableWidgetItem(row["comment"]))
            table.setItem(index, 2, QTableWidgetItem(row["created_at"]))

    def selected_bookmark(self):
        row = self.marks_table.currentRow()
        if row < 0:
            return None, None
        item = self.marks_table.item(row, 0)
        return item.data(Qt.UserRole), item.data(Qt.UserRole + 1)

    def add_bookmark(self, checked=False, quick=False):
        if self.current_id is None:
            QMessageBox.information(self, self.tr_fn("msg_notice"), self.tr_fn("msg_open_first"))
            return
        position = self.player.position()
        time_str = fmt_ms(position)
        comment = ""
        if not quick:
            text, ok = QInputDialog.getText(
                self, self.tr_fn("msg_add_mark_title"), self.tr_fn("msg_add_mark_prompt", time=time_str)
            )
            if not ok:
                return
            comment = text.strip()
        self.db.add_bookmark(self.current_id, position, comment)
        self.load_bookmarks()
        self.statusBar().showMessage(self.tr_fn("msg_bookmark_saved", time=time_str), 5000)

    def edit_bookmark(self):
        bookmark_id, _ = self.selected_bookmark()
        if bookmark_id is None:
            return
        current = self.marks_table.item(self.marks_table.currentRow(), 1).text()
        text, ok = QInputDialog.getText(self, self.tr_fn("msg_edit_mark_title"), self.tr_fn("msg_edit_mark_prompt"), text=current)
        if not ok:
            return
        self.db.update_bookmark(bookmark_id, text.strip())
        self.load_bookmarks()

    def delete_bookmark(self):
        bookmark_id, _ = self.selected_bookmark()
        if bookmark_id is None:
            return
        if QMessageBox.question(self, self.tr_fn("msg_confirm"), self.tr_fn("msg_del_mark_confirm")) != QMessageBox.Yes:
            return
        self.db.delete_bookmark(bookmark_id)
        self.load_bookmarks()

    def jump_bookmark(self, row, column):
        item = self.marks_table.item(row, 0)
        if item is not None and self.current_id is not None:
            self.player.setPosition(item.data(Qt.UserRole + 1))

    def run_search(self):
        text = self.search_edit.text().strip()
        d_from, d_to = self.search_dates.values()
        if not text and not (d_from or d_to):
            QMessageBox.information(self, self.tr_fn("btn_search"), self.tr_fn("msg_search_empty"))
            return
        results = self.db.search(
            text,
            self.scope_names.isChecked(),
            self.scope_notes.isChecked(),
            self.scope_marks.isChecked(),
            d_from,
            d_to,
        )
        table = self.search_table
        table.setRowCount(0)
        for kind_key, audio_id, name, snippet, position, date in results:
            index = table.rowCount()
            table.insertRow(index)
            first = QTableWidgetItem(self.tr_fn(kind_key))
            first.setData(Qt.UserRole, audio_id)
            first.setData(Qt.UserRole + 1, position)
            table.setItem(index, 0, first)
            table.setItem(index, 1, QTableWidgetItem(name))
            table.setItem(index, 2, QTableWidgetItem(snippet))
            table.setItem(index, 3, QTableWidgetItem(fmt_ms(position) if position is not None else "—"))
            table.setItem(index, 4, QTableWidgetItem(date or "—"))
        self.statusBar().showMessage(self.tr_fn("msg_search_count", n=len(results)), 6000)

    def open_search_result(self, row, column):
        item = self.search_table.item(row, 0)
        if item is None:
            return
        self.open_audio(item.data(Qt.UserRole), start_ms=item.data(Qt.UserRole + 1), play=True)

    def open_settings(self):
        dlg = SettingsDialog(
            self, self.tr_fn, self.db, self.lang, self.skip_seconds,
            self.ask_on_startup, self.theme_key, self.custom_accent,
            self.font_size, self.row_density
        )
        if dlg.exec():
            new_lang = dlg.lang_combo.currentData()
            self.set_skip_seconds(dlg.skip_spin.value())
            self.ask_on_startup = dlg.ask_resume_chk.isChecked()
            self.db.set_setting("ask_on_startup", "1" if self.ask_on_startup else "0")

            self.theme_key = dlg.theme_combo.currentData()
            self.custom_accent = dlg.custom_accent
            self.font_size = dlg.font_spin.value()
            self.row_density = dlg.density_combo.currentData()
            self.db.set_setting("theme_key", self.theme_key)
            self.db.set_setting("custom_accent", self.custom_accent)
            self.db.set_setting("font_size", str(self.font_size))
            self.db.set_setting("row_density", self.row_density)

            if new_lang != self.lang:
                self.apply_language(new_lang)
            else:
                self.apply_appearance()
                self.refresh_all()
        else:
            self.refresh_tag_filter_pills()
            self.refresh_lists()

    def open_shortcuts(self):
        dlg = ShortcutsDialog(self, self.tr_fn, self.skip_seconds, self.db.list_tags())
        dlg.exec()

    def export_backup(self):
        default = f"audio_notes_backup_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}.json"
        path, _ = QFileDialog.getSaveFileName(self, self.tr_fn("msg_export_title"), default, "JSON (*.json)")
        if not path:
            return
        try:
            stats = self.db.export_all(path)
        except Exception as error:
            QMessageBox.critical(self, self.tr_fn("msg_export_fail"), str(error))
            return
        self.refresh_history()
        QMessageBox.information(self, self.tr_fn("msg_export_done"), self.tr_fn("msg_export_stats", **stats))

    def import_backup(self):
        path, _ = QFileDialog.getOpenFileName(self, self.tr_fn("msg_import_title"), "", "JSON (*.json)")
        if not path:
            return
        try:
            stats = self.db.import_all(path)
        except ValueError:
            QMessageBox.critical(self, self.tr_fn("msg_import_fail"), self.tr_fn("msg_invalid_backup"))
            return
        except Exception as error:
            QMessageBox.critical(self, self.tr_fn("msg_import_fail"), str(error))
            return
        self.sync_watcher()
        self.refresh_all()
        QMessageBox.information(self, self.tr_fn("msg_import_done"), self.tr_fn("msg_import_stats", **stats))

    def target_audio_for_shortcut(self):
        idx = self.stack.currentIndex()
        if idx == 0 and self.lib_table.hasFocus() and self.lib_table.current_id():
            return self.lib_table.current_id()
        if idx == 1 and self.recent_table.hasFocus() and self.recent_table.current_id():
            return self.recent_table.current_id()
        if self.current_id:
            return self.current_id
        if idx == 0:
            return self.lib_table.current_id()
        if idx == 1:
            return self.recent_table.current_id()
        return None

    def eventFilter(self, obj, event):
        if event.type() == QEvent.KeyPress and self.isActiveWindow() and QApplication.activeModalWidget() is None:
            focus = QApplication.focusWidget()
            is_text_input = isinstance(focus, (QLineEdit, QPlainTextEdit, QSpinBox, QDateEdit))
            if is_text_input:
                if event.key() == Qt.Key_Escape:
                    focus.clearFocus()
                    self.setFocus()
                    return True
                if event.key() == Qt.Key_S and (event.modifiers() & Qt.ControlModifier) and focus == self.note_edit:
                    self.save_note()
                    return True
                return super().eventFilter(obj, event)

            mods = event.modifiers() & ~Qt.KeypadModifier
            key = event.key()
            text = event.text().lower() if event.text() else ""
            vk = event.nativeVirtualKey()

            if key == Qt.Key_Space and mods == Qt.NoModifier:
                if not isinstance(focus, QCheckBox):
                    self.toggle_play()
                    return True

            if key == Qt.Key_Left and mods == Qt.NoModifier:
                self.skip(-self.skip_seconds * 1000)
                return True
            if key == Qt.Key_Right and mods == Qt.NoModifier:
                self.skip(self.skip_seconds * 1000)
                return True

            if key == Qt.Key_1 or text in ("1", "١") or vk == 0x31:
                if mods == Qt.AltModifier:
                    self.skip(-self.skip_seconds * 1000)
                    return True
                if mods == Qt.NoModifier:
                    self.adjust_volume(-5)
                    return True

            if key == Qt.Key_2 or text in ("2", "٢") or vk == 0x32:
                if mods == Qt.AltModifier:
                    self.skip(self.skip_seconds * 1000)
                    return True
                if mods == Qt.NoModifier:
                    self.adjust_volume(5)
                    return True

            if mods == Qt.AltModifier:
                if key == Qt.Key_B or text == "لا" or vk == 0x42:
                    self.btn_toggle_bookmarks.toggle()
                    return True

                pressed_letter = None
                if Qt.Key_A <= key <= Qt.Key_Z:
                    pressed_letter = chr(key)
                elif 0x41 <= vk <= 0x5A:
                    pressed_letter = chr(vk)
                if pressed_letter:
                    for tg in self.db.list_tags():
                        if tg["shortcut"].upper() == pressed_letter:
                            aid = self.target_audio_for_shortcut()
                            if aid:
                                self.toggle_tag_on_audio(aid, tg["id"])
                            else:
                                QMessageBox.information(self, self.tr_fn("msg_notice"), self.tr_fn("msg_select_first"))
                            return True

            if mods == Qt.NoModifier:
                if key == Qt.Key_N or text == "ى" or vk == 0x4E:
                    self.btn_toggle_notes.toggle()
                    return True
                if key == Qt.Key_M or text == "ة" or vk == 0x4D:
                    self.toggle_mute()
                    return True
                if key == Qt.Key_B or text == "لا" or vk == 0x42:
                    self.add_bookmark(quick=True)
                    return True

        return super().eventFilter(obj, event)

    def closeEvent(self, event):
        self.save_position()
        self.player.stop()
        super().closeEvent(event)


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    db = Database(DB_PATH)
    window = MainWindow(db)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
