import cv2
import numpy as np
import pytest


def _save(tmp_path, value=100, name="t.png", h=32, w=32):
    img = np.full((h, w, 3), value, dtype=np.uint8)
    p = tmp_path / name
    ok, buf = cv2.imencode(".png", img)
    assert ok
    buf.tofile(str(p))
    return p


@pytest.fixture
def window(qtbot):
    from gui.main_window import MainWindow
    w = MainWindow()
    qtbot.addWidget(w)
    return w


def test_mainwindow_starts_empty(window):
    assert not window.model.has_image
    assert window.ui.listHistory.count() == 0


def test_open_and_apply_invert(window, tmp_path, qtbot):
    from core.registry import all_labs

    p = _save(tmp_path, value=100)
    window.model.load(p)
    window._refresh_all()

    assert window.ui.listHistory.count() == 1
    assert window.ui.listHistory.currentRow() == 0

    lab = next(l for l in all_labs() if l.name == "Инверсия")
    window._on_apply_lab(lab, {})

    # применение идёт в QThread — ждём завершения
    qtbot.waitUntil(
        lambda: window.model.position == 1 and not window._busy,
        timeout=5000,
    )
    assert window.ui.listHistory.count() == 2
    assert window.ui.listHistory.currentRow() == 1

    # undo / redo через слоты
    window._on_undo()
    assert window.model.position == 0
    assert window.ui.listHistory.currentRow() == 0

    window._on_redo()
    assert window.model.position == 1


def test_preview_does_not_change_history(window, tmp_path):
    from core.registry import all_labs

    p = _save(tmp_path, value=100)
    window.model.load(p)
    window._refresh_all()

    lab = next(l for l in all_labs() if l.name == "Медианный фильтр")
    window._on_preview_lab(lab, {"ksize": 3})

    assert window.model.position == 0
    assert window.ui.listHistory.count() == 1
    assert window._preview_image is not None