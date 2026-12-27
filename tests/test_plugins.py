import numpy as np
import pytest

import plugins
from core.registry import all_labs, labs_by_category


@pytest.fixture(scope="session", autouse=True)
def _load_plugins():
    plugins.load_all()


def test_registry_not_empty():
    labs = all_labs()
    assert len(labs) >= 20
    names = {l.name for l in labs}
    assert "Медианный фильтр" in names
    assert "Инверсия" in names
    assert "Retinex SSR" in names
    assert "Границы Собеля" in names
    assert "Аффинное преобразование" in names
    cats = labs_by_category()
    for cat in ("Фильтрация", "Шум", "Retinex", "Морфология", "Границы", "Геометрия"):
        assert cat in cats


def test_labs_structure():
    for lab in all_labs():
        assert lab.name and lab.category
        assert callable(lab.func)
        for p in lab.params:
            assert p.name and p.label
            assert p.kind in ("int", "float", "bool")


def test_median_and_invert():
    from plugins.filtering.median import median_filter
    from plugins.filtering.invert import invert

    img = np.full((16, 16, 3), 100, dtype=np.uint8)
    assert median_filter(img, ksize=3).shape == img.shape
    assert median_filter(img, ksize=3).dtype == np.uint8
    inv = invert(img)
    assert (inv == 155).all()


def test_contrast_limits():
    from plugins.filtering.contrast import linear_contrast
    img = np.full((8, 8, 3), 100, dtype=np.uint8)
    # один и тот же уровень — R=L=100 → защита от деления на 0
    out = linear_contrast(img, percent=5.0, auto=True)
    assert out.shape == img.shape