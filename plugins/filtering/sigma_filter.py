import numpy as np
from core.registry import register_lab, ParamSpec


@register_lab(
    name="Билатеральный фильтр",
    category="Фильтрация",
    live=False,
    params=[
        ParamSpec("k", "K (радиус, N=2K+1)", kind="int",
                  minimum=1, maximum=5, default=4, step=1),
        ParamSpec("d", "d (σ по яркости)", kind="float",
                  minimum=5.0, maximum=100.0, default=30.0, step=1.0),
    ],
)
def bilateral_filter(image, k=4, d=30.0):
    """Билатеральный фильтр: вес = W_spatial · W_range.
    W_spatial = exp(-(s²+t²)/(2k²)), W_range = exp(-(I-I₀)²/(2d²)).
    """
    k = int(k)
    d = float(d)
    H, W = image.shape[:2]

    # Смещения и пространственные веса (один раз на весь фильтр)
    offsets = [(dy, dx) for dy in range(-k, k + 1) for dx in range(-k, k + 1)]
    spatial = np.array(
        [np.exp(-(dx * dx + dy * dy) / (2.0 * k * k)) for dy, dx in offsets],
        dtype=np.float32,
    )

    # Паддинг (края — как cv2 BORDER_REPLICATE)
    padded = np.pad(image, ((k, k), (k, k), (0, 0)), mode="edge").astype(np.float32)
    center = padded[k:k + H, k:k + W]

    coef_d = 2.0 * d * d
    total = np.zeros_like(center)          # Σ I · W_st
    weight_sum = np.zeros_like(center)     # Σ W_st

    for (dy, dx), w_s in zip(offsets, spatial):
        sh = padded[k + dy:k + dy + H, k + dx:k + dx + W]
        diff2 = (sh - center) ** 2
        w_r = np.exp(-diff2 / coef_d)
        w = w_s * w_r
        total += sh * w
        weight_sum += w

    out = total / np.maximum(weight_sum, 1e-6)
    return np.clip(out, 0, 255).astype(np.uint8)