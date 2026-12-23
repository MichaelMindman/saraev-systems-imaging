import numpy as np
from core.registry import register_lab, ParamSpec


@register_lab(
    name="Сигма-фильтр",
    category="Фильтрация",
    live=False,
    params=[
        ParamSpec("k", "K (радиус, N=2K+1)", kind="int",
                  minimum=1, maximum=4, default=2, step=1),
        ParamSpec("coef", "Coef (× σ)", kind="float",
                  minimum=0.5, maximum=4.0, default=2.5, step=0.1),
    ],
)
def sigma_filter(image, k=2, coef=2.5):
    """Сигма-фильтр: усредняет соседей, отличающихся от центра < Coef·σ."""
    k = int(k)
    N = 2 * k + 1
    H, W = image.shape[:2]

    padded = np.pad(image, ((k, k), (k, k), (0, 0)), mode="edge").astype(np.float32)
    center = padded[k:k + H, k:k + W]

    s = np.zeros_like(center)
    s2 = np.zeros_like(center)
    for dy in range(-k, k + 1):
        for dx in range(-k, k + 1):
            sh = padded[k + dy:k + dy + H, k + dx:k + dx + W]
            s += sh
            s2 += sh * sh
    mean = s / (N * N)
    var = np.maximum(s2 / (N * N) - mean * mean, 0.0)
    sigma = np.sqrt(var)
    delta = coef * sigma

    acc = np.zeros_like(center)
    cnt = np.zeros_like(center)          # ← исправлено
    for dy in range(-k, k + 1):
        for dx in range(-k, k + 1):
            sh = padded[k + dy:k + dy + H, k + dx:k + dx + W]
            m = (np.abs(sh - center) < delta).astype(np.float32)
            acc += sh * m
            cnt += m
    out = np.where(cnt > 0, acc / np.maximum(cnt, 1.0), center)

    return np.clip(out, 0, 255).astype(np.uint8)