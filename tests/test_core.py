import cv2
import numpy as np
import pytest

from core.image_model import ImageModel
from core.metrics import compute_metrics
from core.focus import diagonal_laplacian_score
from plugins.geometry.homography import solve_homography
from plugins.filtering.contrast import linear_contrast


def _img(value=0, h=8, w=8):
    return np.full((h, w, 3), value, dtype=np.uint8)


def _save(tmp_path, arr, name="t.png"):
    p = tmp_path / name
    ok, buf = cv2.imencode(".png", arr)
    assert ok
    buf.tofile(str(p))
    return p


def test_image_model_history(tmp_path):
    m = ImageModel()
    p = _save(tmp_path, _img(100))
    m.load(p)

    assert m.has_image
    assert m.position == 0
    assert not m.can_undo and not m.can_redo
    assert m.history_labels == ["Открыт t.png"]

    m.apply("op1", _img(150))
    m.apply("op2", _img(200))
    assert m.position == 2
    assert m.can_undo and not m.can_redo
    assert m.history_labels == ["Открыт t.png", "op1", "op2"]

    assert m.undo() and m.position == 1
    assert m.undo() and m.position == 0
    assert not m.can_undo and m.can_redo

    # после undo новая операция обрезает «будущее»
    m.apply("op3", _img(50))
    assert m.history_labels == ["Открыт t.png", "op3"]
    assert not m.can_redo

    assert m.goto(0) and m.position == 0
    assert not m.goto(99)

    m.apply("op4", _img(10))
    assert m.reset() and m.position == 0


def test_homography_scale():
    src = [(0, 0), (10, 0), (10, 10), (0, 10)]
    dst = [(0, 0), (20, 0), (20, 20), (0, 20)]
    H = solve_homography(src, dst)
    v = H @ np.array([10.0, 10.0, 1.0])
    assert v[0] / v[2] == pytest.approx(20.0, abs=1e-6)
    assert v[1] / v[2] == pytest.approx(20.0, abs=1e-6)


def test_metrics_on_gradient():
    grad = np.tile(np.arange(256, dtype=np.uint8), (10, 1))
    img = np.stack([grad, grad, grad], axis=2)   # B=G=R → gray == grad
    m = compute_metrics(img)

    assert m["levels"] == 256
    assert m["min_val"] == 0 and m["max_val"] == 255
    assert m["contrast_kn"] == pytest.approx(1.0)
    assert m["entropy"] == pytest.approx(8.0, abs=1e-3)
    assert m["brightness"] == 127
    assert 0.0 < m["iqi"] < 1.0


def test_linear_contrast_auto():
    g = np.tile(np.arange(50, 101, dtype=np.uint8), (10, 1))
    img = np.stack([g, g, g], axis=2)
    out = linear_contrast(img, percent=1.0, auto=True)
    assert out.min() == 0 and out.max() == 255


def test_diagonal_laplacian():
    flat = np.full((10, 10), 128, dtype=np.uint8)
    assert diagonal_laplacian_score(flat, 5, 5) == pytest.approx(0.0)

    checker = (np.indices((10, 10)).sum(axis=0) % 2 * 255).astype(np.uint8)
    assert diagonal_laplacian_score(checker, 5, 5) > 0

    with pytest.raises(ValueError):
        diagonal_laplacian_score(flat, 0, 0)