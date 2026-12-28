import sys
from PySide6.QtWidgets import QApplication
from gui.main_window import MainWindow
from gui.theme import load_theme, apply_qss, apply_titlebar


def main() -> int:
    # Create the application  (pass sys.argv for Qt CLI options)
    app = QApplication(sys.argv)
    # Basic style, name, version
    app.setStyle("Fusion")
    app.setApplicationName("Saraev Systems")
    app.setApplicationVersion("1.0.0")

    # Theme dark/light
    dark = load_theme()
    apply_qss(app, dark)

    # Create main window (UI + model + plugins + menus + docks)
    window = MainWindow()
    # Show window
    window.show()
    # Them titlebar
    apply_titlebar(window, dark)

    # Event loop (blocks until window closes; returns exit code)
    return app.exec()

# Entry point: run only when executed directly (not imported)
if __name__ == "__main__":
    raise SystemExit(main())