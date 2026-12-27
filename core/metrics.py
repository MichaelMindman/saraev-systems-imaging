from __future__ import annotations
import math
import numpy as np


def _to_gray(image: np.ndarray) -> np.ndarray:
    """Y = 0.3R + 0.59G + 0.11B (вход — BGR)."""
    if image.ndim == 2:
        return image.astype(np.uint8)
    b = image[..., 0].astype(np.float32)
    g = image[..., 1].astype(np.float32)
    r = image[..., 2].astype(np.float32)
    gray = np.round(0.3 * r + 0.59 * g + 0.11 * b)
    return np.clip(gray, 0, 255).astype(np.uint8)


def compute_metrics(image: np.ndarray) -> dict:
    """Количественные оценки качества изображения (лаба №6).

    Возвращает словарь: gray, histogram, min_val, max_val, contrast_kn,
    levels, levels_n, brightness, sigma, entropy, sigma_n, brightness_n,
    entropy_n, iqi.
    """
    gray = _to_gray(image)
    H, W = gray.shape
    total = H * W

    hist = np.bincount(gray.ravel(), minlength=256).astype(np.int64)
    p = hist.astype(np.float64) / total

    levels = int(np.count_nonzero(hist > 0))
    levels_n = levels / 256.0

    brightness = int(np.sum(gray, dtype=np.int64) / total)
    min_val = int(gray.min())
    max_val = int(gray.max())
    contrast_kn = (max_val - min_val) / 255.0

    p_nz = p[p > 0]
    entropy = float(-np.sum(p_nz * np.log2(p_nz)))

    levels_idx = np.arange(256, dtype=np.float64)
    var = float(np.sum(p * (levels_idx - brightness) ** 2))
    sigma = math.sqrt(max(var, 0.0))

    sigma_n = sigma / 50.0 if sigma <= 50 else (100.0 - sigma) / 50.0
    if brightness <= 107:
        brightness_n = brightness / 128.0
    else:
        brightness_n = (255.0 - brightness) / 128.0
    entropy_n = entropy / 8.0

    iqi = (0.33 * brightness_n +
           0.27 * sigma_n +
           0.20 * contrast_kn +
           0.13 * levels_n +
           0.07 * entropy_n)

    return {
        "gray": gray,
        "histogram": hist,
        "min_val": min_val,
        "max_val": max_val,
        "contrast_kn": contrast_kn,
        "levels": levels,
        "levels_n": levels_n,
        "brightness": brightness,
        "sigma": sigma,
        "entropy": entropy,
        "sigma_n": sigma_n,
        "brightness_n": brightness_n,
        "entropy_n": entropy_n,
        "iqi": iqi,
    }