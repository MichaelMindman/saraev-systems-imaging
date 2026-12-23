import numpy as np
from core.registry import register_lab, ParamSpec


@register_lab(
    name="Белый шум (гауссов)",
    category="Шум",
    params=[
        ParamSpec("mean", "Среднее", kind="float",
                  minimum=-50.0, maximum=50.0, default=0.0, step=1.0),
        ParamSpec("sigma", "Сигма", kind="float",
                  minimum=0.0, maximum=100.0, default=20.0, step=1.0),
    ],
)
def white_gaussian_noise(image, mean=0.0, sigma=20.0):
    """Аддитивный белый гауссов шум (аналог лабы: N(0, sigma^2))."""
    rng = np.random.default_rng()
    noise = rng.normal(mean, sigma, image.shape).astype(np.float32)
    return np.clip(image.astype(np.float32) + noise, 0, 255).astype(np.uint8)


@register_lab(
    name="Шум соль и перец",
    category="Шум",
    params=[
        ParamSpec("amount", "Доля пикселей", kind="float",
                  minimum=0.0, maximum=0.5, default=0.05, step=0.01),
    ],
)
def salt_and_pepper_noise(image, amount=0.05):
    """Случайные пиксели → белые (соль) или чёрные (перец)."""
    rng = np.random.default_rng()
    out = image.copy()
    h, w = out.shape[:2]
    n = int(h * w * amount)
    n_salt = n // 2
    n_pepper = n - n_salt
    ys = rng.integers(0, h, n_salt)
    xs = rng.integers(0, w, n_salt)
    out[ys, xs] = 255
    ys = rng.integers(0, h, n_pepper)
    xs = rng.integers(0, w, n_pepper)
    out[ys, xs] = 0
    return out