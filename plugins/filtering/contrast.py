import numpy as np
from core.registry import register_lab, ParamSpec


def _to_gray(image: np.ndarray) -> np.ndarray:
    """Y = 0.3R + 0.59G + 0.11B (вход — BGR) → uint8 (H, W)."""
    if image.ndim == 2:
        return image.astype(np.uint8)
    b = image[..., 0].astype(np.float32)
    g = image[..., 1].astype(np.float32)
    r = image[..., 2].astype(np.float32)
    return np.clip(0.3 * r + 0.59 * g + 0.11 * b, 0, 255).astype(np.uint8)


def _ensure_bgr(gray2d: np.ndarray) -> np.ndarray:
    return np.stack([gray2d, gray2d, gray2d], axis=2)


@register_lab(
    name="Линейное контрастирование",
    category="Контрастирование",
    live=True,
    params=[
        ParamSpec("percent", "Порог Δ, % (авто)", kind="float",
                  minimum=0.1, maximum=50.0, default=5.0, step=0.5),
        ParamSpec("auto", "Авто (L/R по порогу)", kind="bool", default=True),
        ParamSpec("left", "L (ручной, 0–254)", kind="int",
                  minimum=0, maximum=254, default=0, step=1),
        ParamSpec("right", "R (ручной, 1–255)", kind="int",
                  minimum=1, maximum=255, default=255, step=1),
        ParamSpec("to_gray", "В серое", kind="bool", default=False),
    ],
)
def linear_contrast(image, percent=5.0, auto=True, left=0, right=255, to_gray=False):
    """Линейное контрастирование (по лабе):
    delta = (size/256) · (percent/100);
    L — первый уровень, где hist >= delta; R — последний;
    d = 255 / (R − L); I_new = (I − L)·d; clip 0..255.
    """
    H, W = image.shape[:2]
    size = H * W

    if bool(to_gray):
        work = _ensure_bgr(_to_gray(image))
    else:
        work = image

    gray = _to_gray(image)
    hist = np.bincount(gray.ravel(), minlength=256)

    if bool(auto):
        delta = (size / 256.0) * (float(percent) / 100.0)
        idx = np.nonzero(hist >= delta)[0]
        L = int(idx[0]) if idx.size else 0
        R = int(idx[-1]) if idx.size else 255
    else:
        L = int(left)
        R = int(right)

    if R <= L:
        R = min(255, L + 1)

    d = 255.0 / (R - L)
    out = (work.astype(np.float32) - L) * d
    return np.clip(out, 0, 255).astype(np.uint8)


@register_lab(
    name="Эквализация гистограммы",
    category="Контрастирование",
    live=True,
    params=[
        ParamSpec("per_channel", "По каналам (стандарт)", kind="bool", default=False),
        ParamSpec("to_gray", "В серое", kind="bool", default=False),
    ],
)
def equalize_histogram(image, per_channel=False, to_gray=False):
    """Эквализация гистограммы.

    per_channel=False (как в лабе): CDF строится по гистограмме СЕРОГО
        и применяется к каждому каналу по отдельности.
    per_channel=True (стандарт): CDF строится и применяется по каждому
        каналу отдельно.
    """
    if bool(to_gray):
        work = _ensure_bgr(_to_gray(image))
    else:
        work = image

    H, W = work.shape[:2]
    size = H * W

    if bool(per_channel):
        out = np.empty_like(work)
        for c in range(3):
            ch = work[..., c]
            hist = np.bincount(ch.ravel(), minlength=256)
            cdf = np.cumsum(hist)
            lut = np.round(cdf * 255.0 / size).astype(np.uint8)
            out[..., c] = lut[ch]
        return out

    # как в лабе: CDF серого → LUT → применить к каждому каналу
    gray = _to_gray(image)
    hist = np.bincount(gray.ravel(), minlength=256)
    cdf = np.cumsum(hist)
    lut = np.round(cdf * 255.0 / size).astype(np.uint8)
    return lut[work]