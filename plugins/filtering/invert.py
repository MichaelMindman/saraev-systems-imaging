from core.registry import register_lab


@register_lab(
    name="Инверсия",
    category="Фильтрация",
    params=[],
)
def invert(image):
    return 255 - image