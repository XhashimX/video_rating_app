import os
import sys
import json
import shutil
import hashlib
import sqlite3
from datetime import datetime
from pathlib import Path

os.environ.setdefault("QT_MEDIA_BACKEND", "ffmpeg")

from PySide6.QtCore import Qt, QUrl, QTimer, QDate, QEvent, QFile, QFileSystemWatcher
from PySide6.QtGui import QColor, QAction, QFont, QPainter
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QStackedWidget,
    QTableWidget, QTableWidgetItem, QAbstractItemView, QHeaderView, QPushButton,
    QLabel, QLineEdit, QSlider, QComboBox, QPlainTextEdit, QGroupBox, QCheckBox,
    QDateEdit, QFileDialog, QMessageBox, QInputDialog, QSplitter, QDialog,
    QListWidget, QListWidgetItem, QStyle, QSpinBox, QFrame, QMenu, QFormLayout,
    QDialogButtonBox, QButtonGroup, QTabWidget, QColorDialog, QStyledItemDelegate,
    QStyleOptionViewItem, QSizePolicy
)
from mutagen import File as MutagenFile

AUDIO_EXT = {".mp3", ".m4a", ".opus", ".ogg", ".oga", ".wav", ".flac", ".aac", ".wma", ".mp4", ".m4b"}
APP_DIR = Path(os.environ.get("APPDATA", str(Path.home()))) / "AudioNotes"
DB_PATH = APP_DIR / "data.db"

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

TRANSLATIONS = {
    "en": {
        "app_title": "AudioNotes Studio",
        "nav_library": "Library",
        "nav_recent": "Recent",
        "nav_search": "Search",
        "nav_history": "History",
        "menu_backup": "Backup",
        "menu_export": "Export All Data...",
        "menu_import": "Import Backup...",
        "btn_open_play": "Open & Play",
        "btn_lang": "العربية",
        "btn_settings": "Settings",
        "btn_shortcuts": "Shortcuts",
        "saved_folders": "Saved Folders",
        "folder_all": "All Library",
        "folder_in_progress": "In Progress",
        "btn_add_folder_side": "+ Folder",
        "btn_rescan_folder": "Rescan",
        "btn_unsave_folder": "Remove Folder",
        "tags_filter": "Filter by Tag",
        "tag_all": "All",
        "filter_placeholder": "Search current list by name...",
        "btn_add_menu": "+ Add Audio",
        "btn_actions_menu": "Actions",
        "btn_add_files": "Add Files...",
        "btn_add_folder": "Add Folder...",
        "btn_rename": "Rename File",
        "btn_move": "Move to Folder...",
        "btn_relink": "Relocate Missing...",
        "btn_remove": "Remove from Library",
        "btn_delete_disk": "Delete File (Trash)",
        "ctx_play": "Play",
        "ctx_tags": "Tags",
        "col_name": "Name",
        "col_tags": "Tags",
        "col_duration": "Duration",
        "col_plays": "Plays",
        "col_last_played": "Last Played",
        "col_progress": "Stopped At / Progress",
        "col_added": "Added At",
        "col_status": "Status",
        "status_available": "Available",
        "status_missing": "Missing",
        "status_completed": "Completed",
        "recent_added": "Recently Added",
        "recent_last_played": "Recently Played",
        "recent_most_played": "Most Played",
        "recent_incomplete": "In Progress (Unfinished)",
        "search_placeholder": "Search file names, notes, and bookmark comments...",
        "btn_search": "Search",
        "scope_names": "File Names",
        "scope_notes": "Notes",
        "scope_marks": "Bookmarks",
        "date_range": "Within Date Range",
        "date_from": "From",
        "date_to": "To",
        "col_type": "Type",
        "col_file": "File",
        "col_text": "Text",
        "col_position": "Position",
        "col_date": "Date",
        "type_name": "File Name",
        "type_note": "Note",
        "type_mark": "Bookmark",
        "history_placeholder": "Filter history by text...",
        "history_current_only": "Current File Only",
        "btn_refresh": "Refresh",
        "btn_history_filters": "Action Filters",
        "col_action": "Action",
        "col_details": "Details",
        "history_hint": "Double-click any history row to play that audio.",
        "no_file": "No audio selected",
        "btn_play": "Play",
        "btn_pause": "Pause",
        "btn_mute": "Mute",
        "btn_unmute": "Unmute",
        "toggle_notes": "Notes (N)",
        "toggle_bookmarks": "Bookmarks",
        "toggle_options": "Options",
        "quick_bookmark": "+ Mark (B)",
        "drawer_title": "Audio Inspector",
        "box_note": "Audio Notes & Transcript",
        "note_placeholder": "Write notes or full transcript for this audio...",
        "btn_save_note": "Save Note",
        "btn_note_history": "Revisions",
        "note_no_saved": "No saved note yet",
        "note_last_edit": "Last edited: {date}",
        "box_bookmarks": "Bookmarks",
        "btn_add_mark": "Add (B)",
        "btn_edit_mark": "Edit",
        "btn_del_mark": "Delete",
        "col_time": "Time",
        "col_comment": "Comment",
        "box_options": "Playback & Timer Options",
        "lbl_end_mode": "When Finished:",
        "mode_stop": "Stop after audio",
        "mode_repeat": "Repeat same audio",
        "mode_next": "Play next audio",
        "lbl_sleep": "Sleep Timer:",
        "sleep_off": "Off",
        "sleep_mins": "{m} min",
        "sleep_end": "End of current audio",
        "sleep_remaining": "Stops in {t}",
        "sleep_after_track": "Stops after audio",
        "lbl_skip_step": "Skip Step (sec):",
        "resume_banner": "Last stopped in \"{name}\" at {pos} / {dur} ({pct}%)",
        "btn_resume_banner": "Resume {pos}",
        "btn_dismiss": "Dismiss",
        "resume_dialog_title": "Continue Listening?",
        "resume_dialog_body": "You stopped listening to:\n\"{name}\"\n\nPosition: {pos} / {dur} ({pct}%)\nWould you like to resume from where you left off?",
        "btn_resume_play": "Resume & Play",
        "btn_resume_load": "Open Paused",
        "btn_not_now": "Not Now",
        "dlg_note_history": "Note Revisions",
        "btn_restore_rev": "Restore This Version to Editor",
        "dlg_settings": "Settings & Appearance",
        "tab_set_general": "General",
        "tab_set_appearance": "Appearance",
        "tab_set_tags": "Tags",
        "set_language": "Language:",
        "set_skip": "Skip Forward/Backward (seconds):",
        "set_ask_resume": "Ask to resume last audio on startup",
        "set_theme": "Theme:",
        "set_accent": "Accent Color:",
        "btn_pick_color": "Choose Color...",
        "btn_reset_accent": "Theme Default",
        "set_font_size": "Font Size:",
        "set_density": "Table Spacing:",
        "density_compact": "Compact",
        "density_comfortable": "Comfortable",
        "density_spacious": "Spacious",
        "tag_col_badge": "Badge",
        "tag_col_name": "Meaning",
        "tag_col_shortcut": "Shortcut",
        "tag_col_color": "Color",
        "btn_tag_add": "+ New Tag",
        "btn_tag_edit": "Edit Tag",
        "btn_tag_del": "Delete Tag",
        "dlg_tag_title": "Tag Details",
        "lbl_tag_code": "Badge Letter(s) (e.g. C, F, T):",
        "lbl_tag_name": "Description (e.g. Continue):",
        "lbl_tag_shortcut": "Alt + Key (single letter A-Z):",
        "lbl_tag_color": "Badge Color:",
        "msg_tag_invalid": "Please enter a badge letter and a valid A-Z shortcut key (1/2 are reserved).",
        "msg_tag_dup": "A tag with this shortcut key already exists.",
        "msg_tag_toggled": "Tag [{code}] {state} on \"{name}\"",
        "tag_added": "added",
        "tag_removed": "removed",
        "dlg_shortcuts": "Keyboard Shortcuts",
        "sc_space": "Play / Pause",
        "sc_arrows": "Skip Backward / Forward",
        "sc_alt12": "Skip Backward / Forward (same as arrows)",
        "sc_12": "Volume Down / Volume Up",
        "sc_n": "Toggle Notes Drawer (EN: N / AR: ى)",
        "sc_m": "Mute / Unmute (EN: M / AR: ة)",
        "sc_b": "Quick-save Bookmark Immediately (EN: B / AR: لا)",
        "sc_alt_b": "Toggle Bookmarks Drawer",
        "sc_tag": "Toggle Tag [{code}] ({name})",
        "sc_esc": "Return Focus from Text Box to Player",
        "msg_notice": "Notice",
        "msg_select_first": "Please select an audio file from the list first.",
        "msg_open_first": "Please open an audio file first.",
        "msg_missing": "Missing File",
        "msg_missing_desc": "File not found at its path. Use 'Relocate Missing' first.",
        "msg_rename_title": "Rename File",
        "msg_rename_prompt": "New name (without extension):",
        "msg_invalid_name": "Invalid Name",
        "msg_invalid_chars": "Name cannot contain: \\ / : * ? \" < > |",
        "msg_exists": "Already Exists",
        "msg_exists_same": "A file with this name already exists in the same folder.",
        "msg_exists_target": "A file with the same name exists in the target folder.",
        "msg_failed": "Operation Failed",
        "msg_move_title": "Select Target Folder",
        "msg_confirm": "Confirm",
        "msg_remove_confirm": "Remove notes and bookmarks for \"{name}\" from the app?\n(The audio file on your computer will NOT be deleted.)",
        "msg_delete_disk_confirm": "Move \"{name}\" to Trash / Recycle Bin and remove its data from the app?",
        "msg_delete_perm_confirm": "Could not move to Trash. Permanently delete \"{name}\" from disk?",
        "msg_all_good": "All Good",
        "msg_no_missing": "No missing files found.",
        "msg_relocate_folder": "Select folder where missing files moved ({n} missing)",
        "msg_done": "Done",
        "msg_relocated_res": "Relinked {found} file(s), {left} still missing.",
        "msg_no_audio_folder": "No supported audio files found in this folder.",
        "msg_no_files": "No Files Found",
        "msg_pick_files": "Select Audio Files",
        "msg_pick_audio_play": "Open Audio File",
        "msg_pick_folder": "Select Folder",
        "msg_audio_filter": "Audio Files ({patterns});;All Files (*.*)",
        "msg_no_changes": "No changes to save.",
        "msg_note_saved": "Note saved.",
        "msg_no_revs": "No saved revisions for this note yet.",
        "msg_add_mark_title": "Save Bookmark",
        "msg_add_mark_prompt": "Comment at {time}:",
        "msg_bookmark_saved": "Bookmark saved at {time}.",
        "msg_edit_mark_title": "Edit Bookmark",
        "msg_edit_mark_prompt": "Comment:",
        "msg_del_mark_confirm": "Delete this bookmark?",
        "msg_search_empty": "Enter text to search or enable a date range.",
        "msg_search_count": "Results found: {n}",
        "msg_import_stats": "New -> Audios: {audios} | Bookmarks: {bookmarks} | Revisions: {revisions} | History: {history}",
        "msg_export_stats": "Exported -> Audios: {audios} | Bookmarks: {bookmarks} | Revisions: {note_revisions} | History: {history}",
        "msg_export_title": "Export Backup",
        "msg_import_title": "Import Backup",
        "msg_export_done": "Export Complete",
        "msg_import_done": "Import Complete",
        "msg_export_fail": "Export Failed",
        "msg_import_fail": "Import Failed",
        "msg_play_error": "Playback Error: {err}",
        "msg_added_stats": "New: {new} | Relinked: {relinked} | Existing: {existing} | Errors: {error}",
        "msg_rescanned": "Rescanned folder: {new} new file(s) added.",
        "msg_auto_detected": "Detected {new} new audio file(s) in saved folders.",
        "msg_sleep_done": "Sleep timer ended. Playback stopped.",
        "msg_invalid_backup": "This file is not a valid AudioNotes backup.",
        "act_add_file": "Add File",
        "act_relink": "Relink File",
        "act_play": "Play",
        "act_finish": "Finished",
        "act_save_note": "Save Note",
        "act_add_bookmark": "Add Bookmark",
        "act_edit_bookmark": "Edit Bookmark",
        "act_delete_bookmark": "Delete Bookmark",
        "act_rename": "Rename",
        "act_move": "Move File",
        "act_remove": "Remove from Library",
        "act_delete_disk": "Delete File",
        "act_backup": "Backup",
        "act_folder": "Save Folder",
        "act_tag": "Tag Update",
        "lbl_show_all_actions": "Show All",
        "lbl_hide_all_actions": "Hide All",
    },
    "ar": {
        "app_title": "AudioNotes Studio",
        "nav_library": "المكتبة",
        "nav_recent": "الأخيرة",
        "nav_search": "بحث",
        "nav_history": "السجل",
        "menu_backup": "نسخ احتياطي",
        "menu_export": "تصدير كل بيانات التطبيق...",
        "menu_import": "استيراد نسخة احتياطية...",
        "btn_open_play": "فتح وتشغيل",
        "btn_lang": "English",
        "btn_settings": "الإعدادات",
        "btn_shortcuts": "الاختصارات",
        "saved_folders": "المجلدات المحفوظة",
        "folder_all": "كل المكتبة",
        "folder_in_progress": "قيد الاستماع",
        "btn_add_folder_side": "+ مجلد",
        "btn_rescan_folder": "فحص",
        "btn_unsave_folder": "إزالة المجلد",
        "tags_filter": "تصفية بالوسم",
        "tag_all": "الكل",
        "filter_placeholder": "ابحث بالاسم في القائمة الحالية...",
        "btn_add_menu": "+ إضافة صوت",
        "btn_actions_menu": "إجراءات",
        "btn_add_files": "إضافة ملفات...",
        "btn_add_folder": "إضافة مجلد...",
        "btn_rename": "إعادة تسمية",
        "btn_move": "نقل إلى مجلد...",
        "btn_relink": "إعادة ربط المفقودة...",
        "btn_remove": "إزالة من المكتبة",
        "btn_delete_disk": "حذف الملف (سلة المهملات)",
        "ctx_play": "تشغيل",
        "ctx_tags": "الوسوم",
        "col_name": "الاسم",
        "col_tags": "الوسوم",
        "col_duration": "المدة",
        "col_plays": "التشغيل",
        "col_last_played": "آخر تشغيل",
        "col_progress": "توقف عند / التقدم",
        "col_added": "تاريخ الإضافة",
        "col_status": "الحالة",
        "status_available": "متاح",
        "status_missing": "مفقود",
        "status_completed": "مكتمل",
        "recent_added": "الأحدث إضافة",
        "recent_last_played": "الأحدث تشغيلاً",
        "recent_most_played": "الأكثر تشغيلاً",
        "recent_incomplete": "غير المكتملة (قيد الاستماع)",
        "search_placeholder": "ابحث في الأسماء والملاحظات وتعليقات العلامات...",
        "btn_search": "بحث",
        "scope_names": "أسماء الملفات",
        "scope_notes": "الملاحظات",
        "scope_marks": "العلامات",
        "date_range": "ضمن فترة زمنية",
        "date_from": "من",
        "date_to": "إلى",
        "col_type": "النوع",
        "col_file": "الملف",
        "col_text": "النص",
        "col_position": "الموضع",
        "col_date": "التاريخ",
        "type_name": "اسم الملف",
        "type_note": "ملاحظة",
        "type_mark": "علامة",
        "history_placeholder": "تصفية السجل بالنص...",
        "history_current_only": "الملف الحالي فقط",
        "btn_refresh": "تحديث",
        "btn_history_filters": "فلاتر الإجراءات",
        "col_action": "الإجراء",
        "col_details": "التفاصيل",
        "history_hint": "اضغط ضغطتين على أي صف في السجل لتشغيل الصوت.",
        "no_file": "لم يتم اختيار ملف",
        "btn_play": "تشغيل",
        "btn_pause": "إيقاف",
        "btn_mute": "كتم",
        "btn_unmute": "إلغاء الكتم",
        "toggle_notes": "الملاحظات (N)",
        "toggle_bookmarks": "العلامات",
        "toggle_options": "خيارات",
        "quick_bookmark": "+ لقطة (B)",
        "drawer_title": "تفاصيل الصوت",
        "box_note": "الملاحظة العامة والنص الكامل",
        "note_placeholder": "اكتب ملاحظاتك أو النص الكامل لهذا الصوت...",
        "btn_save_note": "حفظ الملاحظة",
        "btn_note_history": "سجل النسخ",
        "note_no_saved": "لا توجد ملاحظة محفوظة",
        "note_last_edit": "آخر تعديل: {date}",
        "box_bookmarks": "العلامات المرجعية",
        "btn_add_mark": "حفظ لقطة (B)",
        "btn_edit_mark": "تعديل",
        "btn_del_mark": "حذف",
        "col_time": "الوقت",
        "col_comment": "التعليق",
        "box_options": "خيارات التشغيل والمؤقت",
        "lbl_end_mode": "عند انتهاء الصوت:",
        "mode_stop": "التوقف بعد الصوت",
        "mode_repeat": "إعادة نفس الصوت",
        "mode_next": "تشغيل الصوت التالي",
        "lbl_sleep": "مؤقت الإيقاف:",
        "sleep_off": "متوقف",
        "sleep_mins": "{m} دقيقة",
        "sleep_end": "نهاية الصوت الحالي",
        "sleep_remaining": "يتوقف خلال {t}",
        "sleep_after_track": "يتوقف بعد الصوت",
        "lbl_skip_step": "مقدار القفز (ثانية):",
        "resume_banner": "توقفت آخر مرة في «{name}» عند {pos} / {dur} ({pct}%)",
        "btn_resume_banner": "أكمل من {pos}",
        "btn_dismiss": "إخفاء",
        "resume_dialog_title": "هل تريد إكمال الاستماع؟",
        "resume_dialog_body": "توقفت آخر مرة عند:\n«{name}»\n\nالموضع الدقيق: {pos} / {dur} ({pct}%)\nهل تريد أن تكمل من حيث توقفت؟",
        "btn_resume_play": "إكمال وتشغيل",
        "btn_resume_load": "فتح بدون تشغيل",
        "btn_not_now": "ليس الآن",
        "dlg_note_history": "سجل الملاحظة",
        "btn_restore_rev": "استرجاع هذه النسخة في المحرر",
        "dlg_settings": "الإعدادات والمظهر",
        "tab_set_general": "عام",
        "tab_set_appearance": "المظهر والألوان",
        "tab_set_tags": "الوسوم",
        "set_language": "اللغة:",
        "set_skip": "مقدار التقديم والتأخير (بالثواني):",
        "set_ask_resume": "سؤالي عند فتح البرنامج لإكمال آخر صوت",
        "set_theme": "السمة (Theme):",
        "set_accent": "اللون الأساسي:",
        "btn_pick_color": "اختيار لون...",
        "btn_reset_accent": "لون السمة الافتراضي",
        "set_font_size": "حجم الخط:",
        "set_density": "تباعد الجداول:",
        "density_compact": "مضغوط",
        "density_comfortable": "مريح",
        "density_spacious": "واسع",
        "tag_col_badge": "الرمز",
        "tag_col_name": "المعنى",
        "tag_col_shortcut": "الاختصار",
        "tag_col_color": "اللون",
        "btn_tag_add": "+ وسم جديد",
        "btn_tag_edit": "تعديل الوسم",
        "btn_tag_del": "حذف الوسم",
        "dlg_tag_title": "بيانات الوسم",
        "lbl_tag_code": "حرف الوسم (مثل C أو F أو T):",
        "lbl_tag_name": "الوصف (اختياري للمعنى):",
        "lbl_tag_shortcut": "اختصار Alt + حرف (A-Z):",
        "lbl_tag_color": "لون الوسم:",
        "msg_tag_invalid": "أدخل حرف الوسم وحرف اختصار صالح من A-Z (الأرقام 1 و 2 محجوزة).",
        "msg_tag_dup": "يوجد وسم آخر يستخدم نفس حرف الاختصار.",
        "msg_tag_toggled": "الوسم [{code}] {state} على «{name}»",
        "tag_added": "أُضيف",
        "tag_removed": "أُزيل",
        "dlg_shortcuts": "اختصارات لوحة المفاتيح",
        "sc_space": "تشغيل / إيقاف مؤقت",
        "sc_arrows": "تأخير / تقديم",
        "sc_alt12": "تأخير / تقديم (نفس الأسهم)",
        "sc_12": "خفض الصوت / رفع الصوت",
        "sc_n": "إظهار أو إخفاء الملاحظات (N أو ى)",
        "sc_m": "كتم / إلغاء كتم الصوت (M أو ة)",
        "sc_b": "حفظ علامة مباشرة عند اللحظة الحالية (B أو لا)",
        "sc_alt_b": "إظهار أو إخفاء قائمة العلامات (Alt + B)",
        "sc_tag": "إضافة/إزالة الوسم [{code}] ({name})",
        "sc_esc": "إرجاع التركيز من صندوق الكتابة إلى المشغل",
        "msg_notice": "تنبيه",
        "msg_select_first": "اختر ملفاً من القائمة أولاً.",
        "msg_open_first": "افتح ملفاً صوتياً أولاً.",
        "msg_missing": "ملف مفقود",
        "msg_missing_desc": "الملف غير موجود في مساره الحالي. استخدم إعادة الربط أولاً.",
        "msg_rename_title": "إعادة تسمية",
        "msg_rename_prompt": "الاسم الجديد (بدون الامتداد):",
        "msg_invalid_name": "اسم غير صالح",
        "msg_invalid_chars": "الاسم لا يجوز أن يحتوي على الرموز: \\ / : * ? \" < > |",
        "msg_exists": "موجود مسبقاً",
        "msg_exists_same": "يوجد ملف بهذا الاسم في نفس المجلد.",
        "msg_exists_target": "يوجد ملف بنفس الاسم في المجلد الهدف.",
        "msg_failed": "فشلت العملية",
        "msg_move_title": "اختيار المجلد الجديد",
        "msg_confirm": "تأكيد",
        "msg_remove_confirm": "سيتم حذف ملاحظات وعلامات «{name}» من التطبيق (الملف الصوتي نفسه لن يُحذف من جهازك). هل تريد المتابعة؟",
        "msg_delete_disk_confirm": "نقل «{name}» إلى سلة المهملات وإزالة بياناته من التطبيق؟",
        "msg_delete_perm_confirm": "تعذر النقل إلى سلة المهملات. هل تريد حذف «{name}» نهائياً من القرص؟",
        "msg_all_good": "كل شيء سليم",
        "msg_no_missing": "لا توجد ملفات مفقودة.",
        "msg_relocate_folder": "اختر المجلد الذي نُقلت إليه الملفات ({n} مفقود)",
        "msg_done": "اكتملت العملية",
        "msg_relocated_res": "تمت إعادة ربط {found} ملف، وبقي {left} مفقوداً.",
        "msg_no_audio_folder": "لم يتم العثور على ملفات صوتية في هذا المجلد.",
        "msg_no_files": "لا توجد ملفات",
        "msg_pick_files": "اختيار ملفات صوتية",
        "msg_pick_audio_play": "فتح ملف صوتي",
        "msg_pick_folder": "اختيار مجلد",
        "msg_audio_filter": "ملفات صوتية ({patterns});;كل الملفات (*.*)",
        "msg_no_changes": "لا توجد تغييرات لحفظها.",
        "msg_note_saved": "تم حفظ الملاحظة.",
        "msg_no_revs": "لا توجد نسخ محفوظة لهذه الملاحظة بعد.",
        "msg_add_mark_title": "حفظ لحظة",
        "msg_add_mark_prompt": "تعليق على اللحظة {time}:",
        "msg_bookmark_saved": "تم حفظ اللقطة عند {time}.",
        "msg_edit_mark_title": "تعديل التعليق",
        "msg_edit_mark_prompt": "التعليق:",
        "msg_del_mark_confirm": "حذف هذه العلامة؟",
        "msg_search_empty": "اكتب نصاً للبحث أو فعّل الفترة الزمنية.",
        "msg_search_count": "عدد النتائج: {n}",
        "msg_import_stats": "جديد -> ملفات: {audios} | علامات: {bookmarks} | نسخ: {revisions} | سجل: {history}",
        "msg_export_stats": "تم التصدير -> ملفات: {audios} | علامات: {bookmarks} | نسخ: {note_revisions} | سجل: {history}",
        "msg_export_title": "تصدير نسخة احتياطية",
        "msg_import_title": "استيراد نسخة احتياطية",
        "msg_export_done": "تم التصدير",
        "msg_import_done": "تم الاستيراد",
        "msg_export_fail": "فشل التصدير",
        "msg_import_fail": "فشل الاستيراد",
        "msg_play_error": "خطأ في التشغيل: {err}",
        "msg_added_stats": "جديد: {new} | أُعيد ربطه: {relinked} | موجود مسبقاً: {existing} | أخطاء: {error}",
        "msg_rescanned": "تم فحص المجلد: تمت إضافة {new} ملف جديد.",
        "msg_auto_detected": "تم اكتشاف {new} ملف صوتي جديد في المجلدات المحفوظة.",
        "msg_sleep_done": "انتهى مؤقت الإيقاف. تم إيقاف التشغيل.",
        "msg_invalid_backup": "هذا الملف ليس نسخة احتياطية صالحة لهذا التطبيق.",
        "act_add_file": "إضافة ملف",
        "act_relink": "إعادة ربط ملف",
        "act_play": "تشغيل",
        "act_finish": "أنهى الاستماع",
        "act_save_note": "حفظ ملاحظة",
        "act_add_bookmark": "إضافة علامة",
        "act_edit_bookmark": "تعديل علامة",
        "act_delete_bookmark": "حذف علامة",
        "act_rename": "إعادة تسمية",
        "act_move": "نقل ملف",
        "act_remove": "إزالة من المكتبة",
        "act_delete_disk": "حذف ملف",
        "act_backup": "نسخ احتياطي",
        "act_folder": "حفظ مجلد",
        "act_tag": "تحديث وسم",
        "lbl_show_all_actions": "إظهار الكل",
        "lbl_hide_all_actions": "إخفاء الكل",
    },
}

HISTORY_ACTION_KEYS = [
    "add_file", "relink", "play", "finish", "save_note",
    "add_bookmark", "edit_bookmark", "delete_bookmark",
    "rename", "move", "remove", "delete_disk", "backup", "folder", "tag"
]

LEGACY_ACTION_MAP = {
    "إضافة ملف": "add_file",
    "ربط ملف منقول": "relink",
    "تغيير مسار الملف": "relink",
    "إعادة ربط ملف مفقود": "relink",
    "تشغيل": "play",
    "أنهى الاستماع": "finish",
    "حفظ ملاحظة": "save_note",
    "إضافة علامة": "add_bookmark",
    "تعديل علامة": "edit_bookmark",
    "حذف علامة": "delete_bookmark",
    "إعادة تسمية": "rename",
    "نقل ملف": "move",
    "إزالة من المكتبة": "remove",
    "تصدير نسخة احتياطية": "backup",
    "استيراد نسخة احتياطية": "backup",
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


SCHEMA = """
CREATE TABLE IF NOT EXISTS audios(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fingerprint TEXT UNIQUE NOT NULL,
    path TEXT NOT NULL,
    name TEXT NOT NULL,
    size INTEGER DEFAULT 0,
    duration_ms INTEGER DEFAULT 0,
    note TEXT DEFAULT '',
    note_updated_at TEXT,
    play_count INTEGER DEFAULT 0,
    last_position_ms INTEGER DEFAULT 0,
    added_at TEXT NOT NULL,
    last_played_at TEXT
);
CREATE TABLE IF NOT EXISTS bookmarks(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    audio_id INTEGER NOT NULL REFERENCES audios(id) ON DELETE CASCADE,
    position_ms INTEGER NOT NULL,
    comment TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT
);
CREATE TABLE IF NOT EXISTS note_revisions(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    audio_id INTEGER NOT NULL REFERENCES audios(id) ON DELETE CASCADE,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS history(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    audio_id INTEGER REFERENCES audios(id) ON DELETE SET NULL,
    audio_name TEXT DEFAULT '',
    action TEXT NOT NULL,
    details TEXT DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS saved_folders(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    path TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    added_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tags(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL,
    name TEXT DEFAULT '',
    color TEXT NOT NULL,
    shortcut TEXT UNIQUE NOT NULL
);
CREATE TABLE IF NOT EXISTS audio_tags(
    audio_id INTEGER NOT NULL REFERENCES audios(id) ON DELETE CASCADE,
    tag_id INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
    PRIMARY KEY(audio_id, tag_id)
);
CREATE TABLE IF NOT EXISTS settings(
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_bookmarks_audio ON bookmarks(audio_id);
CREATE INDEX IF NOT EXISTS idx_history_date ON history(created_at);
"""

LIST_MODES = {
    "library": ("", "name COLLATE NOCASE ASC"),
    "added": ("", "added_at DESC"),
    "last_played": ("last_played_at IS NOT NULL", "last_played_at DESC"),
    "most_played": ("play_count > 0", "play_count DESC, last_played_at DESC"),
    "incomplete": (
        "last_position_ms > 2000 AND (duration_ms = 0 OR last_position_ms < duration_ms - 3000)",
        "last_played_at DESC",
    ),
}


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def fmt_ms(ms):
    seconds = max(0, int(ms // 1000))
    hours, rest = divmod(seconds, 3600)
    minutes, seconds = divmod(rest, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{seconds:02d}"
    return f"{minutes:02d}:{seconds:02d}"


def fingerprint(path):
    size = os.path.getsize(path)
    digest = hashlib.sha1()
    digest.update(str(size).encode())
    with open(path, "rb") as handle:
        digest.update(handle.read(1048576))
        if size > 2097152:
            handle.seek(-1048576, os.SEEK_END)
            digest.update(handle.read(1048576))
    return digest.hexdigest()


def like_pattern(text):
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def normalize_action(action):
    if action in HISTORY_ACTION_KEYS:
        return action
    return LEGACY_ACTION_MAP.get(action, action)


class Database:
    def __init__(self, path):
        APP_DIR.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(path))
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys=ON")
        self.conn.executescript(SCHEMA)
        self.conn.commit()
        self.seed_default_tags()
        self.sync_existing_folders()

    def q(self, sql, args=()):
        return self.conn.execute(sql, args).fetchall()

    def x(self, sql, args=()):
        cursor = self.conn.execute(sql, args)
        self.conn.commit()
        return cursor

    def seed_default_tags(self):
        if self.q("SELECT COUNT(*) AS c FROM tags")[0]["c"] == 0:
            defaults = [
                ("C", "Continue", "#3B82F6", "C"),
                ("F", "Finished", "#10B981", "F"),
                ("T", "To Listen", "#F59E0B", "T"),
            ]
            for code, name, color, sc in defaults:
                self.x(
                    "INSERT INTO tags(code, name, color, shortcut) VALUES(?,?,?,?)",
                    (code, name, color, sc),
                )

    def list_tags(self):
        return self.q("SELECT * FROM tags ORDER BY id ASC")

    def add_tag(self, code, name, color, shortcut):
        self.x(
            "INSERT INTO tags(code, name, color, shortcut) VALUES(?,?,?,?)",
            (code, name, color, shortcut.upper()),
        )

    def update_tag(self, tag_id, code, name, color, shortcut):
        self.x(
            "UPDATE tags SET code=?, name=?, color=?, shortcut=? WHERE id=?",
            (code, name, color, shortcut.upper(), tag_id),
        )

    def delete_tag(self, tag_id):
        self.x("DELETE FROM tags WHERE id=?", (tag_id,))

    def get_audio_tags_map(self):
        rows = self.q(
            "SELECT at.audio_id, t.id, t.code, t.name, t.color, t.shortcut "
            "FROM audio_tags at JOIN tags t ON t.id=at.tag_id ORDER BY t.id ASC"
        )
        result = {}
        for r in rows:
            result.setdefault(r["audio_id"], []).append(dict(r))
        return result

    def toggle_audio_tag(self, audio_id, tag_id):
        exists = self.q("SELECT 1 FROM audio_tags WHERE audio_id=? AND tag_id=?", (audio_id, tag_id))
        tag = self.q("SELECT * FROM tags WHERE id=?", (tag_id,))[0]
        if exists:
            self.x("DELETE FROM audio_tags WHERE audio_id=? AND tag_id=?", (audio_id, tag_id))
            self.log("tag", f"- [{tag['code']}] {tag['name']}", audio_id)
            return False, tag
        else:
            self.x("INSERT INTO audio_tags(audio_id, tag_id) VALUES(?,?)", (audio_id, tag_id))
            self.log("tag", f"+ [{tag['code']}] {tag['name']}", audio_id)
            return True, tag

    def get_setting(self, key, default=None):
        rows = self.q("SELECT value FROM settings WHERE key=?", (key,))
        return rows[0]["value"] if rows else default

    def set_setting(self, key, value):
        self.x(
            "INSERT INTO settings(key, value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, str(value)),
        )

    def get_json_setting(self, key, default):
        raw = self.get_setting(key)
        if raw is None:
            return default
        try:
            return json.loads(raw)
        except Exception:
            return default

    def set_json_setting(self, key, value):
        self.set_setting(key, json.dumps(value))

    def sync_existing_folders(self):
        rows = self.q("SELECT path FROM audios")
        for row in rows:
            folder = os.path.dirname(row["path"])
            if folder:
                self.save_folder(folder, log_action=False)

    def save_folder(self, folder_path, log_action=True):
        folder_path = os.path.abspath(folder_path)
        if not folder_path:
            return
        name = os.path.basename(folder_path) or folder_path
        exists = self.q("SELECT 1 FROM saved_folders WHERE path=?", (folder_path,))
        if not exists:
            self.x(
                "INSERT OR IGNORE INTO saved_folders(path, name, added_at) VALUES(?,?,?)",
                (folder_path, name, now()),
            )
            if log_action:
                self.log("folder", folder_path, audio_name=name)

    def remove_saved_folder(self, folder_path):
        self.x("DELETE FROM saved_folders WHERE path=?", (folder_path,))

    def list_saved_folders(self):
        return self.q("SELECT * FROM saved_folders ORDER BY name COLLATE NOCASE ASC")

    def log(self, action, details="", audio_id=None, audio_name=""):
        if audio_id and not audio_name:
            row = self.q("SELECT name FROM audios WHERE id=?", (audio_id,))
            audio_name = row[0]["name"] if row else ""
        self.x(
            "INSERT INTO history(audio_id, audio_name, action, details, created_at) VALUES(?,?,?,?,?)",
            (audio_id, audio_name, action, details, now()),
        )

    def get_audio(self, audio_id):
        rows = self.q("SELECT * FROM audios WHERE id=?", (audio_id,))
        return rows[0] if rows else None

    def get_last_played_audio(self):
        rows = self.q("SELECT * FROM audios WHERE last_played_at IS NOT NULL ORDER BY last_played_at DESC LIMIT 1")
        return rows[0] if rows else None

    def known_paths_set(self):
        return {os.path.normcase(r["path"]) for r in self.q("SELECT path FROM audios")}

    def add_audio(self, path):
        path = os.path.abspath(path)
        self.save_folder(os.path.dirname(path), log_action=False)
        fp = fingerprint(path)
        name = os.path.basename(path)
        rows = self.q("SELECT * FROM audios WHERE fingerprint=?", (fp,))
        if rows:
            row = rows[0]
            if os.path.normcase(row["path"]) != os.path.normcase(path):
                old_path = row["path"]
                self.x("UPDATE audios SET path=?, name=? WHERE id=?", (path, name, row["id"]))
                self.log("relink", f"{old_path} -> {path}", row["id"])
                return row["id"], "relinked"
            return row["id"], "existing"
        duration = 0
        try:
            meta = MutagenFile(path)
            duration = int(meta.info.length * 1000)
        except Exception:
            duration = 0
        cursor = self.x(
            "INSERT INTO audios(fingerprint, path, name, size, duration_ms, added_at) VALUES(?,?,?,?,?,?)",
            (fp, path, name, os.path.getsize(path), duration, now()),
        )
        self.log("add_file", path, cursor.lastrowid)
        return cursor.lastrowid, "new"

    def relink(self, audio_id, new_path, action="relink"):
        old = self.get_audio(audio_id)
        new_path = os.path.abspath(new_path)
        self.save_folder(os.path.dirname(new_path), log_action=False)
        self.x("UPDATE audios SET path=?, name=? WHERE id=?", (new_path, os.path.basename(new_path), audio_id))
        self.log(action, f"{old['path']} -> {new_path}", audio_id)

    def remove_audio(self, audio_id, action="remove"):
        row = self.get_audio(audio_id)
        if row:
            self.log(action, row["path"], audio_id, row["name"])
            self.x("DELETE FROM audios WHERE id=?", (audio_id,))

    def list_audios(self, mode, text="", folder_path=None, tag_id=None):
        where, order = LIST_MODES[mode]
        clauses = [where] if where else []
        args = []
        if text:
            clauses.append("name LIKE ? ESCAPE '\\'")
            args.append(like_pattern(text))
        if tag_id is not None:
            clauses.append("id IN (SELECT audio_id FROM audio_tags WHERE tag_id=?)")
            args.append(tag_id)
        sql = "SELECT * FROM audios"
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += f" ORDER BY {order}"
        rows = self.q(sql, args)
        if folder_path:
            norm_folder = os.path.normcase(os.path.abspath(folder_path))
            rows = [
                r for r in rows
                if os.path.normcase(os.path.dirname(r["path"])) == norm_folder
            ]
        return rows

    def set_duration(self, audio_id, duration_ms):
        self.x("UPDATE audios SET duration_ms=? WHERE id=?", (duration_ms, audio_id))

    def set_position(self, audio_id, position_ms):
        self.x("UPDATE audios SET last_position_ms=? WHERE id=?", (int(position_ms), audio_id))

    def touch_played(self, audio_id):
        self.x("UPDATE audios SET last_played_at=? WHERE id=?", (now(), audio_id))

    def increment_play(self, audio_id):
        self.x("UPDATE audios SET play_count=play_count+1, last_played_at=? WHERE id=?", (now(), audio_id))
        return self.get_audio(audio_id)["play_count"]

    def save_note(self, audio_id, text):
        stamp = now()
        self.x("UPDATE audios SET note=?, note_updated_at=? WHERE id=?", (text, stamp, audio_id))
        self.x(
            "INSERT INTO note_revisions(audio_id, content, created_at) VALUES(?,?,?)",
            (audio_id, text, stamp),
        )
        self.log("save_note", text[:80].replace("\n", " "), audio_id)
        return stamp

    def note_revisions(self, audio_id):
        return self.q("SELECT * FROM note_revisions WHERE audio_id=? ORDER BY created_at DESC, id DESC", (audio_id,))

    def add_bookmark(self, audio_id, position_ms, comment):
        stamp = now()
        self.x(
            "INSERT INTO bookmarks(audio_id, position_ms, comment, created_at, updated_at) VALUES(?,?,?,?,?)",
            (audio_id, int(position_ms), comment, stamp, stamp),
        )
        self.log("add_bookmark", f"{fmt_ms(position_ms)} — {comment}", audio_id)

    def update_bookmark(self, bookmark_id, comment):
        row = self.q("SELECT * FROM bookmarks WHERE id=?", (bookmark_id,))[0]
        self.x("UPDATE bookmarks SET comment=?, updated_at=? WHERE id=?", (comment, now(), bookmark_id))
        self.log("edit_bookmark", f"{fmt_ms(row['position_ms'])} — {row['comment']} -> {comment}", row["audio_id"])

    def delete_bookmark(self, bookmark_id):
        row = self.q("SELECT * FROM bookmarks WHERE id=?", (bookmark_id,))[0]
        self.x("DELETE FROM bookmarks WHERE id=?", (bookmark_id,))
        self.log("delete_bookmark", f"{fmt_ms(row['position_ms'])} — {row['comment']}", row["audio_id"])

    def bookmarks(self, audio_id):
        return self.q("SELECT * FROM bookmarks WHERE audio_id=? ORDER BY position_ms ASC, id ASC", (audio_id,))

    def history(self, text="", audio_id=None, d_from=None, d_to=None, limit=3000):
        sql = "SELECT * FROM history WHERE 1=1"
        args = []
        if audio_id:
            sql += " AND audio_id=?"
            args.append(audio_id)
        if text:
            pattern = like_pattern(text)
            sql += " AND (action LIKE ? ESCAPE '\\' OR details LIKE ? ESCAPE '\\' OR audio_name LIKE ? ESCAPE '\\')"
            args += [pattern, pattern, pattern]
        if d_from:
            sql += " AND created_at >= ?"
            args.append(d_from + " 00:00:00")
        if d_to:
            sql += " AND created_at <= ?"
            args.append(d_to + " 23:59:59")
        sql += " ORDER BY created_at DESC, id DESC LIMIT ?"
        args.append(limit)
        return self.q(sql, args)

    def search(self, text, in_names, in_notes, in_marks, d_from, d_to):
        results = []
        pattern = like_pattern(text)

        def date_clause(column):
            clause = ""
            values = []
            if d_from:
                clause += f" AND {column} >= ?"
                values.append(d_from + " 00:00:00")
            if d_to:
                clause += f" AND {column} <= ?"
                values.append(d_to + " 23:59:59")
            return clause, values

        if in_names:
            clause, values = date_clause("added_at")
            rows = self.q(
                f"SELECT id, name, added_at FROM audios WHERE name LIKE ? ESCAPE '\\'{clause}",
                [pattern] + values,
            )
            for row in rows:
                results.append(("type_name", row["id"], row["name"], row["name"], None, row["added_at"]))
        if in_notes:
            clause, values = date_clause("note_updated_at")
            rows = self.q(
                f"SELECT id, name, note, note_updated_at FROM audios WHERE note LIKE ? ESCAPE '\\' AND note<>''{clause}",
                [pattern] + values,
            )
            for row in rows:
                snippet = row["note"].replace("\n", " ")[:160]
                results.append(("type_note", row["id"], row["name"], snippet, None, row["note_updated_at"]))
        if in_marks:
            clause, values = date_clause("b.created_at")
            rows = self.q(
                "SELECT b.audio_id, a.name, b.comment, b.position_ms, b.created_at "
                "FROM bookmarks b JOIN audios a ON a.id=b.audio_id "
                f"WHERE b.comment LIKE ? ESCAPE '\\'{clause}",
                [pattern] + values,
            )
            for row in rows:
                results.append(("type_mark", row["audio_id"], row["name"], row["comment"], row["position_ms"], row["created_at"]))
        results.sort(key=lambda item: item[5] or "", reverse=True)
        return results

    def export_all(self, path):
        audios = [dict(row) for row in self.q("SELECT * FROM audios")]
        fp = {a["id"]: a["fingerprint"] for a in audios}
        data = {
            "app": "AudioNotes",
            "version": 3,
            "exported_at": now(),
            "audios": [{k: v for k, v in a.items() if k != "id"} for a in audios],
            "tags": [dict(row) for row in self.q("SELECT code, name, color, shortcut FROM tags")],
            "audio_tags": [
                {"fingerprint": fp[r["audio_id"]], "shortcut": r["shortcut"]}
                for r in self.q(
                    "SELECT at.audio_id, t.shortcut FROM audio_tags at JOIN tags t ON t.id=at.tag_id"
                )
                if r["audio_id"] in fp
            ],
            "bookmarks": [
                {
                    "fingerprint": fp[row["audio_id"]],
                    "position_ms": row["position_ms"],
                    "comment": row["comment"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
                for row in self.q("SELECT * FROM bookmarks")
            ],
            "note_revisions": [
                {
                    "fingerprint": fp[row["audio_id"]],
                    "content": row["content"],
                    "created_at": row["created_at"],
                }
                for row in self.q("SELECT * FROM note_revisions")
            ],
            "history": [
                {
                    "fingerprint": fp.get(row["audio_id"]),
                    "audio_name": row["audio_name"],
                    "action": row["action"],
                    "details": row["details"],
                    "created_at": row["created_at"],
                }
                for row in self.q("SELECT * FROM history")
            ],
        }
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
        self.log("backup", str(path))
        return {key: len(value) for key, value in data.items() if isinstance(value, list)}

    def import_all(self, path):
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        if data.get("app") != "AudioNotes":
            raise ValueError("INVALID_BACKUP")
        stats = {"audios": 0, "bookmarks": 0, "revisions": 0, "history": 0}
        id_map = {}
        for item in data.get("audios", []):
            rows = self.q("SELECT * FROM audios WHERE fingerprint=?", (item["fingerprint"],))
            if rows:
                row = rows[0]
                id_map[item["fingerprint"]] = row["id"]
                note, note_date = row["note"], row["note_updated_at"]
                if (item.get("note_updated_at") or "") > (note_date or ""):
                    note, note_date = item.get("note", ""), item.get("note_updated_at")
                last_played = max(row["last_played_at"] or "", item.get("last_played_at") or "") or None
                self.x(
                    "UPDATE audios SET note=?, note_updated_at=?, play_count=?, last_played_at=?, added_at=? WHERE id=?",
                    (
                        note,
                        note_date,
                        max(row["play_count"], item.get("play_count", 0)),
                        last_played,
                        min(row["added_at"], item.get("added_at", row["added_at"])),
                        row["id"],
                    ),
                )
            else:
                cursor = self.x(
                    "INSERT INTO audios(fingerprint, path, name, size, duration_ms, note, note_updated_at, "
                    "play_count, last_position_ms, added_at, last_played_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        item["fingerprint"],
                        item.get("path", ""),
                        item.get("name", ""),
                        item.get("size", 0),
                        item.get("duration_ms", 0),
                        item.get("note", ""),
                        item.get("note_updated_at"),
                        item.get("play_count", 0),
                        item.get("last_position_ms", 0),
                        item.get("added_at", now()),
                        item.get("last_played_at"),
                    ),
                )
                id_map[item["fingerprint"]] = cursor.lastrowid
                stats["audios"] += 1
        for item in data.get("tags", []):
            if not self.q("SELECT 1 FROM tags WHERE shortcut=?", (item["shortcut"],)):
                self.x(
                    "INSERT INTO tags(code, name, color, shortcut) VALUES(?,?,?,?)",
                    (item["code"], item["name"], item["color"], item["shortcut"]),
                )
        tag_by_sc = {r["shortcut"]: r["id"] for r in self.list_tags()}
        for item in data.get("audio_tags", []):
            aid = id_map.get(item.get("fingerprint"))
            tid = tag_by_sc.get(item.get("shortcut"))
            if aid and tid:
                self.x("INSERT OR IGNORE INTO audio_tags(audio_id, tag_id) VALUES(?,?)", (aid, tid))
        for item in data.get("bookmarks", []):
            audio_id = id_map.get(item["fingerprint"])
            if not audio_id:
                continue
            exists = self.q(
                "SELECT 1 FROM bookmarks WHERE audio_id=? AND position_ms=? AND comment=? AND created_at=?",
                (audio_id, item["position_ms"], item["comment"], item["created_at"]),
            )
            if not exists:
                self.x(
                    "INSERT INTO bookmarks(audio_id, position_ms, comment, created_at, updated_at) VALUES(?,?,?,?,?)",
                    (audio_id, item["position_ms"], item["comment"], item["created_at"], item.get("updated_at")),
                )
                stats["bookmarks"] += 1
        for item in data.get("note_revisions", []):
            audio_id = id_map.get(item["fingerprint"])
            if not audio_id:
                continue
            exists = self.q(
                "SELECT 1 FROM note_revisions WHERE audio_id=? AND created_at=? AND content=?",
                (audio_id, item["created_at"], item["content"]),
            )
            if not exists:
                self.x(
                    "INSERT INTO note_revisions(audio_id, content, created_at) VALUES(?,?,?)",
                    (audio_id, item["content"], item["created_at"]),
                )
                stats["revisions"] += 1
        for item in data.get("history", []):
            exists = self.q(
                "SELECT 1 FROM history WHERE created_at=? AND action=? AND details=? AND audio_name=?",
                (item["created_at"], item["action"], item["details"], item["audio_name"]),
            )
            if not exists:
                self.x(
                    "INSERT INTO history(audio_id, audio_name, action, details, created_at) VALUES(?,?,?,?,?)",
                    (
                        id_map.get(item.get("fingerprint")),
                        item["audio_name"],
                        item["action"],
                        item["details"],
                        item["created_at"],
                    ),
                )
                stats["history"] += 1
        self.sync_existing_folders()
        self.log("backup", str(path))
        return stats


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