import copy
import json
from datetime import datetime

from PySide6.QtCore import Qt, QRegularExpression
from PySide6.QtGui import QColor, QRegularExpressionValidator
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QFileDialog,
    QFontComboBox,
    QFormLayout,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from database import app_dir
from i18n import LANGUAGES, tr
from widgets import ICON_PACKS, THEMES, badge_icon, build_style, resolve_icons, resolve_theme


COLOR_FIELDS = [
    ("bg", "color_bg"),
    ("sidebar", "color_sidebar"),
    ("player", "color_player"),
    ("card", "color_card"),
    ("continue_card", "color_continue_card"),
    ("input", "color_input"),
    ("tree", "color_tree"),
    ("tree_alt", "color_tree_alt"),
    ("border", "color_border"),
    ("border_strong", "color_border_strong"),
    ("text", "color_text"),
    ("muted", "color_muted"),
    ("accent", "color_accent"),
    ("accent2", "color_accent2"),
    ("accent_text", "color_accent_text"),
    ("selected", "color_selected"),
    ("selected_text", "color_selected_text"),
    ("nav_active", "color_nav_active"),
    ("progress_bg", "color_progress_bg"),
    ("progress_done", "color_progress_done"),
    ("progress_mid", "color_progress_mid"),
    ("danger_bg", "color_danger_bg"),
    ("danger_border", "color_danger_border"),
    ("danger_text", "color_danger_text"),
]

ICON_KEYS = [
    "logo", "lib", "rec", "search", "hist", "open", "set", "keys",
    "more", "details", "prev", "back", "play", "pause", "fwd", "next",
    "vol", "mute", "bm", "note",
]


class ThemePreviewWidget(QFrame):
    def __init__(self):
        super().__init__()
        self.setObjectName("PreviewShell")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.root = QFrame()
        self.root.setObjectName("PreviewRoot")
        self.root.setMinimumHeight(210)
        self.root_layout = QVBoxLayout(self.root)
        self.root_layout.setContentsMargins(0, 0, 0, 0)
        self.root_layout.setSpacing(0)
        outer.addWidget(self.root)

    def update_preview(self, theme_dict, layout_style="studio", track_view="auto", icon_pack="auto", custom_icons=None, font_size=13, density="comfortable", custom_accent="", playing_prefix="\u25B6  "):
        while self.root_layout.count():
            item = self.root_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
            elif item.layout():
                self._clear_layout(item.layout())

        t = dict(theme_dict)
        if custom_accent:
            t["accent"] = custom_accent
            t["accent2"] = custom_accent
        icons = resolve_icons(layout_style, icon_pack, custom_icons, t)
        css = build_style(
            "custom",
            custom_accent,
            font_size,
            density,
            False,
            layout_style,
            theme_dict=t,
        )
        css += f"""
        QFrame#PreviewRoot {{ background-color: {t['bg']}; color: {t['text']}; border: 1px solid {t['border_strong']}; border-radius: {int(t.get('radius', 12))}px; }}
        QFrame#PreviewRow {{ background-color: {t['tree']}; border: 1px solid {t['border']}; border-radius: {int(t.get('btn_radius', 8))}px; }}
        QFrame#PreviewRowSel {{ background-color: {t['selected']}; border: 1px solid {t['accent']}; border-radius: {int(t.get('btn_radius', 8))}px; }}
        """
        self.root.setStyleSheet(css)

        nav = QFrame()
        nav.setObjectName("TopNav" if layout_style == "modern_cards" else "Sidebar")
        player = QFrame()
        player.setObjectName("PlayerBar")

        if layout_style == "modern_cards":
            nl = QHBoxLayout(nav)
            nl.setContentsMargins(10, 6, 10, 6)
            logo = QLabel(icons["logo"] + tr("app_title"))
            logo.setObjectName("Logo")
            nl.addWidget(logo)
            b1 = QPushButton(icons["lib"] + tr("nav_library"))
            b1.setObjectName("NavButton")
            b1.setChecked(True)
            b2 = QPushButton(icons["rec"] + tr("nav_recent"))
            b2.setObjectName("NavButton")
            nl.addWidget(b1)
            nl.addWidget(b2)
            nl.addStretch(1)
        else:
            nl = QVBoxLayout(nav)
            nl.setContentsMargins(6, 6, 6, 6)
            nl.setSpacing(3)
            w = 52 if layout_style == "minimal_zen" else 135
            nav.setFixedWidth(w)
            logo = QLabel(icons["logo"] if layout_style == "minimal_zen" else (icons["logo"] + "Audio"))
            logo.setObjectName("Logo")
            nl.addWidget(logo)
            b1 = QPushButton(icons["lib"] if layout_style == "minimal_zen" else (icons["lib"] + tr("nav_library")))
            b1.setObjectName("NavButton")
            b1.setChecked(True)
            b2 = QPushButton(icons["rec"] if layout_style == "minimal_zen" else (icons["rec"] + tr("nav_recent")))
            b2.setObjectName("NavButton")
            nl.addWidget(b1)
            nl.addWidget(b2)
            nl.addStretch(1)

        pl = QHBoxLayout(player)
        pl.setContentsMargins(10, 6, 10, 6)
        pl.setSpacing(6)
        p_prev = QPushButton(icons["prev"])
        p_prev.setObjectName("Transport")
        p_play = QPushButton(icons["play"])
        p_play.setObjectName("PlayButton")
        p_next = QPushButton(icons["next"])
        p_next.setObjectName("Transport")
        p_bm = QPushButton(icons["bm"] + tr("btn_bookmark"))
        p_vol = QLabel(icons["vol"] + " 80%")
        p_vol.setObjectName("TimeLabel")
        bar_bg = QFrame()
        bar_bg.setFixedHeight(max(4, int(t.get("slider_h", 6))))
        bar_bg.setStyleSheet(f"background:{t['border_strong']}; border-radius:3px;")
        pl.addWidget(p_prev)
        pl.addWidget(p_play)
        pl.addWidget(p_next)
        pl.addWidget(bar_bg, 1)
        pl.addWidget(p_bm)
        pl.addWidget(p_vol)

        content = QWidget()
        cl = QVBoxLayout(content)
        cl.setContentsMargins(10, 8, 10, 8)
        cl.setSpacing(6)
        effective_view = track_view if track_view in ("table", "cards", "compact") else layout_style
        for idx, (name, ratio, done, sel) in enumerate((
            (playing_prefix + "Episode 01 — Focus Session.mp3", 0.65, False, True),
            ("Lecture 02 — Deep Notes.m4a", 1.0, True, False),
        )):
            row = QFrame()
            row.setObjectName("PreviewRowSel" if sel else "PreviewRow")
            rl = QVBoxLayout(row)
            rl.setContentsMargins(8, 5, 8, 5)
            rl.setSpacing(3)
            top = QHBoxLayout()
            lbl = QLabel(name)
            if sel:
                lbl.setStyleSheet(f"color:{t['selected_text'] if not effective_view in ('cards', 'modern_cards') else t['accent']}; font-weight:700;")
            top.addWidget(lbl, 1)
            if effective_view not in ("compact", "minimal_zen") or idx == 0:
                badge = QLabel("C")
                badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
                badge.setFixedSize(16, 16)
                badge.setStyleSheet("background:#f59e0b; color:#fff; border-radius:8px; font-size:10px; font-weight:bold;")
                top.addWidget(badge)
            rl.addLayout(top)
            p_track = QFrame()
            p_track.setFixedHeight(4)
            p_track.setStyleSheet(f"background:{t['progress_bg']}; border-radius:2px;")
            p_fill = QFrame(p_track)
            p_fill.setFixedHeight(4)
            p_fill.setFixedWidth(int(180 * ratio))
            p_fill.setStyleSheet(f"background:{t['progress_done'] if done else t['progress_mid']}; border-radius:2px;")
            rl.addWidget(p_track)
            cl.addWidget(row)
        cl.addStretch(1)

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        if layout_style == "modern_cards":
            self.root_layout.addWidget(nav)
            self.root_layout.addWidget(content, 1)
            pw = QWidget()
            pwl = QVBoxLayout(pw)
            pwl.setContentsMargins(8, 2, 8, 8)
            pwl.addWidget(player)
            self.root_layout.addWidget(pw)
        elif layout_style in ("minimal_zen", "retro_deck"):
            self.root_layout.addWidget(player)
            body.addWidget(nav)
            body.addWidget(content, 1)
            self.root_layout.addLayout(body, 1)
        else:
            body.addWidget(nav)
            body.addWidget(content, 1)
            self.root_layout.addLayout(body, 1)
            self.root_layout.addWidget(player)

    def _clear_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
            elif item.layout():
                self._clear_layout(item.layout())


class ThemeMixerDialog(QDialog):
    def __init__(self, parent, all_themes, current_cfg):
        super().__init__(parent)
        self.all_themes = all_themes
        self.setWindowTitle(tr("mixer_title"))
        self.resize(740, 560)
        layout = QVBoxLayout(self)

        hint = QLabel(tr("mixer_hint"))
        hint.setObjectName("Muted")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        self.preview = ThemePreviewWidget()
        layout.addWidget(self.preview)

        form = QFormLayout()
        self.combos = {}
        layers = [
            ("surfaces", tr("mixer_surfaces")),
            ("accents", tr("mixer_accents")),
            ("shapes", tr("mixer_shapes")),
            ("fonts", tr("mixer_fonts")),
            ("layout", tr("mixer_layout")),
            ("icons", tr("mixer_icons")),
        ]
        for key, label in layers:
            cb = QComboBox()
            for tkey, tname, _ in self.all_themes:
                cb.addItem(tname, tkey)
            idx = cb.findData(current_cfg.get("theme"))
            cb.setCurrentIndex(max(0, idx))
            cb.currentIndexChanged.connect(self.refresh_preview)
            form.addRow(label, cb)
            self.combos[key] = cb
        layout.addLayout(form)

        btns = QHBoxLayout()
        rand = QPushButton("\U0001F3B2  " + tr("mixer_randomize"))
        rand.clicked.connect(self.randomize)
        btns.addWidget(rand)
        btns.addStretch(1)
        cancel = QPushButton(tr("cancel"))
        cancel.clicked.connect(self.reject)
        apply_btn = QPushButton(tr("mixer_apply"))
        apply_btn.setObjectName("Primary")
        apply_btn.clicked.connect(self.accept)
        btns.addWidget(cancel)
        btns.addWidget(apply_btn)
        layout.addLayout(btns)
        self.refresh_preview()

    def _theme_by_key(self, key):
        for k, _, data in self.all_themes:
            if k == key:
                return data
        return self.all_themes[0][2]

    def randomize(self):
        import random
        for cb in self.combos.values():
            if cb.count() > 0:
                cb.blockSignals(True)
                cb.setCurrentIndex(random.randrange(cb.count()))
                cb.blockSignals(False)
        self.refresh_preview()

    def mixed_result(self):
        s = self._theme_by_key(self.combos["surfaces"].currentData())
        a = self._theme_by_key(self.combos["accents"].currentData())
        sh = self._theme_by_key(self.combos["shapes"].currentData())
        f = self._theme_by_key(self.combos["fonts"].currentData())
        lo = self._theme_by_key(self.combos["layout"].currentData())
        ic = self._theme_by_key(self.combos["icons"].currentData())

        merged = copy.deepcopy(s)
        for k in ("accent", "accent2", "accent_text", "selected", "selected_text", "nav_active",
                  "progress_bg", "progress_done", "progress_mid", "continue_card"):
            if k in a:
                merged[k] = a[k]
        for k in ("radius", "btn_radius", "play_radius", "play_w", "play_h", "border_w",
                  "slider_h", "sidebar_width", "details_width"):
            if k in sh:
                merged[k] = sh[k]
        merged["font_family"] = f.get("font_family", merged.get("font_family"))
        layout_key = lo.get("layout_style")
        if not layout_key:
            lk = self.combos["layout"].currentData()
            layout_key = {"light_minimal": "studio", "spotify_pill": "modern_cards", "cyber_terminal": "retro_deck", "nordic_slate": "minimal_zen"}.get(lk, "studio")
        icon_pack = ic.get("icon_pack")
        if not icon_pack or icon_pack == "auto":
            ik = self.combos["icons"].currentData()
            icon_pack = ik if ik in ICON_PACKS else "studio"
        merged["layout_style"] = layout_key
        merged["track_view"] = lo.get("track_view", "auto")
        merged["icon_pack"] = icon_pack
        merged["custom_icons"] = copy.deepcopy(ic.get("custom_icons", {}))
        return merged

    def refresh_preview(self):
        m = self.mixed_result()
        self.preview.update_preview(
            m,
            layout_style=m.get("layout_style", "studio"),
            track_view=m.get("track_view", "auto"),
            icon_pack=m.get("icon_pack", "studio"),
            custom_icons=m.get("custom_icons"),
        )


class ThemeWizardDialog(QDialog):
    def __init__(self, parent, all_themes):
        super().__init__(parent)
        self.all_themes = all_themes
        self.setWindowTitle(tr("wizard_title"))
        self.resize(820, 620)
        self.data = copy.deepcopy(THEMES["indigo_night"])
        self.data["layout_style"] = "studio"
        self.data["track_view"] = "auto"
        self.data["icon_pack"] = "studio"
        self.data["custom_icons"] = {}
        self.data["playing_prefix"] = "\u25B6  "
        self.font_size = 13
        self.density = "comfortable"

        root = QVBoxLayout(self)
        self.step_label = QLabel()
        self.step_label.setObjectName("PageTitle")
        root.addWidget(self.step_label)

        self.preview = ThemePreviewWidget()
        root.addWidget(self.preview)

        self.pages = QStackedWidget()
        self.pages.addWidget(self._step1())
        self.pages.addWidget(self._step2())
        self.pages.addWidget(self._step3())
        self.pages.addWidget(self._step4())
        self.pages.addWidget(self._step5())
        root.addWidget(self.pages, 1)

        nav = QHBoxLayout()
        self.btn_back = QPushButton(tr("wizard_back"))
        self.btn_back.clicked.connect(lambda: self.go(-1))
        self.btn_next = QPushButton(tr("wizard_next"))
        self.btn_next.setObjectName("Primary")
        self.btn_next.clicked.connect(lambda: self.go(1))
        cancel = QPushButton(tr("cancel"))
        cancel.clicked.connect(self.reject)
        nav.addWidget(cancel)
        nav.addStretch(1)
        nav.addWidget(self.btn_back)
        nav.addWidget(self.btn_next)
        root.addLayout(nav)
        self.go(0)

    def _step1(self):
        w = QWidget()
        f = QFormLayout(w)
        self.name_edit = QLineEdit(tr("wizard_default_name"))
        self.base_combo = QComboBox()
        for k, n, _ in self.all_themes:
            self.base_combo.addItem(n, k)
        self.base_combo.currentIndexChanged.connect(self.apply_base)
        self.layout_combo = QComboBox()
        for lk in ("studio", "modern_cards", "minimal_zen", "retro_deck"):
            self.layout_combo.addItem(tr("layout_" + lk), lk)
        self.layout_combo.currentIndexChanged.connect(self.sync_preview)
        f.addRow(tr("wizard_q_name"), self.name_edit)
        f.addRow(tr("wizard_q_base"), self.base_combo)
        f.addRow(tr("wizard_q_layout"), self.layout_combo)
        return w

    def _step2(self):
        w = QWidget()
        grid = QGridLayout(w)
        self.color_btns = {}
        picks = [
            ("bg", "color_bg"), ("sidebar", "color_sidebar"), ("player", "color_player"),
            ("card", "color_card"), ("text", "color_text"), ("accent", "color_accent"),
            ("accent2", "color_accent2"), ("selected", "color_selected"),
            ("progress_done", "color_progress_done"), ("progress_mid", "color_progress_mid"),
        ]
        for idx, (ck, label_key) in enumerate(picks):
            btn = QPushButton()
            btn.clicked.connect(lambda _=False, k=ck: self.pick_color(k))
            self.color_btns[ck] = btn
            r, c = divmod(idx, 2)
            grid.addWidget(QLabel(tr(label_key)), r, c * 2)
            grid.addWidget(btn, r, c * 2 + 1)
        self.refresh_color_btns()
        return w

    def _step3(self):
        w = QWidget()
        f = QFormLayout(w)
        self.view_combo = QComboBox()
        for vk in ("auto", "table", "cards", "compact"):
            self.view_combo.addItem(tr("track_view_" + vk), vk)
        self.view_combo.currentIndexChanged.connect(self.sync_preview)
        self.prefix_edit = QLineEdit("\u25B6  ")
        self.prefix_edit.textChanged.connect(self.sync_preview)
        self.corners_combo = QComboBox()
        for label, rad, brad in (
            (tr("corners_sharp"), 0, 0),
            (tr("corners_subtle"), 6, 4),
            (tr("corners_soft"), 12, 8),
            (tr("corners_pill"), 18, 16),
        ):
            self.corners_combo.addItem(label, (rad, brad))
        self.corners_combo.setCurrentIndex(2)
        self.corners_combo.currentIndexChanged.connect(self.sync_preview)
        self.play_shape = QComboBox()
        for label, pw, ph, pr in (
            (tr("play_shape_circle"), 48, 48, 24),
            (tr("play_shape_squircle"), 48, 48, 12),
            (tr("play_shape_pill"), 62, 42, 21),
            (tr("play_shape_sharp"), 54, 40, 0),
        ):
            self.play_shape.addItem(label, (pw, ph, pr))
        self.play_shape.currentIndexChanged.connect(self.sync_preview)
        f.addRow(tr("wizard_q_music"), self.view_combo)
        f.addRow(tr("set_playing_prefix"), self.prefix_edit)
        f.addRow(tr("wizard_q_corners"), self.corners_combo)
        f.addRow(tr("wizard_q_play_shape"), self.play_shape)
        return w

    def _step4(self):
        w = QWidget()
        f = QFormLayout(w)
        self.font_picker = QFontComboBox()
        self.font_picker.currentFontChanged.connect(lambda font: self.font_edit.setText('"%s", "Tahoma", sans-serif' % font.family()))
        self.font_edit = QLineEdit(self.data["font_family"])
        self.font_edit.textChanged.connect(self.sync_preview)
        self.font_spin = QSpinBox()
        self.font_spin.setRange(11, 17)
        self.font_spin.setValue(13)
        self.font_spin.valueChanged.connect(self.sync_preview)
        self.density_combo = QComboBox()
        for d in ("compact", "comfortable", "spacious"):
            self.density_combo.addItem(tr("density_" + d), d)
        self.density_combo.setCurrentIndex(1)
        self.density_combo.currentIndexChanged.connect(self.sync_preview)
        f.addRow(tr("set_font_family"), self.font_picker)
        f.addRow("", self.font_edit)
        f.addRow(tr("set_font_size"), self.font_spin)
        f.addRow(tr("set_density"), self.density_combo)
        return w

    def _step5(self):
        w = QWidget()
        v = QVBoxLayout(w)
        top = QFormLayout()
        self.pack_combo = QComboBox()
        for pk in ("studio", "modern_cards", "minimal_zen", "retro_deck", "classic_symbols"):
            self.pack_combo.addItem(tr("pack_" + pk), pk)
        self.pack_combo.currentIndexChanged.connect(self.on_pack_changed)
        top.addRow(tr("set_icon_pack"), self.pack_combo)
        v.addLayout(top)
        grid = QGridLayout()
        self.icon_edits = {}
        sample = ["logo", "lib", "rec", "play", "pause", "prev", "next", "bm", "note", "set"]
        pack = ICON_PACKS["studio"]
        for i, ik in enumerate(sample):
            ed = QLineEdit(pack[ik])
            ed.setMaxLength(10)
            ed.textChanged.connect(self.sync_preview)
            self.icon_edits[ik] = ed
            r, c = divmod(i, 2)
            grid.addWidget(QLabel(tr("ic_" + ik)), r, c * 2)
            grid.addWidget(ed, r, c * 2 + 1)
        v.addLayout(grid)
        v.addStretch(1)
        return w

    def apply_base(self):
        key = self.base_combo.currentData()
        for k, _, d in self.all_themes:
            if k == key:
                self.data = copy.deepcopy(resolve_theme(k, {k: d}))
                break
        self.refresh_color_btns()
        self.font_edit.setText(self.data.get("font_family", '"Segoe UI", sans-serif'))
        self.sync_preview()

    def pick_color(self, key):
        chosen = QColorDialog.getColor(QColor(self.data[key]), self, tr("color_" + key))
        if chosen.isValid():
            self.data[key] = chosen.name()
            if key == "bg":
                c = QColor(self.data["bg"])
                lum = 0.299 * c.red() + 0.587 * c.green() + 0.114 * c.blue()
                self.data["is_light"] = lum > 150
            self.refresh_color_btns()
            self.sync_preview()

    def refresh_color_btns(self):
        for k, btn in self.color_btns.items():
            val = self.data.get(k, "#000000")
            c = QColor(val)
            lum = 0.299 * c.red() + 0.587 * c.green() + 0.114 * c.blue()
            fg = "#0f172a" if lum > 150 else "#ffffff"
            btn.setText(val)
            btn.setStyleSheet(f"background-color:{val}; color:{fg}; font-weight:600;")

    def on_pack_changed(self):
        pack = ICON_PACKS.get(self.pack_combo.currentData(), ICON_PACKS["studio"])
        for ik, ed in self.icon_edits.items():
            ed.blockSignals(True)
            ed.setText(pack[ik])
            ed.blockSignals(False)
        self.sync_preview()

    def build_result(self):
        res = copy.deepcopy(self.data)
        res["name"] = self.name_edit.text().strip() or tr("wizard_default_name")
        res["layout_style"] = self.layout_combo.currentData()
        res["track_view"] = self.view_combo.currentData()
        res["playing_prefix"] = self.prefix_edit.text() or "\u25B6  "
        rad, brad = self.corners_combo.currentData()
        res["radius"] = rad
        res["btn_radius"] = brad
        pw, ph, pr = self.play_shape.currentData()
        res["play_w"] = pw
        res["play_h"] = ph
        res["play_radius"] = pr
        res["font_family"] = self.font_edit.text().strip() or res["font_family"]
        res["font_size"] = self.font_spin.value()
        res["density"] = self.density_combo.currentData()
        res["icon_pack"] = self.pack_combo.currentData()
        res["custom_icons"] = {ik: ed.text() for ik, ed in self.icon_edits.items() if ed.text()}
        return res

    def sync_preview(self, *_):
        res = self.build_result()
        self.preview.update_preview(
            res,
            layout_style=res["layout_style"],
            track_view=res["track_view"],
            icon_pack=res["icon_pack"],
            custom_icons=res["custom_icons"],
            font_size=res["font_size"],
            density=res["density"],
            playing_prefix=res["playing_prefix"],
        )

    def go(self, delta):
        idx = max(0, min(4, self.pages.currentIndex() + delta))
        if delta > 0 and self.pages.currentIndex() == 4:
            self.accept()
            return
        self.pages.setCurrentIndex(idx)
        self.step_label.setText(tr("wizard_step_%d" % (idx + 1)))
        self.btn_back.setEnabled(idx > 0)
        self.btn_next.setText(tr("wizard_finish") if idx == 4 else tr("wizard_next"))
        self.sync_preview()


def ask_text(parent, title, label, text=""):
    dialog = QInputDialog(parent)
    dialog.setWindowTitle(title)
    dialog.setLabelText(label)
    dialog.setTextValue(text)
    dialog.setOkButtonText(tr("ok"))
    dialog.setCancelButtonText(tr("cancel"))
    dialog.resize(460, dialog.sizeHint().height())
    if dialog.exec() == QDialog.DialogCode.Accepted:
        return dialog.textValue()
    return None


def confirm(parent, title, text):
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Icon.Question)
    box.setWindowTitle(title)
    box.setText(text)
    yes = box.addButton(tr("yes"), QMessageBox.ButtonRole.AcceptRole)
    box.addButton(tr("no"), QMessageBox.ButtonRole.RejectRole)
    box.exec()
    return box.clickedButton() is yes


def info_box(parent, title, text, icon=QMessageBox.Icon.Information):
    box = QMessageBox(parent)
    box.setIcon(icon)
    box.setWindowTitle(title)
    box.setText(text)
    box.addButton(tr("ok"), QMessageBox.ButtonRole.AcceptRole)
    box.exec()


class TagEditDialog(QDialog):
    def __init__(self, parent, existing_keys, tag=None):
        super().__init__(parent)
        self.setWindowTitle(tr("tag_edit_title"))
        self.existing_keys = {k.lower() for k in existing_keys}
        self.old_key = tag["key"] if tag else None
        if self.old_key:
            self.existing_keys.discard(self.old_key.lower())
        self.color = tag["color"] if tag else "#ef4444"
        form = QFormLayout()
        self.key_edit = QLineEdit(tag["key"].upper() if tag else "")
        self.key_edit.setMaxLength(1)
        self.key_edit.setValidator(QRegularExpressionValidator(QRegularExpression("[A-Za-z]")))
        self.name_edit = QLineEdit(tag["name"] if tag else "")
        self.letter_edit = QLineEdit(tag["letter"] if tag else "")
        self.letter_edit.setMaxLength(2)
        self.color_button = QPushButton()
        self.color_button.clicked.connect(self.pick_color)
        self.update_swatch()
        form.addRow(tr("tag_key"), self.key_edit)
        form.addRow(tr("tag_name"), self.name_edit)
        form.addRow(tr("tag_letter"), self.letter_edit)
        form.addRow(tr("tag_color"), self.color_button)
        hint = QLabel(tr("tag_key_hint"))
        hint.setObjectName("Hint")
        hint.setWordWrap(True)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        ok = QPushButton(tr("ok"))
        ok.setObjectName("Primary")
        ok.clicked.connect(self.validate)
        cancel = QPushButton(tr("cancel"))
        cancel.clicked.connect(self.reject)
        buttons.addWidget(cancel)
        buttons.addWidget(ok)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(hint)
        layout.addLayout(buttons)
        self.resize(420, 260)

    def update_swatch(self):
        self.color_button.setText(self.color)
        self.color_button.setStyleSheet("background-color: %s; color: #ffffff; font-weight: 600;" % self.color)

    def pick_color(self):
        chosen = QColorDialog.getColor(QColor(self.color), self, tr("tag_color"))
        if chosen.isValid():
            self.color = chosen.name()
            self.update_swatch()

    def validate(self):
        key = self.key_edit.text().strip().lower()
        name = self.name_edit.text().strip()
        if not key or not name:
            info_box(self, tr("tag_edit_title"), tr("tag_need_fields"), QMessageBox.Icon.Warning)
            return
        if key in self.existing_keys:
            info_box(self, tr("tag_edit_title"), tr("tag_key_taken"), QMessageBox.Icon.Warning)
            return
        self.accept()

    def values(self):
        key = self.key_edit.text().strip().lower()
        letter = self.letter_edit.text().strip() or key.upper()
        return key, self.name_edit.text().strip(), letter, self.color, self.old_key


class SettingsDialog(QDialog):
    def __init__(self, win):
        super().__init__(win)
        self.win = win
        self.db = win.db
        self.custom_accent = self.db.get("accent_color") or ""
        self.setWindowTitle(tr("settings_title"))
        self.resize(680, 580)
        tabs = QTabWidget()
        tabs.addTab(self.general_tab(), tr("tab_general"))
        tabs.addTab(self.appearance_tab(), tr("tab_appearance"))
        tabs.addTab(self.tags_tab(), tr("tab_tags"))
        tabs.addTab(self.backup_tab(), tr("tab_backup"))
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        save = QPushButton(tr("save"))
        save.setObjectName("Primary")
        save.clicked.connect(self.save_and_close)
        cancel = QPushButton(tr("cancel"))
        cancel.clicked.connect(self.reject)
        buttons.addWidget(cancel)
        buttons.addWidget(save)
        layout = QVBoxLayout(self)
        layout.addWidget(tabs)
        layout.addLayout(buttons)

    def general_tab(self):
        page = QWidget()
        form = QFormLayout(page)
        form.setVerticalSpacing(14)
        self.language = QComboBox()
        for code, name in LANGUAGES.items():
            self.language.addItem(name, code)
        self.language.setCurrentIndex(max(0, self.language.findData(self.db.get("language"))))
        self.seek = QSpinBox()
        self.seek.setRange(1, 600)
        self.seek.setSuffix(" " + tr("seconds_short"))
        self.seek.setValue(int(self.db.get("seek_step")))
        self.vol_step = QSpinBox()
        self.vol_step.setRange(1, 50)
        self.vol_step.setSuffix(" %")
        self.vol_step.setValue(int(self.db.get("volume_step")))
        self.ask_resume = QCheckBox(tr("set_ask_resume"))
        self.ask_resume.setChecked(bool(self.db.get("ask_resume")))
        self.ask_comment = QCheckBox(tr("set_ask_comment"))
        self.ask_comment.setChecked(bool(self.db.get("ask_bookmark_comment")))
        self.autoplay = QCheckBox(tr("set_autoplay"))
        self.autoplay.setChecked(bool(self.db.get("autoplay_next")))
        self.scan_interval = QSpinBox()
        self.scan_interval.setRange(10, 3600)
        self.scan_interval.setSuffix(" " + tr("seconds_short"))
        self.scan_interval.setValue(int(self.db.get("scan_interval")))
        self.auto_backup = QCheckBox(tr("set_auto_backup"))
        self.auto_backup.setChecked(bool(self.db.get("auto_backup")))
        form.addRow(tr("set_language"), self.language)
        form.addRow(tr("set_seek_step"), self.seek)
        form.addRow(tr("set_volume_step"), self.vol_step)
        form.addRow("", self.ask_resume)
        form.addRow("", self.ask_comment)
        form.addRow("", self.autoplay)
        form.addRow(tr("set_scan_interval"), self.scan_interval)
        form.addRow("", self.auto_backup)
        return page

    def appearance_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(8)

        self.custom_themes = copy.deepcopy(self.db.get("custom_themes") or {})
        self.overrides = copy.deepcopy(self.db.get("theme_overrides") or {})
        self.custom_icons = copy.deepcopy(self.db.get("custom_icons") or {})
        self.cur_theme_key = self.db.get("theme") or "indigo_night"
        self.cur_layout = self.db.get("layout_style") or "studio"
        self.cur_track_view = self.db.get("track_view") or "auto"
        self.cur_icon_pack = self.db.get("icon_pack") or "auto"
        self.cur_prefix = self.db.get("playing_prefix") or "\u25B6  "
        self.cur_font_size = int(self.db.get("font_size") or 13)
        self.cur_density = self.db.get("density") or "comfortable"
        self.syncing_ui = False

        top_bar = QHBoxLayout()
        self.theme_combo = QComboBox()
        self.theme_combo.currentIndexChanged.connect(self.on_theme_selected)
        top_bar.addWidget(QLabel(tr("set_theme")))
        top_bar.addWidget(self.theme_combo, 1)

        btn_wizard = QPushButton("\u2728 " + tr("btn_theme_wizard"))
        btn_wizard.clicked.connect(self.open_wizard)
        btn_mixer = QPushButton("\U0001F3A8 " + tr("btn_theme_mixer"))
        btn_mixer.clicked.connect(self.open_mixer)
        top_bar.addWidget(btn_wizard)
        top_bar.addWidget(btn_mixer)
        layout.addLayout(top_bar)

        actions_bar = QHBoxLayout()
        btn_save_new = QPushButton(tr("btn_save_theme"))
        btn_save_new.clicked.connect(self.save_as_new_theme)
        self.btn_update_theme = QPushButton(tr("btn_update_theme"))
        self.btn_update_theme.clicked.connect(self.update_current_custom_theme)
        self.btn_delete_theme = QPushButton(tr("btn_delete_theme"))
        self.btn_delete_theme.setObjectName("Danger")
        self.btn_delete_theme.clicked.connect(self.delete_custom_theme)
        btn_exp = QPushButton(tr("btn_export_theme"))
        btn_exp.clicked.connect(self.export_theme_file)
        btn_imp = QPushButton(tr("btn_import_theme"))
        btn_imp.clicked.connect(self.import_theme_file)
        btn_reset_ov = QPushButton(tr("btn_reset_overrides"))
        btn_reset_ov.clicked.connect(self.reset_overrides)
        for b in (btn_save_new, self.btn_update_theme, self.btn_delete_theme, btn_exp, btn_imp, btn_reset_ov):
            actions_bar.addWidget(b)
        layout.addLayout(actions_bar)

        prev_head = QHBoxLayout()
        prev_lbl = QLabel(tr("preview_title"))
        prev_lbl.setObjectName("Muted")
        self.live_window_chk = QCheckBox(tr("live_preview_window"))
        self.live_window_chk.setChecked(True)
        self.live_window_chk.toggled.connect(lambda on: self.emit_live_preview() if on else self.win.apply_appearance())
        prev_head.addWidget(prev_lbl)
        prev_head.addStretch(1)
        prev_head.addWidget(self.live_window_chk)
        layout.addLayout(prev_head)

        self.preview = ThemePreviewWidget()
        layout.addWidget(self.preview)

        sub_tabs = QTabWidget()
        sub_tabs.addTab(self._studio_structure_tab(), tr("studio_tab_structure"))
        sub_tabs.addTab(self._studio_colors_tab(), tr("studio_tab_colors"))
        sub_tabs.addTab(self._studio_shapes_tab(), tr("studio_tab_shapes"))
        sub_tabs.addTab(self._studio_icons_tab(), tr("studio_tab_icons"))
        layout.addWidget(sub_tabs, 1)

        self.reload_theme_combo()
        self.sync_controls_from_state()
        return page

    def _studio_structure_tab(self):
        w = QWidget()
        form = QFormLayout(w)
        self.layout_combo = QComboBox()
        for key in ("studio", "modern_cards", "minimal_zen", "retro_deck"):
            self.layout_combo.addItem(tr("layout_" + key), key)
        self.layout_combo.currentIndexChanged.connect(self.on_structure_changed)

        self.track_view_combo = QComboBox()
        for vk in ("auto", "table", "cards", "compact"):
            self.track_view_combo.addItem(tr("track_view_" + vk), vk)
        self.track_view_combo.currentIndexChanged.connect(self.on_structure_changed)

        self.density_combo = QComboBox()
        for d in ("compact", "comfortable", "spacious"):
            self.density_combo.addItem(tr("density_" + d), d)
        self.density_combo.currentIndexChanged.connect(self.on_structure_changed)

        self.prefix_edit = QLineEdit()
        self.prefix_edit.setMaxLength(12)
        self.prefix_edit.textChanged.connect(self.on_structure_changed)

        self.sidebar_w_spin = QSpinBox()
        self.sidebar_w_spin.setRange(140, 360)
        self.sidebar_w_spin.setSuffix(" px")
        self.sidebar_w_spin.valueChanged.connect(lambda v: self.set_override("sidebar_width", v))

        self.details_w_spin = QSpinBox()
        self.details_w_spin.setRange(260, 620)
        self.details_w_spin.setSuffix(" px")
        self.details_w_spin.valueChanged.connect(lambda v: self.set_override("details_width", v))

        note = QLabel(tr("layout_restart_note"))
        note.setObjectName("Hint")
        note.setWordWrap(True)

        form.addRow(tr("set_layout"), self.layout_combo)
        form.addRow(tr("set_track_view"), self.track_view_combo)
        form.addRow(tr("set_density"), self.density_combo)
        form.addRow(tr("set_playing_prefix"), self.prefix_edit)
        form.addRow(tr("set_sidebar_width"), self.sidebar_w_spin)
        form.addRow(tr("set_details_width"), self.details_w_spin)
        form.addRow("", note)
        return w

    def _studio_colors_tab(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        v = QVBoxLayout(inner)

        top = QHBoxLayout()
        self.is_light_chk = QCheckBox(tr("set_is_light"))
        self.is_light_chk.toggled.connect(lambda on: self.set_override("is_light", on))
        self.accent_reset_btn = QPushButton(tr("btn_theme_default"))
        self.accent_reset_btn.clicked.connect(self.reset_accent)
        top.addWidget(self.is_light_chk, 1)
        top.addWidget(self.accent_reset_btn)
        v.addLayout(top)

        grid = QGridLayout()
        self.color_buttons = {}
        for idx, (ck, label_key) in enumerate(COLOR_FIELDS):
            btn = QPushButton()
            btn.clicked.connect(lambda _=False, k=ck: self.pick_theme_color(k))
            self.color_buttons[ck] = btn
            r, c = divmod(idx, 2)
            grid.addWidget(QLabel(tr(label_key)), r, c * 2)
            grid.addWidget(btn, r, c * 2 + 1)
        v.addLayout(grid)
        v.addStretch(1)
        scroll.setWidget(inner)
        return scroll

    def _studio_shapes_tab(self):
        w = QWidget()
        form = QFormLayout(w)

        font_row = QHBoxLayout()
        self.font_picker = QFontComboBox()
        self.font_picker.currentFontChanged.connect(
            lambda font: self.font_family_edit.setText('"%s", "Tahoma", sans-serif' % font.family()) if not self.syncing_ui else None
        )
        self.font_family_edit = QLineEdit()
        self.font_family_edit.textChanged.connect(lambda txt: self.set_override("font_family", txt.strip()) if txt.strip() else None)
        font_row.addWidget(self.font_picker)
        font_row.addWidget(self.font_family_edit, 1)

        self.font_spin = QSpinBox()
        self.font_spin.setRange(11, 17)
        self.font_spin.setSuffix(" px")
        self.font_spin.valueChanged.connect(self.on_structure_changed)

        self.radius_spin = QSpinBox()
        self.radius_spin.setRange(0, 28)
        self.radius_spin.setSuffix(" px")
        self.radius_spin.valueChanged.connect(lambda v: self.set_override("radius", v))

        self.btn_radius_spin = QSpinBox()
        self.btn_radius_spin.setRange(0, 24)
        self.btn_radius_spin.setSuffix(" px")
        self.btn_radius_spin.valueChanged.connect(lambda v: self.set_override("btn_radius", v))

        play_row = QHBoxLayout()
        self.play_w_spin = QSpinBox()
        self.play_w_spin.setRange(32, 80)
        self.play_w_spin.valueChanged.connect(lambda v: self.set_override("play_w", v))
        self.play_h_spin = QSpinBox()
        self.play_h_spin.setRange(32, 80)
        self.play_h_spin.valueChanged.connect(lambda v: self.set_override("play_h", v))
        self.play_r_spin = QSpinBox()
        self.play_r_spin.setRange(0, 40)
        self.play_r_spin.valueChanged.connect(lambda v: self.set_override("play_radius", v))
        play_row.addWidget(QLabel("W"))
        play_row.addWidget(self.play_w_spin)
        play_row.addWidget(QLabel("H"))
        play_row.addWidget(self.play_h_spin)
        play_row.addWidget(QLabel("R"))
        play_row.addWidget(self.play_r_spin)
        for label, pw, ph, pr in (
            (tr("play_shape_circle"), 48, 48, 24),
            (tr("play_shape_squircle"), 48, 48, 12),
            (tr("play_shape_pill"), 62, 42, 21),
            (tr("play_shape_sharp"), 54, 40, 0),
        ):
            pb = QPushButton(label)
            pb.clicked.connect(lambda _=False, a=pw, b=ph, c=pr: self.apply_play_preset(a, b, c))
            play_row.addWidget(pb)

        self.border_w_spin = QSpinBox()
        self.border_w_spin.setRange(0, 4)
        self.border_w_spin.setSuffix(" px")
        self.border_w_spin.valueChanged.connect(lambda v: self.set_override("border_w", v))

        self.slider_h_spin = QSpinBox()
        self.slider_h_spin.setRange(2, 14)
        self.slider_h_spin.setSuffix(" px")
        self.slider_h_spin.valueChanged.connect(lambda v: self.set_override("slider_h", v))

        form.addRow(tr("set_font_family"), font_row)
        form.addRow(tr("set_font_size"), self.font_spin)
        form.addRow(tr("set_radius"), self.radius_spin)
        form.addRow(tr("set_btn_radius"), self.btn_radius_spin)
        form.addRow(tr("set_play_size"), play_row)
        form.addRow(tr("set_border_w"), self.border_w_spin)
        form.addRow(tr("set_slider_h"), self.slider_h_spin)
        return w

    def _studio_icons_tab(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        v = QVBoxLayout(inner)

        top = QHBoxLayout()
        self.icon_pack_combo = QComboBox()
        for pk in ("auto", "studio", "modern_cards", "minimal_zen", "retro_deck", "classic_symbols"):
            self.icon_pack_combo.addItem(tr("pack_" + pk), pk)
        self.icon_pack_combo.currentIndexChanged.connect(self.on_icon_pack_changed)
        btn_reset_ic = QPushButton(tr("btn_reset_icons"))
        btn_reset_ic.clicked.connect(self.reset_custom_icons)
        top.addWidget(QLabel(tr("set_icon_pack")))
        top.addWidget(self.icon_pack_combo, 1)
        top.addWidget(btn_reset_ic)
        v.addLayout(top)

        grid = QGridLayout()
        self.icon_edits = {}
        for idx, ik in enumerate(ICON_KEYS):
            ed = QLineEdit()
            ed.setMaxLength(12)
            ed.textChanged.connect(lambda val, k=ik: self.on_icon_edited(k, val))
            self.icon_edits[ik] = ed
            r, c = divmod(idx, 2)
            grid.addWidget(QLabel(tr("ic_" + ik)), r, c * 2)
            grid.addWidget(ed, r, c * 2 + 1)
        v.addLayout(grid)
        v.addStretch(1)
        scroll.setWidget(inner)
        return scroll

    def _all_theme_entries(self):
        entries = [(k, "%s (%s)" % (tr("theme_" + k), tr("theme_group_builtin")), d) for k, d in THEMES.items()]
        for k, d in self.custom_themes.items():
            entries.append((k, "%s (%s)" % (d.get("name", k), tr("theme_group_custom")), d))
        return entries

    def reload_theme_combo(self):
        self.syncing_ui = True
        self.theme_combo.clear()
        for k, label, _ in self._all_theme_entries():
            self.theme_combo.addItem(label, k)
        idx = self.theme_combo.findData(self.cur_theme_key)
        self.theme_combo.setCurrentIndex(max(0, idx))
        is_custom = self.cur_theme_key in self.custom_themes
        self.btn_update_theme.setEnabled(is_custom)
        self.btn_delete_theme.setEnabled(is_custom)
        self.syncing_ui = False

    def effective_theme(self):
        return resolve_theme(self.cur_theme_key, self.custom_themes, self.overrides)

    def sync_controls_from_state(self):
        self.syncing_ui = True
        t = self.effective_theme()
        self.layout_combo.setCurrentIndex(max(0, self.layout_combo.findData(self.cur_layout)))
        self.track_view_combo.setCurrentIndex(max(0, self.track_view_combo.findData(self.cur_track_view)))
        self.density_combo.setCurrentIndex(max(0, self.density_combo.findData(self.cur_density)))
        self.prefix_edit.setText(self.cur_prefix)
        self.sidebar_w_spin.setValue(int(t.get("sidebar_width", 210)))
        self.details_w_spin.setValue(int(t.get("details_width", 380)))

        self.is_light_chk.setChecked(bool(t.get("is_light", False)))
        for ck, btn in self.color_buttons.items():
            val = self.custom_accent if (ck == "accent" and self.custom_accent) else t.get(ck, "#000000")
            c = QColor(val)
            lum = 0.299 * c.red() + 0.587 * c.green() + 0.114 * c.blue()
            fg = "#0f172a" if lum > 150 else "#ffffff"
            btn.setText(val)
            btn.setStyleSheet(f"background-color:{val}; color:{fg}; font-weight:600;")

        self.font_family_edit.setText(t.get("font_family", '"Segoe UI", sans-serif'))
        self.font_spin.setValue(int(self.cur_font_size))
        self.radius_spin.setValue(int(t.get("radius", 12)))
        self.btn_radius_spin.setValue(int(t.get("btn_radius", 8)))
        self.play_w_spin.setValue(int(t.get("play_w", 48)))
        self.play_h_spin.setValue(int(t.get("play_h", 48)))
        self.play_r_spin.setValue(int(t.get("play_radius", 24)))
        self.border_w_spin.setValue(int(t.get("border_w", 1)))
        self.slider_h_spin.setValue(int(t.get("slider_h", 6)))

        self.icon_pack_combo.setCurrentIndex(max(0, self.icon_pack_combo.findData(self.cur_icon_pack)))
        resolved_ic = resolve_icons(self.cur_layout, self.cur_icon_pack, self.custom_icons, t)
        for ik, ed in self.icon_edits.items():
            ed.setText(resolved_ic.get(ik, ""))

        is_custom = self.cur_theme_key in self.custom_themes
        self.btn_update_theme.setEnabled(is_custom)
        self.btn_delete_theme.setEnabled(is_custom)
        self.syncing_ui = False
        self.emit_live_preview()

    def on_theme_selected(self):
        if self.syncing_ui:
            return
        self.cur_theme_key = self.theme_combo.currentData()
        self.overrides = {}
        self.custom_accent = ""
        if self.cur_theme_key in self.custom_themes:
            ct = self.custom_themes[self.cur_theme_key]
            if ct.get("layout_style"):
                self.cur_layout = ct["layout_style"]
            if ct.get("track_view"):
                self.cur_track_view = ct["track_view"]
            if ct.get("icon_pack"):
                self.cur_icon_pack = ct["icon_pack"]
            if ct.get("playing_prefix"):
                self.cur_prefix = ct["playing_prefix"]
            if ct.get("font_size"):
                self.cur_font_size = int(ct["font_size"])
            if ct.get("density"):
                self.cur_density = ct["density"]
            self.custom_icons = copy.deepcopy(ct.get("custom_icons") or {})
        else:
            self.cur_icon_pack = "auto"
            self.custom_icons = {}
        self.sync_controls_from_state()

    def on_structure_changed(self, *_):
        if self.syncing_ui:
            return
        self.cur_layout = self.layout_combo.currentData()
        self.cur_track_view = self.track_view_combo.currentData()
        self.cur_density = self.density_combo.currentData()
        self.cur_prefix = self.prefix_edit.text() or "\u25B6  "
        self.cur_font_size = self.font_spin.value()
        self.emit_live_preview()

    def set_override(self, key, val):
        if self.syncing_ui:
            return
        self.overrides[key] = val
        self.emit_live_preview()

    def apply_play_preset(self, pw, ph, pr):
        self.syncing_ui = True
        self.play_w_spin.setValue(pw)
        self.play_h_spin.setValue(ph)
        self.play_r_spin.setValue(pr)
        self.syncing_ui = False
        self.overrides["play_w"] = pw
        self.overrides["play_h"] = ph
        self.overrides["play_radius"] = pr
        self.emit_live_preview()

    def pick_theme_color(self, key):
        t = self.effective_theme()
        start = self.custom_accent if (key == "accent" and self.custom_accent) else t.get(key, "#000000")
        chosen = QColorDialog.getColor(QColor(start), self, tr("color_" + key))
        if not chosen.isValid():
            return
        hex_col = chosen.name()
        if key == "accent":
            self.custom_accent = ""
        self.overrides[key] = hex_col
        self.sync_controls_from_state()

    def reset_accent(self):
        self.custom_accent = ""
        self.overrides.pop("accent", None)
        self.overrides.pop("accent2", None)
        self.sync_controls_from_state()

    def on_icon_pack_changed(self):
        if self.syncing_ui:
            return
        self.cur_icon_pack = self.icon_pack_combo.currentData()
        self.custom_icons = {}
        self.sync_controls_from_state()

    def on_icon_edited(self, key, val):
        if self.syncing_ui:
            return
        self.custom_icons[key] = val
        self.emit_live_preview()

    def reset_custom_icons(self):
        self.custom_icons = {}
        self.sync_controls_from_state()

    def reset_overrides(self):
        self.overrides = {}
        self.custom_accent = ""
        self.custom_icons = {}
        self.sync_controls_from_state()

    def emit_live_preview(self):
        t = self.effective_theme()
        self.preview.update_preview(
            t,
            layout_style=self.cur_layout,
            track_view=self.cur_track_view,
            icon_pack=self.cur_icon_pack,
            custom_icons=self.custom_icons,
            font_size=self.cur_font_size,
            density=self.cur_density,
            custom_accent=self.custom_accent,
            playing_prefix=self.cur_prefix,
        )
        if self.live_window_chk.isChecked():
            self.win.apply_preview_config({
                "theme": self.cur_theme_key,
                "custom_themes": self.custom_themes,
                "theme_overrides": self.overrides,
                "accent_color": self.custom_accent,
                "font_size": self.cur_font_size,
                "density": self.cur_density,
                "layout_style": self.cur_layout,
                "track_view": self.cur_track_view,
                "icon_pack": self.cur_icon_pack,
                "custom_icons": self.custom_icons,
            })

    def _build_full_theme_snapshot(self, name):
        t = self.effective_theme()
        if self.custom_accent:
            t["accent"] = self.custom_accent
            t["accent2"] = self.custom_accent
        t["name"] = name
        t["layout_style"] = self.cur_layout
        t["track_view"] = self.cur_track_view
        t["icon_pack"] = self.cur_icon_pack
        t["custom_icons"] = copy.deepcopy(self.custom_icons)
        t["playing_prefix"] = self.cur_prefix
        t["font_size"] = self.cur_font_size
        t["density"] = self.cur_density
        return t

    def save_as_new_theme(self):
        name = ask_text(self, tr("btn_save_theme"), tr("theme_new_name"))
        if not name or not name.strip():
            return
        name = name.strip()
        key = "custom_" + datetime.now().strftime("%Y%m%d_%H%M%S")
        self.custom_themes[key] = self._build_full_theme_snapshot(name)
        self.cur_theme_key = key
        self.overrides = {}
        self.custom_accent = ""
        self.reload_theme_combo()
        self.sync_controls_from_state()
        info_box(self, tr("btn_save_theme"), tr("theme_saved_msg", name=name))

    def update_current_custom_theme(self):
        if self.cur_theme_key not in self.custom_themes:
            return
        name = self.custom_themes[self.cur_theme_key].get("name", self.cur_theme_key)
        self.custom_themes[self.cur_theme_key] = self._build_full_theme_snapshot(name)
        self.overrides = {}
        self.custom_accent = ""
        self.sync_controls_from_state()
        info_box(self, tr("btn_update_theme"), tr("theme_saved_msg", name=name))

    def delete_custom_theme(self):
        if self.cur_theme_key not in self.custom_themes:
            return
        name = self.custom_themes[self.cur_theme_key].get("name", self.cur_theme_key)
        if not confirm(self, tr("btn_delete_theme"), tr("theme_delete_confirm", name=name)):
            return
        del self.custom_themes[self.cur_theme_key]
        self.cur_theme_key = "indigo_night"
        self.overrides = {}
        self.reload_theme_combo()
        self.sync_controls_from_state()

    def open_mixer(self):
        dlg = ThemeMixerDialog(self, self._all_theme_entries(), {"theme": self.cur_theme_key})
        if dlg.exec() == QDialog.DialogCode.Accepted:
            m = dlg.mixed_result()
            self.cur_layout = m.pop("layout_style", self.cur_layout)
            self.cur_track_view = m.pop("track_view", self.cur_track_view)
            self.cur_icon_pack = m.pop("icon_pack", self.cur_icon_pack)
            self.custom_icons = m.pop("custom_icons", {})
            self.overrides = m
            self.custom_accent = ""
            self.sync_controls_from_state()

    def open_wizard(self):
        dlg = ThemeWizardDialog(self, self._all_theme_entries())
        if dlg.exec() == QDialog.DialogCode.Accepted:
            res = dlg.build_result()
            key = "custom_" + datetime.now().strftime("%Y%m%d_%H%M%S")
            self.custom_themes[key] = res
            self.cur_theme_key = key
            self.overrides = {}
            self.custom_accent = ""
            self.cur_layout = res.get("layout_style", self.cur_layout)
            self.cur_track_view = res.get("track_view", "auto")
            self.cur_icon_pack = res.get("icon_pack", "studio")
            self.custom_icons = copy.deepcopy(res.get("custom_icons") or {})
            self.cur_prefix = res.get("playing_prefix", "\u25B6  ")
            self.cur_font_size = int(res.get("font_size", 13))
            self.cur_density = res.get("density", "comfortable")
            self.reload_theme_combo()
            self.sync_controls_from_state()

    def export_theme_file(self):
        name = self.custom_themes[self.cur_theme_key].get("name", self.cur_theme_key) if self.cur_theme_key in self.custom_themes else self.cur_theme_key
        snap = self._build_full_theme_snapshot(name)
        path, _ = QFileDialog.getSaveFileName(self, tr("btn_export_theme"), "%s.theme.json" % name, "Theme JSON (*.json)")
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as fh:
                json.dump({"app_theme": "AudioNotesPlayer", "theme": snap}, fh, ensure_ascii=False, indent=2)
        except OSError as error:
            info_box(self, tr("btn_export_theme"), str(error), QMessageBox.Icon.Warning)

    def import_theme_file(self):
        path, _ = QFileDialog.getOpenFileName(self, tr("btn_import_theme"), "", "Theme JSON (*.json)")
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as fh:
                payload = json.load(fh)
            if payload.get("app_theme") != "AudioNotesPlayer" or not isinstance(payload.get("theme"), dict):
                raise ValueError("invalid")
        except (OSError, ValueError):
            info_box(self, tr("btn_import_theme"), tr("theme_import_bad"), QMessageBox.Icon.Warning)
            return
        t = payload["theme"]
        key = "custom_" + datetime.now().strftime("%Y%m%d_%H%M%S")
        self.custom_themes[key] = t
        self.cur_theme_key = key
        self.overrides = {}
        self.custom_accent = ""
        self.cur_layout = t.get("layout_style", self.cur_layout)
        self.cur_track_view = t.get("track_view", "auto")
        self.cur_icon_pack = t.get("icon_pack", "auto")
        self.custom_icons = copy.deepcopy(t.get("custom_icons") or {})
        self.cur_prefix = t.get("playing_prefix", "\u25B6  ")
        self.cur_font_size = int(t.get("font_size", 13))
        self.cur_density = t.get("density", "comfortable")
        self.reload_theme_combo()
        self.sync_controls_from_state()

    def tags_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        hint = QLabel(tr("tags_hint"))
        hint.setObjectName("Muted")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        self.tag_list = QListWidget()
        layout.addWidget(self.tag_list, 1)
        row = QHBoxLayout()
        add = QPushButton("\u2795 " + tr("tag_add"))
        add.clicked.connect(self.add_tag)
        edit = QPushButton("\u270F " + tr("tag_edit"))
        edit.clicked.connect(self.edit_tag)
        delete = QPushButton("\U0001F5D1 " + tr("tag_delete"))
        delete.setObjectName("Danger")
        delete.clicked.connect(self.delete_tag)
        row.addWidget(add)
        row.addWidget(edit)
        row.addWidget(delete)
        row.addStretch(1)
        layout.addLayout(row)
        self.reload_tags()
        return page

    def backup_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        info = QLabel(tr("backup_info"))
        info.setWordWrap(True)
        layout.addWidget(info)
        export = QPushButton("\U0001F4E4  " + tr("backup_export"))
        export.setObjectName("Primary")
        export.clicked.connect(self.win.export_backup)
        imp = QPushButton("\U0001F4E5  " + tr("backup_import"))
        imp.clicked.connect(self.import_backup)
        layout.addWidget(export)
        layout.addWidget(imp)
        where = QLabel(tr("backup_location", path=str(app_dir())))
        where.setObjectName("Hint")
        where.setWordWrap(True)
        where.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addSpacing(10)
        layout.addWidget(where)
        layout.addStretch(1)
        return page

    def import_backup(self):
        if self.win.import_backup():
            self.reject()

    def reload_tags(self):
        self.tag_list.clear()
        for d in self.db.tag_defs():
            item = QListWidgetItem(badge_icon(d["letter"], d["color"], 22), "Alt+%s    %s" % (d["key"].upper(), d["name"]))
            item.setData(Qt.ItemDataRole.UserRole, d["key"])
            self.tag_list.addItem(item)

    def selected_tag(self):
        item = self.tag_list.currentItem()
        if not item:
            return None
        key = item.data(Qt.ItemDataRole.UserRole)
        for d in self.db.tag_defs():
            if d["key"] == key:
                return d
        return None

    def existing_keys(self):
        return [d["key"] for d in self.db.tag_defs()] 

    def add_tag(self):
        dialog = TagEditDialog(self, self.existing_keys())
        if dialog.exec() == QDialog.DialogCode.Accepted:
            key, name, letter, color, old = dialog.values()
            self.db.save_tag(key, name, letter, color, None)
            self.reload_tags()

    def edit_tag(self):
        tag = self.selected_tag()
        if not tag:
            return
        dialog = TagEditDialog(self, self.existing_keys(), tag)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            key, name, letter, color, old = dialog.values()
            self.db.save_tag(key, name, letter, color, old)
            self.reload_tags()

    def delete_tag(self):
        tag = self.selected_tag()
        if not tag:
            return
        if confirm(self, tr("tag_delete"), tr("tag_delete_confirm", name=tag["name"])):
            self.db.delete_tag(tag["key"])
            self.reload_tags()

    def save_and_close(self):
        db = self.db
        db.set("language", self.language.currentData())
        db.set("seek_step", self.seek.value())
        db.set("volume_step", self.vol_step.value())
        db.set("ask_resume", self.ask_resume.isChecked())
        db.set("ask_bookmark_comment", self.ask_comment.isChecked())
        auto_next = self.autoplay.isChecked()
        db.set("autoplay_next", auto_next)
        if db.get("end_mode") != "repeat":
            db.set("end_mode", "next" if auto_next else "stop")
        db.set("scan_interval", self.scan_interval.value())
        db.set("auto_backup", self.auto_backup.isChecked())
        db.set("custom_themes", self.custom_themes)
        db.set("theme", self.cur_theme_key)
        db.set("theme_overrides", self.overrides)
        db.set("accent_color", self.custom_accent)
        db.set("layout_style", self.cur_layout)
        db.set("track_view", self.cur_track_view)
        db.set("font_size", self.cur_font_size)
        db.set("density", self.cur_density)
        db.set("icon_pack", self.cur_icon_pack)
        db.set("custom_icons", self.custom_icons)
        db.set("playing_prefix", self.cur_prefix)
        self.accept()
