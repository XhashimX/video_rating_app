import os
from PySide6.QtCore import Qt, QDate
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QAbstractItemView, QHeaderView, QPushButton, QLabel, QLineEdit, QSlider,
    QComboBox, QPlainTextEdit, QCheckBox, QDateEdit, QMessageBox, QDialog,
    QListWidget, QStyle, QSpinBox, QFormLayout, QDialogButtonBox, QTabWidget,
    QColorDialog, QStyledItemDelegate, QStyleOptionViewItem
)

from styles import THEMES
from database import fmt_ms


class SeekSlider(QSlider):
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and self.maximum() > 0:
            value = QStyle.sliderValueFromPosition(
                self.minimum(), self.maximum(), int(event.position().x()), self.width()
            )
            self.setValue(value)
            self.sliderMoved.emit(value)
        super().mousePressEvent(event)


class TagDelegate(QStyledItemDelegate):
    def paint(self, painter, option, index):
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        opt.text = ""
        style = opt.widget.style() if opt.widget else QApplication.style()
        style.drawControl(QStyle.CE_ItemViewItem, opt, painter, opt.widget)

        tags = index.data(Qt.UserRole + 2) or []
        if not tags:
            return
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        pill_h = 22
        pill_w = 24
        gap = 5
        y = opt.rect.top() + (opt.rect.height() - pill_h) // 2
        x = opt.rect.left() + 8
        font = QFont(opt.font)
        font.setBold(True)
        font.setPointSize(max(8, font.pointSize() - 1))
        painter.setFont(font)
        for tag in tags:
            if x + pill_w > opt.rect.right() - 4:
                break
            bg = QColor(tag["color"])
            painter.setBrush(bg)
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(x, y, pill_w, pill_h, 6, 6)
            lum = 0.299 * bg.red() + 0.587 * bg.green() + 0.114 * bg.blue()
            painter.setPen(QColor("#0f111a") if lum > 155 else QColor("#ffffff"))
            painter.drawText(x, y, pill_w, pill_h, Qt.AlignCenter, tag["code"])
            x += pill_w + gap
        painter.restore()


class DateRange(QWidget):
    def __init__(self, tr_fn):
        super().__init__()
        self.tr_fn = tr_fn
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.check = QCheckBox()
        self.lbl_from = QLabel()
        self.lbl_to = QLabel()
        self.d_from = QDateEdit(QDate.currentDate().addMonths(-1))
        self.d_to = QDateEdit(QDate.currentDate())
        for editor in (self.d_from, self.d_to):
            editor.setCalendarPopup(True)
            editor.setDisplayFormat("yyyy-MM-dd")
            editor.setEnabled(False)
        self.check.toggled.connect(self.d_from.setEnabled)
        self.check.toggled.connect(self.d_to.setEnabled)
        layout.addWidget(self.check)
        layout.addWidget(self.lbl_from)
        layout.addWidget(self.d_from)
        layout.addWidget(self.lbl_to)
        layout.addWidget(self.d_to)
        layout.addStretch()
        self.retranslate()

    def retranslate(self):
        self.check.setText(self.tr_fn("date_range"))
        self.lbl_from.setText(self.tr_fn("date_from"))
        self.lbl_to.setText(self.tr_fn("date_to"))

    def values(self):
        if not self.check.isChecked():
            return None, None
        return self.d_from.date().toString("yyyy-MM-dd"), self.d_to.date().toString("yyyy-MM-dd")


def make_table(col_count, row_height=40):
    table = QTableWidget(0, col_count)
    table.setSelectionBehavior(QAbstractItemView.SelectRows)
    table.setSelectionMode(QAbstractItemView.SingleSelection)
    table.setEditTriggers(QAbstractItemView.NoEditTriggers)
    table.setAlternatingRowColors(True)
    table.setShowGrid(False)
    table.verticalHeader().setVisible(False)
    table.verticalHeader().setDefaultSectionSize(row_height)
    table.horizontalHeader().setStretchLastSection(True)
    return table


class AudioTable(QTableWidget):
    def __init__(self, tr_fn):
        super().__init__(0, 8)
        self.tr_fn = tr_fn
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.setAlternatingRowColors(True)
        self.setShowGrid(False)
        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(40)
        self.horizontalHeader().setStretchLastSection(True)
        self.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.setColumnWidth(1, 110)
        self.setColumnWidth(2, 165)
        self.setColumnWidth(3, 80)
        self.setColumnWidth(4, 65)
        self.setColumnWidth(5, 145)
        self.setColumnWidth(6, 145)
        self.setItemDelegateForColumn(1, TagDelegate(self))
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.retranslate()

    def set_row_density(self, density):
        heights = {"compact": 32, "comfortable": 40, "spacious": 48}
        self.verticalHeader().setDefaultSectionSize(heights.get(density, 40))

    def retranslate(self):
        self.setHorizontalHeaderLabels([
            self.tr_fn("col_name"),
            self.tr_fn("col_tags"),
            self.tr_fn("col_progress"),
            self.tr_fn("col_duration"),
            self.tr_fn("col_plays"),
            self.tr_fn("col_last_played"),
            self.tr_fn("col_added"),
            self.tr_fn("col_status"),
        ])

    def populate(self, rows, tags_map, current_playing_id=None, theme_key="obsidian"):
        t = THEMES.get(theme_key, THEMES["obsidian"])
        selected = self.current_id()
        self.setRowCount(0)
        for row in rows:
            index = self.rowCount()
            self.insertRow(index)
            missing = not os.path.exists(row["path"])
            duration = row["duration_ms"]
            position = row["last_position_ms"]
            if duration > 0 and position > 0:
                pct = min(100, int(position * 100 / duration))
                progress = f"{fmt_ms(position)} / {fmt_ms(duration)} ({pct}%)"
            elif position > 0:
                progress = fmt_ms(position)
            elif row["play_count"] > 0:
                progress = self.tr_fn("status_completed")
            else:
                progress = "—"

            is_playing = current_playing_id == row["id"]
            name_text = f"▶  {row['name']}" if is_playing else row["name"]
            audio_tags = tags_map.get(row["id"], [])
            values = [
                name_text,
                "",
                progress,
                fmt_ms(duration) if duration else "—",
                str(row["play_count"]),
                row["last_played_at"] or "—",
                row["added_at"],
                self.tr_fn("status_missing") if missing else self.tr_fn("status_available"),
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column == 0:
                    item.setData(Qt.UserRole, row["id"])
                    item.setToolTip(row["path"])
                elif column == 1:
                    item.setData(Qt.UserRole + 2, audio_tags)
                    if audio_tags:
                        tip = " | ".join(f"{tg['code']}: {tg['name']} (Alt+{tg['shortcut']})" for tg in audio_tags)
                        item.setToolTip(tip)
                if missing:
                    item.setForeground(QColor(t["danger"]))
                elif is_playing and column == 0:
                    item.setForeground(QColor(t["accent"]))
                elif column == 2 and position > 0:
                    item.setForeground(QColor(t["warn"]))
                elif column == 7:
                    item.setForeground(QColor(t["success"]))
                self.setItem(index, column, item)
            if row["id"] == selected:
                self.selectRow(index)

    def current_id(self):
        row = self.currentRow()
        if row < 0 or self.item(row, 0) is None:
            return None
        return self.item(row, 0).data(Qt.UserRole)

    def all_ids(self):
        ids = []
        for r in range(self.rowCount()):
            item = self.item(r, 0)
            if item is not None:
                ids.append(item.data(Qt.UserRole))
        return ids


class NoteHistoryDialog(QDialog):
    def __init__(self, parent, revisions, tr_fn):
        super().__init__(parent)
        self.setWindowTitle(tr_fn("dlg_note_history"))
        self.resize(740, 440)
        self.revisions = revisions
        self.restored = None
        layout = QHBoxLayout(self)
        self.list_widget = QListWidget()
        self.view = QPlainTextEdit()
        self.view.setReadOnly(True)
        right = QVBoxLayout()
        right.addWidget(self.view)
        restore_button = QPushButton(tr_fn("btn_restore_rev"))
        restore_button.setObjectName("PrimaryBtn")
        right.addWidget(restore_button)
        layout.addWidget(self.list_widget, 1)
        layout.addLayout(right, 2)
        for revision in revisions:
            self.list_widget.addItem(revision["created_at"])
        self.list_widget.currentRowChanged.connect(self.show_revision)
        restore_button.clicked.connect(self.restore)
        if revisions:
            self.list_widget.setCurrentRow(0)

    def show_revision(self, index):
        if index >= 0:
            self.view.setPlainText(self.revisions[index]["content"])

    def restore(self):
        index = self.list_widget.currentRow()
        if index >= 0:
            self.restored = self.revisions[index]["content"]
            self.accept()


class TagEditDialog(QDialog):
    def __init__(self, parent, tr_fn, existing_shortcuts, tag=None):
        super().__init__(parent)
        self.tr_fn = tr_fn
        self.existing_shortcuts = existing_shortcuts
        self.setWindowTitle(tr_fn("dlg_tag_title"))
        self.resize(380, 220)
        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.code_edit = QLineEdit(tag["code"] if tag else "")
        self.code_edit.setMaxLength(3)
        self.name_edit = QLineEdit(tag["name"] if tag else "")
        self.shortcut_edit = QLineEdit(tag["shortcut"] if tag else "")
        self.shortcut_edit.setMaxLength(1)

        self.color = tag["color"] if tag else "#3B82F6"
        self.color_btn = QPushButton(self.color)
        self.update_color_btn()
        self.color_btn.clicked.connect(self.pick_color)

        form.addRow(tr_fn("lbl_tag_code"), self.code_edit)
        form.addRow(tr_fn("lbl_tag_name"), self.name_edit)
        form.addRow(tr_fn("lbl_tag_shortcut"), self.shortcut_edit)
        form.addRow(tr_fn("lbl_tag_color"), self.color_btn)
        layout.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.validate_and_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def update_color_btn(self):
        self.color_btn.setText(self.color)
        self.color_btn.setStyleSheet(
            f"background-color: {self.color}; color: #ffffff; font-weight: bold; border-radius: 6px; padding: 6px;"
        )

    def pick_color(self):
        c = QColorDialog.getColor(QColor(self.color), self)
        if c.isValid():
            self.color = c.name()
            self.update_color_btn()

    def validate_and_accept(self):
        code = self.code_edit.text().strip()
        sc = self.shortcut_edit.text().strip().upper()
        if not code or len(sc) != 1 or not ("A" <= sc <= "Z"):
            QMessageBox.warning(self, self.tr_fn("msg_notice"), self.tr_fn("msg_tag_invalid"))
            return
        if sc in self.existing_shortcuts:
            QMessageBox.warning(self, self.tr_fn("msg_notice"), self.tr_fn("msg_tag_dup"))
            return
        self.accept()


class SettingsDialog(QDialog):
    def __init__(self, parent, tr_fn, db, lang, skip_sec, ask_resume, theme_key, custom_accent, font_size, density):
        super().__init__(parent)
        self.tr_fn = tr_fn
        self.db = db
        self.custom_accent = custom_accent
        self.lang = lang
        self.setWindowTitle(tr_fn("dlg_settings"))
        self.resize(560, 400)

        layout = QVBoxLayout(self)
        tabs = QTabWidget()
        layout.addWidget(tabs)

        gen_tab = QWidget()
        gen_form = QFormLayout(gen_tab)
        gen_form.setSpacing(12)
        self.lang_combo = QComboBox()
        self.lang_combo.addItem("English", "en")
        self.lang_combo.addItem("العربية", "ar")
        self.lang_combo.setCurrentIndex(0 if lang == "en" else 1)

        self.skip_spin = QSpinBox()
        self.skip_spin.setRange(1, 300)
        self.skip_spin.setValue(skip_sec)

        self.ask_resume_chk = QCheckBox(tr_fn("set_ask_resume"))
        self.ask_resume_chk.setChecked(ask_resume)

        gen_form.addRow(tr_fn("set_language"), self.lang_combo)
        gen_form.addRow(tr_fn("set_skip"), self.skip_spin)
        gen_form.addRow("", self.ask_resume_chk)
        tabs.addTab(gen_tab, tr_fn("tab_set_general"))

        app_tab = QWidget()
        app_form = QFormLayout(app_tab)
        app_form.setSpacing(12)
        self.theme_combo = QComboBox()
        for k, td in THEMES.items():
            self.theme_combo.addItem(td["name_ar"] if lang == "ar" else td["name_en"], k)
        t_idx = self.theme_combo.findData(theme_key)
        self.theme_combo.setCurrentIndex(max(0, t_idx))

        accent_row = QHBoxLayout()
        self.accent_btn = QPushButton(tr_fn("btn_pick_color"))
        self.accent_btn.clicked.connect(self.pick_accent)
        self.reset_accent_btn = QPushButton(tr_fn("btn_reset_accent"))
        self.reset_accent_btn.clicked.connect(self.reset_accent)
        self.update_accent_preview()
        accent_row.addWidget(self.accent_btn)
        accent_row.addWidget(self.reset_accent_btn)

        self.font_spin = QSpinBox()
        self.font_spin.setRange(9, 13)
        self.font_spin.setValue(font_size)

        self.density_combo = QComboBox()
        self.density_combo.addItem(tr_fn("density_compact"), "compact")
        self.density_combo.addItem(tr_fn("density_comfortable"), "comfortable")
        self.density_combo.addItem(tr_fn("density_spacious"), "spacious")
        d_idx = self.density_combo.findData(density)
        self.density_combo.setCurrentIndex(max(0, d_idx))

        app_form.addRow(tr_fn("set_theme"), self.theme_combo)
        app_form.addRow(tr_fn("set_accent"), accent_row)
        app_form.addRow(tr_fn("set_font_size"), self.font_spin)
        app_form.addRow(tr_fn("set_density"), self.density_combo)
        tabs.addTab(app_tab, tr_fn("tab_set_appearance"))

        tags_tab = QWidget()
        tags_layout = QVBoxLayout(tags_tab)
        tag_btns = QHBoxLayout()
        btn_add_t = QPushButton(tr_fn("btn_tag_add"))
        btn_add_t.setObjectName("PrimaryBtn")
        btn_edit_t = QPushButton(tr_fn("btn_tag_edit"))
        btn_del_t = QPushButton(tr_fn("btn_tag_del"))
        btn_del_t.setObjectName("DangerBtn")
        btn_add_t.clicked.connect(self.add_tag)
        btn_edit_t.clicked.connect(self.edit_tag)
        btn_del_t.clicked.connect(self.delete_tag)
        tag_btns.addWidget(btn_add_t)
        tag_btns.addWidget(btn_edit_t)
        tag_btns.addWidget(btn_del_t)
        tag_btns.addStretch()
        tags_layout.addLayout(tag_btns)

        self.tags_table = make_table(4, row_height=34)
        self.tags_table.setHorizontalHeaderLabels([
            tr_fn("tag_col_badge"), tr_fn("tag_col_name"),
            tr_fn("tag_col_shortcut"), tr_fn("tag_col_color")
        ])
        self.tags_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        tags_layout.addWidget(self.tags_table)
        self.load_tags_table()
        tabs.addTab(tags_tab, tr_fn("tab_set_tags"))

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def update_accent_preview(self):
        if self.custom_accent:
            self.accent_btn.setText(self.custom_accent)
            self.accent_btn.setStyleSheet(f"background-color: {self.custom_accent}; color: #ffffff;")
        else:
            self.accent_btn.setText(self.tr_fn("btn_pick_color"))
            self.accent_btn.setStyleSheet("")

    def pick_accent(self):
        start = self.custom_accent or THEMES[self.theme_combo.currentData()]["accent"]
        c = QColorDialog.getColor(QColor(start), self)
        if c.isValid():
            self.custom_accent = c.name()
            self.update_accent_preview()

    def reset_accent(self):
        self.custom_accent = ""
        self.update_accent_preview()

    def load_tags_table(self):
        self.tags_table.setRowCount(0)
        for tag in self.db.list_tags():
            r = self.tags_table.rowCount()
            self.tags_table.insertRow(r)
            badge = QTableWidgetItem(tag["code"])
            badge.setData(Qt.UserRole, dict(tag))
            badge.setForeground(QColor(tag["color"]))
            self.tags_table.setItem(r, 0, badge)
            self.tags_table.setItem(r, 1, QTableWidgetItem(tag["name"]))
            self.tags_table.setItem(r, 2, QTableWidgetItem(f"Alt + {tag['shortcut']}"))
            col_item = QTableWidgetItem(tag["color"])
            col_item.setForeground(QColor(tag["color"]))
            self.tags_table.setItem(r, 3, col_item)

    def add_tag(self):
        used = {t["shortcut"] for t in self.db.list_tags()}
        dlg = TagEditDialog(self, self.tr_fn, used)
        if dlg.exec():
            self.db.add_tag(
                dlg.code_edit.text().strip(),
                dlg.name_edit.text().strip(),
                dlg.color,
                dlg.shortcut_edit.text().strip().upper(),
            )
            self.load_tags_table()

    def edit_tag(self):
        r = self.tags_table.currentRow()
        if r < 0:
            return
        tag = self.tags_table.item(r, 0).data(Qt.UserRole)
        used = {t["shortcut"] for t in self.db.list_tags() if t["id"] != tag["id"]}
        dlg = TagEditDialog(self, self.tr_fn, used, tag=tag)
        if dlg.exec():
            self.db.update_tag(
                tag["id"],
                dlg.code_edit.text().strip(),
                dlg.name_edit.text().strip(),
                dlg.color,
                dlg.shortcut_edit.text().strip().upper(),
            )
            self.load_tags_table()

    def delete_tag(self):
        r = self.tags_table.currentRow()
        if r < 0:
            return
        tag = self.tags_table.item(r, 0).data(Qt.UserRole)
        self.db.delete_tag(tag["id"])
        self.load_tags_table()


class ShortcutsDialog(QDialog):
    def __init__(self, parent, tr_fn, skip_sec, tags):
        super().__init__(parent)
        self.setWindowTitle(tr_fn("dlg_shortcuts"))
        self.resize(540, 420)
        layout = QVBoxLayout(self)
        table = make_table(2, row_height=34)
        table.setHorizontalHeaderLabels(["Shortcut", "Action"] if tr_fn("btn_lang") == "العربية" else ["الاختصار", "الوظيفة"])
        table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        items = [
            ("Space", tr_fn("sc_space")),
            ("← / →", f"{tr_fn('sc_arrows')} ({skip_sec}s)"),
            ("Alt + 1 / Alt + 2", f"{tr_fn('sc_alt12')} ({skip_sec}s)"),
            ("1 / 2", tr_fn("sc_12")),
            ("N  (or ى)", tr_fn("sc_n")),
            ("M  (or ة)", tr_fn("sc_m")),
            ("B  (or لا)", tr_fn("sc_b")),
            ("Alt + B", tr_fn("sc_alt_b")),
            ("Esc", tr_fn("sc_esc")),
        ]
        for tg in tags:
            items.append((f"Alt + {tg['shortcut']}", tr_fn("sc_tag", code=tg["code"], name=tg["name"] or tg["code"])))
        for key_txt, desc in items:
            r = table.rowCount()
            table.insertRow(r)
            table.setItem(r, 0, QTableWidgetItem(key_txt))
            table.setItem(r, 1, QTableWidgetItem(desc))
        table.resizeColumnToContents(0)
        layout.addWidget(table)
