import cv2
from core.registry import register_lab, ParamSpec


@register_lab(
    name="Гауссово размытие",
    category="Фильтрация",
    params=[
        ParamSpec("ksize", "Ядро", kind="int", minimum=3, maximum=31, default=5, step=2),
        ParamSpec("sigma", "Сигма", kind="float", minimum=0.0, maximum=10.0, default=1.5, step=0.1),
    ],
)
def gaussian_blur(image, ksize: int = 5, sigma: float = 1.5):
    k = int(ksize) | 1
    return cv2.GaussianBlur(image, (k, k), sigma)