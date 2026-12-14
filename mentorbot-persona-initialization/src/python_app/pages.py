import os

from PySide6.QtCore import QPoint, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QDesktopServices
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from database import HISTORY_TYPES, path_under
from i18n import tr
from widgets import (
    ID_ROLE,
    THEMES,
    USER,
    DateRangeBar,
    FilterPopup,
    TrackTable,
    badge_icon,
    fmt_time,
    resolve_theme,
    theme_history_colors,
)

PATH_ROLE = USER + 1
FOLDER_ID_ROLE = USER + 5
DETAILS_ROLE = USER + 3


def one_line(text, limit=160):
    flat = " ".join((text or "").split())
    return flat if len(flat) <= limit else flat[: limit - 1] + "\u2026"


def page_layout(widget):
    layout = QVBoxLayout(widget)
    layout.setContentsMargins(18, 16, 18, 10)
    layout.setSpacing(10)
    return layout


class LibraryPage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.selected_path = ""
        self.rows = []
        root = page_layout(self)

        head = QHBoxLayout()
        title = QLabel(tr("nav_library"))
        title.setObjectName("PageTitle")
        head.addWidget(title)
        head.addStretch(1)
        self.filter_edit = QLineEdit()
        self.filter_edit.setPlaceholderText(tr("lib_filter_placeholder"))
        self.filter_edit.setClearButtonEnabled(True)
        self.filter_edit.setMinimumWidth(280)
        self.filter_edit.textChanged.connect(self.show_tracks)
        head.addWidget(self.filter_edit)
        root.addLayout(head)

        self.empty_card = QFrame()
        self.empty_card.setObjectName("Card")
        empty_layout = QVBoxLayout(self.empty_card)
        empty_layout.setContentsMargins(30, 30, 30, 30)
        empty_title = QLabel(tr("lib_empty_title"))
        empty_title.setObjectName("PageTitle")
        empty_text = QLabel(tr("lib_empty_text"))
        empty_text.setWordWrap(True)
        empty_text.setObjectName("Muted")
        empty_button = QPushButton(tr("lib_add_folder"))
        empty_button.setObjectName("Primary")
        empty_button.clicked.connect(self.win.add_folder_dialog)
        empty_layout.addWidget(empty_title)
        empty_layout.addWidget(empty_text)
        empty_layout.addSpacing(8)
        empty_layout.addWidget(empty_button, 0, Qt.AlignmentFlag.AlignLeft)
        empty_layout.addStretch(1)
        root.addWidget(self.empty_card)

        self.splitter = QSplitter()
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setIndentation(18)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self.tree_menu)
        self.tree.currentItemChanged.connect(self.on_select)
        left_layout.addWidget(self.tree, 1)
        buttons = QHBoxLayout()
        add_button = QPushButton("\u2795  " + tr("lib_add_folder"))
        add_button.setObjectName("Primary")
        add_button.clicked.connect(self.win.add_folder_dialog)
        rescan_button = QPushButton("\U0001F504  " + tr("lib_rescan"))
        rescan_button.clicked.connect(lambda: self.win.start_scan(True))
        buttons.addWidget(add_button)
        buttons.addWidget(rescan_button)
        left_layout.addLayout(buttons)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        self.crumb = QLabel("")
        self.crumb.setObjectName("Muted")
        self.table = TrackTable()
        self.table.play_requested.connect(self.on_play)
        self.table.menu_requested.connect(self.win.show_track_menu)
        right_layout.addWidget(self.crumb)
        right_layout.addWidget(self.table, 1)

        self.splitter.addWidget(left)
        self.splitter.addWidget(right)
        self.splitter.setStretchFactor(0, 0)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setSizes([280, 900])
        root.addWidget(self.splitter, 1)

    def on_play(self, track_id):
        self.win.play_ids(track_id, self.table.visible_ids())

    def _expanded(self):
        expanded = set()
        it = self.tree.invisibleRootItem()
        stack = [it.child(i) for i in range(it.childCount())]
        while stack:
            item = stack.pop()
            if item.isExpanded():
                expanded.add(item.data(0, PATH_ROLE))
            stack.extend(item.child(i) for i in range(item.childCount()))
        return expanded

    def _make_item(self, label, count, path, folder_id=None):
        item = QTreeWidgetItem(["%s  (%d)" % (label, count)])
        item.setData(0, PATH_ROLE, path)
        item.setData(0, FOLDER_ID_ROLE, folder_id)
        item.setToolTip(0, path)
        return item

    def _fill(self, parent, node, parent_path):
        for name in sorted(node["children"], key=str.lower):
            child = node["children"][name]
            path = os.path.join(parent_path, name)
            item = self._make_item("\U0001F4C2 " + name, child["count"], path)
            parent.addChild(item)
            self._fill(item, child, path)

    def refresh(self):
        db = self.win.db
        folders = db.folders()
        self.rows = db.library_tracks()
        has = bool(folders)
        self.empty_card.setVisible(not has)
        self.splitter.setVisible(has)
        self.filter_edit.setVisible(has)
        if not has:
            return
        expanded = self._expanded()
        wanted = self.selected_path
        self.tree.blockSignals(True)
        self.tree.clear()
        all_item = self._make_item("\U0001F3B5 " + tr("lib_all"), len(self.rows), "")
        self.tree.addTopLevelItem(all_item)
        for f in folders:
            root_path = f["path"]
            node = {"count": 0, "children": {}}
            for t in self.rows:
                if not path_under(t["path"], root_path):
                    continue
                node["count"] += 1
                rel = os.path.relpath(os.path.dirname(t["path"]), root_path)
                cursor = node
                if rel != ".":
                    for part in rel.split(os.sep):
                        cursor = cursor["children"].setdefault(part, {"count": 0, "children": {}})
                        cursor["count"] += 1
            label = "\U0001F4C1 " + (os.path.basename(root_path) or root_path)
            if not os.path.isdir(root_path):
                label += "  \u26A0 " + tr("lib_folder_missing")
            item = self._make_item(label, node["count"], root_path, f["id"])
            self.tree.addTopLevelItem(item)
            self._fill(item, node, root_path)
        self.tree.expandItem(all_item)
        for i in range(1, self.tree.topLevelItemCount()):
            self.tree.topLevelItem(i).setExpanded(True)
        stack = []
        for i in range(self.tree.topLevelItemCount()):
            stack.append(self.tree.topLevelItem(i))
        target = all_item
        while stack:
            item = stack.pop()
            path = item.data(0, PATH_ROLE)
            if path in expanded:
                item.setExpanded(True)
            if path == wanted and wanted:
                target = item
            stack.extend(item.child(i) for i in range(item.childCount()))
        self.tree.setCurrentItem(target)
        self.tree.blockSignals(False)
        self.selected_path = target.data(0, PATH_ROLE) or ""
        self.show_tracks()

    def on_select(self, current, previous):
        if current is None:
            return
        self.selected_path = current.data(0, PATH_ROLE) or ""
        self.show_tracks()

    def show_tracks(self, *_):
        text = self.filter_edit.text().strip().casefold()
        selected_dir = os.path.normcase(os.path.normpath(self.selected_path)) if self.selected_path else ""
        rows = []
        for r in self.rows:
            if selected_dir:
                track_dir = os.path.normcase(os.path.normpath(os.path.dirname(r["path"])))
                if track_dir != selected_dir:
                    continue
            if text:
                hay = " ".join([r["name"], r["title"] or "", r["artist"] or ""]).casefold()
                if text not in hay:
                    continue
            rows.append(r)
        self.crumb.setText(
            "%s   \u2022   %s" % (self.selected_path or tr("lib_all"), tr("lib_count", n=len(rows)))
        )
        db = self.win.db
        self.table.set_tracks(
            rows,
            self.win.tag_defs,
            db.tag_map(),
            self.win.current_id(),
            playing_prefix=db.get("playing_prefix") or "\u25B6  ",
        )

    def tree_menu(self, pos):
        item = self.tree.itemAt(pos)
        if item is None:
            return
        path = item.data(0, PATH_ROLE)
        folder_id = item.data(0, FOLDER_ID_ROLE)
        menu = QMenu(self)
        if path:
            menu.addAction(tr("lib_open_explorer"), lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(path)))
        if folder_id:
            menu.addAction(tr("lib_remove_folder"), lambda: self.win.remove_folder(folder_id))
        if not menu.isEmpty():
            menu.exec(self.tree.viewport().mapToGlobal(pos))


class RecentPage(QWidget):
    MODES = ["played", "most", "newest", "unfinished", "unplayed"]

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.continue_id = None
        self.continue_pos = 0
        root = page_layout(self)
        title = QLabel(tr("nav_recent"))
        title.setObjectName("PageTitle")
        root.addWidget(title)

        self.card = QFrame()
        self.card.setObjectName("ContinueCard")
        card_layout = QHBoxLayout(self.card)
        card_layout.setContentsMargins(16, 12, 16, 12)
        self.card_label = QLabel()
        self.card_label.setWordWrap(True)
        self.card_label.setTextFormat(Qt.TextFormat.RichText)
        self.card_button = QPushButton()
        self.card_button.setObjectName("Primary")
        self.card_button.clicked.connect(self.resume)
        card_layout.addWidget(self.card_label, 1)
        card_layout.addWidget(self.card_button)
        root.addWidget(self.card)

        modes = QHBoxLayout()
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        for mode in self.MODES:
            button = QPushButton(tr("recent_" + mode))
            button.setCheckable(True)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            button.clicked.connect(lambda _=False, m=mode: self.set_mode(m))
            self.group.addButton(button)
            modes.addWidget(button)
            if mode == self.win.db.get("recent_mode"):
                button.setChecked(True)
        if self.group.checkedButton() is None:
            self.group.buttons()[0].setChecked(True)
        modes.addStretch(1)
        root.addLayout(modes)

        self.table = TrackTable()
        self.table.play_requested.connect(self.on_play)
        self.table.menu_requested.connect(self.win.show_track_menu)
        root.addWidget(self.table, 1)

    def mode(self):
        value = self.win.db.get("recent_mode")
        return value if value in self.MODES else "played"

    def set_mode(self, mode):
        self.win.db.set("recent_mode", mode)
        self.refresh()

    def on_play(self, track_id):
        self.win.play_ids(track_id, self.table.visible_ids())

    def resume(self):
        if self.continue_id:
            self.win.load_track(self.continue_id, position=self.continue_pos, ask=False)

    def refresh(self):
        db = self.win.db
        row = db.unfinished_latest()
        if row:
            self.continue_id = row["id"]
            self.continue_pos = row["last_position_ms"]
            self.card_label.setText(
                tr(
                    "continue_card",
                    name=row["name"],
                    pos=fmt_time(row["last_position_ms"]),
                    total=fmt_time(row["duration_ms"]),
                    when=row["last_played_at"] or "",
                )
            )
            self.card_button.setText(tr("continue_button", pos=fmt_time(row["last_position_ms"])))
            self.card.show()
        else:
            self.continue_id = None
            self.card.hide()
        mode = self.mode()
        rows = db.recent_tracks(mode)
        self.table.set_tracks(
            rows,
            self.win.tag_defs,
            db.tag_map(),
            self.win.current_id(),
            keep_order=True,
            playing_prefix=db.get("playing_prefix") or "\u25B6  ",
        )


class SearchPage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.results = []
        root = page_layout(self)
        title = QLabel(tr("nav_search"))
        title.setObjectName("PageTitle")
        root.addWidget(title)

        self.query = QLineEdit()
        self.query.setPlaceholderText(tr("search_placeholder"))
        self.query.setClearButtonEnabled(True)
        root.addWidget(self.query)

        scopes = QHBoxLayout()
        scopes.addWidget(QLabel(tr("search_in")))
        self.scope_boxes = {}
        for key in ("names", "notes", "bookmarks", "history"):
            box = QCheckBox(tr("scope_" + key))
            box.setChecked(True)
            box.toggled.connect(self.schedule)
            scopes.addWidget(box)
            self.scope_boxes[key] = box
        scopes.addSpacing(16)
        scopes.addWidget(QLabel(tr("search_tag")))
        self.tag_combo = QComboBox()
        self.tag_combo.currentIndexChanged.connect(self.schedule)
        scopes.addWidget(self.tag_combo)
        scopes.addStretch(1)
        root.addLayout(scopes)

        self.dates = DateRangeBar()
        self.dates.changed.connect(self.schedule)
        root.addWidget(self.dates)

        self.status = QLabel(tr("search_hint"))
        self.status.setObjectName("Muted")
        root.addWidget(self.status)

        self.tree = QTreeWidget()
        self.tree.setRootIsDecorated(False)
        self.tree.setAlternatingRowColors(True)
        self.tree.setHeaderLabels([tr("col_type"), tr("col_audio"), tr("col_match"), tr("col_date"), tr("col_time")])
        self.tree.setColumnWidth(0, 130)
        self.tree.setColumnWidth(1, 240)
        self.tree.setColumnWidth(2, 460)
        self.tree.setColumnWidth(3, 150)
        self.tree.itemActivated.connect(self.on_activate)
        root.addWidget(self.tree, 1)

        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(300)
        self.timer.timeout.connect(self.run)
        self.query.textChanged.connect(self.schedule)
        self.query.returnPressed.connect(self.run)

    def schedule(self, *_):
        self.timer.start()

    def refresh(self):
        current = self.tag_combo.currentData()
        self.tag_combo.blockSignals(True)
        self.tag_combo.clear()
        self.tag_combo.addItem(tr("search_any_tag"), None)
        for d in self.win.tag_defs:
            self.tag_combo.addItem(badge_icon(d["letter"], d["color"], 16), d["name"], d["key"])
        index = self.tag_combo.findData(current)
        self.tag_combo.setCurrentIndex(index if index >= 0 else 0)
        self.tag_combo.blockSignals(False)
        self.run()

    def run(self):
        text = self.query.text().strip()
        date_from, date_to = self.dates.values()
        tag_key = self.tag_combo.currentData()
        self.tree.clear()
        if not text and not date_from and not tag_key:
            self.status.setText(tr("search_hint"))
            return
        theme_key = self.win.db.get("theme")
        is_light = THEMES.get(theme_key, THEMES["indigo_night"])["is_light"]
        kind_colors = (
            {"audio": "#0284c7", "note": "#1d4ed8", "bookmark": "#c2410c", "history": "#6d28d9"}
            if is_light
            else {"audio": "#38bdf8", "note": "#60a5fa", "bookmark": "#f97316", "history": "#a78bfa"}
        )
        scopes = [k for k, b in self.scope_boxes.items() if b.isChecked()]
        results = self.win.db.search(text, scopes, date_from, date_to, tag_key)
        self.results = results
        for r in results:
            kind = r["kind"]
            label = tr("kind_" + kind)
            if kind == "history" and r["extra"]:
                label = "%s: %s" % (label, tr("ev_" + r["extra"]))
            position = fmt_time(r["position_ms"]) if r["position_ms"] is not None else ""
            item = QTreeWidgetItem([label, r["track_name"] or "", one_line(r["text"]), r["ts"] or "", position])
            item.setData(0, ID_ROLE, r["track_id"])
            item.setData(0, USER + 1, kind)
            item.setData(0, USER + 2, r["position_ms"])
            color = kind_colors.get(kind)
            if color:
                item.setForeground(0, QColor(color))
            self.tree.addTopLevelItem(item)
        self.status.setText(tr("search_count", n=len(results)))

    def on_activate(self, item, column):
        track_id = item.data(0, ID_ROLE)
        if not track_id:
            return
        kind = item.data(0, USER + 1)
        position = item.data(0, USER + 2)
        if kind == "bookmark" and position is not None:
            self.win.open_track_at(int(track_id), int(position))
        elif kind == "note":
            self.win.open_track_at(int(track_id), None, "notes")
        else:
            self.win.open_track_at(int(track_id), None)


class HistoryPage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.popup = None
        root = page_layout(self)
        head = QHBoxLayout()
        title = QLabel(tr("nav_history"))
        title.setObjectName("PageTitle")
        head.addWidget(title)
        head.addStretch(1)
        self.search = QLineEdit()
        self.search.setPlaceholderText(tr("history_search"))
        self.search.setClearButtonEnabled(True)
        self.search.setMinimumWidth(260)
        self.search.textChanged.connect(self.refresh)
        head.addWidget(self.search)
        self.filter_button = QToolButton()
        self.filter_button.setText("\U0001F441  " + tr("history_filters"))
        self.filter_button.clicked.connect(self.show_filters)
        head.addWidget(self.filter_button)
        root.addLayout(head)

        self.dates = DateRangeBar()
        self.dates.changed.connect(self.refresh)
        root.addWidget(self.dates)

        self.status = QLabel("")
        self.status.setObjectName("Muted")
        root.addWidget(self.status)

        self.tree = QTreeWidget()
        self.tree.setRootIsDecorated(False)
        self.tree.setAlternatingRowColors(True)
        self.tree.setUniformRowHeights(True)
        self.tree.setHeaderLabels([tr("col_when"), tr("col_event"), tr("col_audio"), tr("col_details")])
        self.tree.setColumnWidth(0, 160)
        self.tree.setColumnWidth(1, 170)
        self.tree.setColumnWidth(2, 260)
        self.tree.itemActivated.connect(self.on_activate)
        self.tree.currentItemChanged.connect(self.on_selection_changed)
        root.addWidget(self.tree, 1)

        details_card = QFrame()
        details_card.setObjectName("Card")
        dc_layout = QVBoxLayout(details_card)
        dc_layout.setContentsMargins(12, 10, 12, 10)
        dc_layout.setSpacing(6)
        dc_head = QHBoxLayout()
        self.details_title = QLabel(tr("history_details_title"))
        self.details_title.setObjectName("Muted")
        self.more_btn = QPushButton("\U0001F50D  " + tr("history_more_details"))
        self.more_btn.setEnabled(False)
        self.more_btn.clicked.connect(self.open_details_dialog)
        dc_head.addWidget(self.details_title, 1)
        dc_head.addWidget(self.more_btn)
        dc_layout.addLayout(dc_head)
        self.details_preview = QPlainTextEdit()
        self.details_preview.setReadOnly(True)
        self.details_preview.setMaximumHeight(95)
        self.details_preview.setPlaceholderText(tr("history_no_selection"))
        dc_layout.addWidget(self.details_preview)
        root.addWidget(details_card)

    def labels(self):
        return {key: tr("ev_" + key) for key in HISTORY_TYPES}

    def show_filters(self):
        hidden = set(self.win.db.get("hidden_history_types") or [])
        colors = theme_history_colors(
            self.win.db.get("theme"),
            self.win.db.get("custom_themes"),
            self.win.db.get("theme_overrides"),
        )
        popup = FilterPopup(self, HISTORY_TYPES, hidden, self.labels(), colors)
        popup.toggled.connect(self.on_filter_toggled)
        popup.adjustSize()
        popup.move(self.filter_button.mapToGlobal(QPoint(0, self.filter_button.height() + 4)))
        popup.show()
        self.popup = popup

    def on_filter_toggled(self, key, visible):
        hidden = set(self.win.db.get("hidden_history_types") or [])
        if visible:
            hidden.discard(key)
        else:
            hidden.add(key)
        self.win.db.set("hidden_history_types", sorted(hidden))
        self.refresh()

    def refresh(self, *_):
        db = self.win.db
        hidden = list(db.get("hidden_history_types") or [])
        date_from, date_to = self.dates.values()
        rows = db.history(hidden, self.search.text().strip(), date_from, date_to)
        theme_key = db.get("theme")
        colors = theme_history_colors(
            theme_key,
            db.get("custom_themes"),
            db.get("theme_overrides"),
        )
        fallback = resolve_theme(
            theme_key,
            db.get("custom_themes"),
            db.get("theme_overrides"),
        )["text"]
        self.tree.clear()
        for r in rows:
            raw_details = r["details"] or ""
            first_line = raw_details.splitlines()[0] if raw_details else ""
            if r["position_ms"] is not None and not raw_details:
                first_line = "\u23F1 %s" % fmt_time(r["position_ms"])
                raw_details = first_line
            elif r["position_ms"] is not None and raw_details:
                first_line = "\u23F1 %s   %s" % (fmt_time(r["position_ms"]), first_line)
            item = QTreeWidgetItem([r["ts"], tr("ev_" + r["type"]), r["display_name"] or "", one_line(first_line, 220)])
            item.setData(0, ID_ROLE, r["track_id"])
            item.setData(0, USER + 1, r["type"])
            item.setData(0, USER + 2, r["position_ms"])
            item.setData(0, DETAILS_ROLE, raw_details)
            item.setForeground(1, QColor(colors.get(r["type"], fallback)))
            item.setToolTip(3, raw_details)
            self.tree.addTopLevelItem(item)
        self.on_selection_changed(self.tree.currentItem(), None)
        text = tr("history_count", n=len(rows))
        if hidden:
            text += "   \u2022   " + tr("history_hidden_note", n=len(hidden))
        self.status.setText(text)

    def on_selection_changed(self, current, previous):
        if current is None:
            self.details_title.setText(tr("history_details_title"))
            self.details_preview.clear()
            self.more_btn.setEnabled(False)
            return
        title = "%s  \u2022  %s  \u2022  %s" % (current.text(0), current.text(1), current.text(2))
        self.details_title.setText(title)
        self.details_preview.setPlainText(current.data(0, DETAILS_ROLE) or current.text(3) or "")
        self.more_btn.setEnabled(True)

    def open_details_dialog(self):
        item = self.tree.currentItem()
        if item is None:
            return
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("history_details_title"))
        dialog.resize(640, 460)
        layout = QVBoxLayout(dialog)
        header = QLabel("<b>%s</b><br>%s  \u2022  %s" % (item.text(2) or "-", item.text(1), item.text(0)))
        header.setTextFormat(Qt.TextFormat.RichText)
        header.setWordWrap(True)
        layout.addWidget(header)
        box = QPlainTextEdit()
        box.setReadOnly(True)
        box.setPlainText(item.data(0, DETAILS_ROLE) or item.text(3) or "")
        layout.addWidget(box, 1)
        btns = QHBoxLayout()
        track_id = item.data(0, ID_ROLE)
        if track_id:
            play_btn = QPushButton("\u25B6  " + tr("history_play_track"))
            play_btn.setObjectName("Primary")
            play_btn.clicked.connect(lambda: (dialog.accept(), self.on_activate(item, 0)))
            btns.addWidget(play_btn)
        btns.addStretch(1)
        close_btn = QPushButton(tr("ok"))
        close_btn.clicked.connect(dialog.accept)
        btns.addWidget(close_btn)
        layout.addLayout(btns)
        dialog.exec()

    def on_activate(self, item, column):
        track_id = item.data(0, ID_ROLE)
        if not track_id:
            return
        kind = item.data(0, USER + 1)
        position = item.data(0, USER + 2)
        if kind in ("bookmark_added", "bookmark_edited", "bookmark_deleted") and position is not None:
            self.win.open_track_at(int(track_id), int(position))
        elif kind.startswith("note_"):
            self.win.open_track_at(int(track_id), None, "notes")
        else:
            self.win.open_track_at(int(track_id), None)
