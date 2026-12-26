import sys
from PySide6.QtWidgets import QApplication
from gui.main_window import MainWindow
from gui.theme import load_theme, apply_qss, apply_titlebar


def main() -> int:
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setApplicationName("Saraev Systems")
    app.setApplicationVersion("1.0.0")

    dark = load_theme()
    apply_qss(app, dark)

    window = MainWindow()
    window.show()
    apply_titlebar(window, dark)

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())