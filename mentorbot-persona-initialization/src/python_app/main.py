import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from database import Database
from i18n import is_rtl, set_language
from main_window import MainWindow
from widgets import build_style, resolve_theme


class Controller:
    def __init__(self, app, db):
        self.app = app
        self.db = db
        self.window = None

    def start(self, state=None):
        set_language(self.db.get("language"))
        rtl = is_rtl()
        self.app.setLayoutDirection(
            Qt.LayoutDirection.RightToLeft if rtl else Qt.LayoutDirection.LeftToRight
        )
        t = resolve_theme(
            self.db.get("theme"),
            self.db.get("custom_themes") or {},
            self.db.get("theme_overrides") or {},
        )
        self.app.setStyleSheet(
            build_style(
                self.db.get("theme"),
                self.db.get("accent_color") or "",
                self.db.get("font_size"),
                self.db.get("density") or "comfortable",
                rtl=rtl,
                layout_style=self.db.get("layout_style") or "studio",
                theme_dict=t,
            )
        )
        window = MainWindow(self.db, state)
        window.language_changed.connect(self.rebuild)
        window.show()
        self.window = window

    def rebuild(self):
        old = self.window
        state = old.snapshot_state()
        old.rebuilding = True
        old.shutdown()
        self.start(state)
        old.close()
        old.deleteLater()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Audio Notes Player")
    app.setStyle("Fusion")
    db = Database()
    controller = Controller(app, db)
    controller.start()
    code = app.exec()
    db.close()
    sys.exit(code)


if __name__ == "__main__":
    main()