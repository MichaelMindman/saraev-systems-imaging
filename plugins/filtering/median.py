import cv2
from core.registry import register_lab, ParamSpec


@register_lab(
    name="Медианный фильтр",
    category="Фильтрация",
    params=[ParamSpec("ksize", "Ядро", kind="int", minimum=3, maximum=31, default=3, step=2)],
)
def median_filter(image, ksize: int = 3):
    k = int(ksize) | 1
    return cv2.medianBlur(image, k)