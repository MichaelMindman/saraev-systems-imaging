from __future__ import annotations
import sys
from pathlib import Path

from PySide6.QtCore import QSettings, Qt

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