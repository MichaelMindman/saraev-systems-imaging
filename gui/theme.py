from __future__ import annotations
import sys
from pathlib import Path

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QIcon, QPixmap, QPainter, QColor

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SETTINGS_ORG = "SaraevSystems"
SETTINGS_APP = "Imaging"


def load_theme() -> bool:
    """True — тёмная, False — светлая (по умолчанию тёмная)."""
    s = QSettings(SETTINGS_ORG, SETTINGS_APP)
    val = str(s.value("theme", "dark")).lower()
    return val != "light"


def save_theme(dark: bool) -> None:
    s = QSettings(SETTINGS_ORG, SETTINGS_APP)
    s.setValue("theme", "dark" if dark else "light")


def apply_qss(app, dark: bool) -> None:
    """Применить QSS и цветовую схему приложения."""
    name = "style_dark.qss" if dark else "style_light.qss"
    path = PROJECT_ROOT / name
    if path.exists():
        app.setStyleSheet(path.read_text(encoding="utf-8"))
    else:
        app.setStyleSheet("")

    # Цветовая схема (Qt 6.8+)
    try:
        hints = app.styleHints()
        if hasattr(hints, "setColorScheme"):
            hints.setColorScheme(
                Qt.ColorScheme.Dark if dark else Qt.ColorScheme.Light
            )
    except Exception:
        pass


def apply_titlebar(window, dark: bool) -> None:
    """Windows: тёмная/светлая рамка окна через DWM (страховка к setColorScheme)."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        hwnd = int(window.winId())
        if hwnd == 0:
            return
        value = ctypes.c_int(1 if dark else 0)
        dwmapi = ctypes.windll.dwmapi
        dwmapi.DwmSetWindowAttribute.argtypes = [
            ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint
        ]
        dwmapi.DwmSetWindowAttribute.restype = ctypes.c_long
        for attr in (20, 19):
            dwmapi.DwmSetWindowAttribute(
                ctypes.c_void_p(hwnd),
                ctypes.c_uint(attr),
                ctypes.cast(ctypes.byref(value), ctypes.c_void_p),
                ctypes.c_uint(ctypes.sizeof(value)),
            )
    except Exception:
        pass



def tinted_icon(path: str, color: str) -> QIcon:
    """Загрузить PNG и перекрасить в заданный цвет (для тёмной/светлой темы)."""
    pm = QPixmap(path)
    if pm.isNull():
        return QIcon()
    tinted = QPixmap(pm.size())
    tinted.fill(QColor(0, 0, 0, 0))
    painter = QPainter(tinted)
    painter.drawPixmap(0, 0, pm)
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
    painter.fillRect(tinted.rect(), QColor(color))
    painter.end()
    return QIcon(tinted)


def icon_color_for_theme(dark: bool) -> str:
    return "#e6e6e6" if dark else "#333333"


def apply_action_icons(actions: dict, dark: bool) -> None:
    """Навесить иконки на QAction'ы: {action: path в ресурсах}."""
    color = icon_color_for_theme(dark)
    for action, path in actions.items():
        action.setIcon(tinted_icon(path, color))