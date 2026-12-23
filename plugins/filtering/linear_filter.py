import cv2
import numpy as np
from core.registry import register_lab, ParamSpec

# Матрица для K=2
# 1 2 4 2 1
# 2 4 8 4 2
# 4 8 16 8 4
# 2 4 8 4 2
# 1 2 4 2 1

@register_lab(
    name="Линейный (равномерный) фильтр",
    category="Фильтрация",
    params=[
        ParamSpec("k", "K (радиус ядра, N = 2K+1)", kind="int",
                  minimum=1, maximum=6, default=2, step=1),
    ],
)
def linear_filter(image, k=2):
    """Линейный фильтр с маской из лабы: 1D-паттерн 2^(K-|d|), outer(v, v).
    Для K=2 — та самая матрица 5×5 (сумма 100)."""
    k = int(k)
    v = np.array([2.0 ** (k - abs(d)) for d in range(-k, k + 1)], dtype=np.float32)
    kernel = np.outer(v, v)
    kernel /= kernel.sum()
    return cv2.filter2D(image, -1, kernel)