THEMES = {
    "obsidian": {
        "name_en": "Obsidian Studio",
        "name_ar": "استوديو داكن (Obsidian)",
        "bg": "#111318",
        "sidebar": "#0D0F14",
        "surface": "#171A21",
        "card": "#1E222C",
        "input": "#13161D",
        "hover": "#252A36",
        "border": "#2A303E",
        "text": "#F1F3F9",
        "muted": "#8B93A7",
        "accent": "#5B7CFA",
        "danger": "#E05D6F",
        "success": "#2ECC8D",
        "warn": "#F2B94B",
    },
    "spotify": {
        "name_en": "Charcoal Green",
        "name_ar": "فحمي أخضر (Charcoal)",
        "bg": "#121212",
        "sidebar": "#0A0A0A",
        "surface": "#181818",
        "card": "#222222",
        "input": "#141414",
        "hover": "#2A2A2A",
        "border": "#303030",
        "text": "#FFFFFF",
        "muted": "#A3A3A3",
        "accent": "#1DB954",
        "danger": "#E35B66",
        "success": "#1DB954",
        "warn": "#F5B841",
    },
    "ocean": {
        "name_en": "Midnight Ocean",
        "name_ar": "محيط ليلي (Ocean)",
        "bg": "#0B111E",
        "sidebar": "#070C16",
        "surface": "#111A2D",
        "card": "#17233B",
        "input": "#0D1526",
        "hover": "#1E2D4C",
        "border": "#253659",
        "text": "#EDF2FA",
        "muted": "#8799BA",
        "accent": "#38BDF8",
        "danger": "#F46B7A",
        "success": "#34D399",
        "warn": "#FBBF24",
    },
    "espresso": {
        "name_en": "Warm Espresso",
        "name_ar": "دافئ (Espresso)",
        "bg": "#161415",
        "sidebar": "#110F10",
        "surface": "#1E1B1C",
        "card": "#272325",
        "input": "#181516",
        "hover": "#312C2E",
        "border": "#3A3437",
        "text": "#F5F0EC",
        "muted": "#A39891",
        "accent": "#E59A46",
        "danger": "#DF6464",
        "success": "#48BB78",
        "warn": "#ECC94B",
    },
}


def build_stylesheet(theme_key, custom_accent="", font_size=10, is_rtl=False):
    t = THEMES.get(theme_key, THEMES["obsidian"])
    accent = custom_accent if custom_accent else t["accent"]
    nav_align = "right" if is_rtl else "left"
    return f"""
    QWidget {{
        background-color: {t['bg']};
        color: {t['text']};
        font-family: "Segoe UI", "Tahoma", sans-serif;
        font-size: {font_size}pt;
    }}
    QMainWindow, QDialog {{
        background-color: {t['bg']};
    }}
    QFrame#Sidebar {{
        background-color: {t['sidebar']};
        border-right: 1px solid {t['border']};
        border-left: 1px solid {t['border']};
    }}
    QFrame#PlayerBar {{
        background-color: {t['surface']};
        border-top: 1px solid {t['border']};
    }}
    QFrame#InspectorDrawer {{
        background-color: {t['surface']};
        border-left: 1px solid {t['border']};
        border-right: 1px solid {t['border']};
    }}
    QFrame#ResumeBanner {{
        background-color: {t['card']};
        border: 1px solid {accent};
        border-radius: 10px;
    }}
    QLabel#MutedLabel {{
        color: {t['muted']};
        font-size: {max(8, font_size - 1)}pt;
    }}
    QLabel#SectionTitle {{
        color: {t['muted']};
        font-size: {max(8, font_size - 1)}pt;
        font-weight: 700;
        letter-spacing: 0.5px;
    }}
    QPushButton {{
        background-color: {t['card']};
        color: {t['text']};
        border: 1px solid {t['border']};
        border-radius: 8px;
        padding: 7px 14px;
        font-weight: 600;
    }}
    QPushButton:hover {{
        background-color: {t['hover']};
        border-color: {accent};
    }}
    QPushButton:pressed {{
        background-color: {t['surface']};
    }}
    QPushButton:checked {{
        background-color: {accent};
        color: #ffffff;
        border-color: {accent};
    }}
    QPushButton#NavBtn {{
        background-color: transparent;
        border: none;
        border-radius: 8px;
        padding: 9px 14px;
        text-align: {nav_align};
        color: {t['muted']};
        font-weight: 600;
    }}
    QPushButton#NavBtn:hover {{
        background-color: {t['hover']};
        color: {t['text']};
    }}
    QPushButton#NavBtn:checked {{
        background-color: {t['card']};
        color: {accent};
        border-left: 3px solid {accent};
    }}
    QPushButton#PrimaryBtn {{
        background-color: {accent};
        color: #ffffff;
        border: none;
        border-radius: 8px;
        padding: 7px 16px;
        font-weight: 700;
    }}
    QPushButton#PrimaryBtn:hover {{
        background-color: {t['hover']};
        border: 1px solid {accent};
        color: {t['text']};
    }}
    QPushButton#PlayCircleBtn {{
        background-color: {accent};
        color: #ffffff;
        border: none;
        border-radius: 19px;
        min-width: 78px;
        min-height: 38px;
        font-weight: 700;
    }}
    QPushButton#PlayCircleBtn:hover {{
        border: 2px solid #ffffff;
    }}
    QPushButton#SubtleBtn {{
        background-color: transparent;
        border: 1px solid {t['border']};
        color: {t['muted']};
        padding: 5px 10px;
        border-radius: 6px;
    }}
    QPushButton#SubtleBtn:hover {{
        color: {t['text']};
        border-color: {accent};
    }}
    QPushButton#DangerBtn {{
        background-color: transparent;
        border: 1px solid {t['border']};
        color: {t['danger']};
    }}
    QPushButton#DangerBtn:hover {{
        border-color: {t['danger']};
        background-color: {t['card']};
    }}
    QLineEdit, QPlainTextEdit, QComboBox, QSpinBox, QDateEdit {{
        background-color: {t['input']};
        color: {t['text']};
        border: 1px solid {t['border']};
        border-radius: 8px;
        padding: 7px 10px;
        selection-background-color: {accent};
    }}
    QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QSpinBox:focus, QDateEdit:focus {{
        border-color: {accent};
    }}
    QComboBox::drop-down {{
        border: none;
        width: 22px;
    }}
    QComboBox QAbstractItemView {{
        background-color: {t['card']};
        border: 1px solid {t['border']};
        selection-background-color: {accent};
    }}
    QTableWidget, QListWidget {{
        background-color: {t['surface']};
        alternate-background-color: {t['bg']};
        border: 1px solid {t['border']};
        border-radius: 10px;
        gridline-color: transparent;
        outline: none;
    }}
    QListWidget#SidebarList {{
        background-color: transparent;
        border: none;
    }}
    QListWidget::item {{
        padding: 7px 10px;
        border-radius: 6px;
        margin: 1px 0px;
    }}
    QTableWidget::item {{
        padding: 6px 10px;
    }}
    QTableWidget::item:selected, QListWidget::item:selected {{
        background-color: {t['hover']};
        color: {t['text']};
    }}
    QTableWidget::item:hover, QListWidget::item:hover {{
        background-color: {t['card']};
    }}
    QHeaderView::section {{
        background-color: {t['surface']};
        color: {t['muted']};
        border: none;
        border-bottom: 1px solid {t['border']};
        padding: 9px 10px;
        font-weight: 700;
    }}
    QGroupBox {{
        background-color: {t['card']};
        border: 1px solid {t['border']};
        border-radius: 10px;
        margin-top: 14px;
        padding: 14px 10px 10px 10px;
        font-weight: 700;
        color: {t['muted']};
    }}
    QGroupBox::title {{
        subcontrol-origin: margin;
        left: 12px;
        right: 12px;
        padding: 0 6px;
        color: {accent};
    }}
    QTabWidget::pane {{
        border: 1px solid {t['border']};
        border-radius: 8px;
        background-color: {t['surface']};
        padding: 8px;
    }}
    QTabBar::tab {{
        background-color: {t['card']};
        color: {t['muted']};
        padding: 8px 16px;
        border-top-left-radius: 6px;
        border-top-right-radius: 6px;
        margin-right: 4px;
    }}
    QTabBar::tab:selected {{
        background-color: {accent};
        color: #ffffff;
    }}
    QMenuBar {{
        background-color: {t['sidebar']};
        border-bottom: 1px solid {t['border']};
        padding: 2px 6px;
    }}
    QMenuBar::item:selected {{
        background-color: {t['hover']};
        border-radius: 5px;
    }}
    QMenu {{
        background-color: {t['card']};
        border: 1px solid {t['border']};
        border-radius: 8px;
        padding: 6px;
    }}
    QMenu::item {{
        padding: 7px 22px;
        border-radius: 5px;
    }}
    QMenu::item:selected {{
        background-color: {accent};
        color: #ffffff;
    }}
    QStatusBar {{
        background-color: {t['sidebar']};
        color: {t['muted']};
        border-top: 1px solid {t['border']};
    }}
    QSlider::groove:horizontal {{
        height: 5px;
        background: {t['border']};
        border-radius: 2px;
    }}
    QSlider::sub-page:horizontal {{
        background: {accent};
        border-radius: 2px;
    }}
    QSlider::handle:horizontal {{
        background: #ffffff;
        border: 2px solid {accent};
        width: 13px;
        height: 13px;
        margin: -5px 0;
        border-radius: 7px;
    }}
    QCheckBox::indicator {{
        width: 16px;
        height: 16px;
        border-radius: 4px;
        border: 1px solid {t['border']};
        background: {t['input']};
    }}
    QCheckBox::indicator:checked {{
        background: {accent};
        border-color: {accent};
    }}
    QScrollBar:vertical {{
        background: transparent;
        width: 8px;
    }}
    QScrollBar::handle:vertical {{
        background: {t['border']};
        border-radius: 4px;
        min-height: 24px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: {accent};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}
    """
