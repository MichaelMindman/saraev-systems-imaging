import numpy as np
from core.registry import register_lab, ParamSpec


def _to_gray(image: np.ndarray) -> np.ndarray:
    """Y = 0.3R + 0.59G + 0.11B (вход — BGR)."""
    b = image[..., 0].astype(np.float32)
    g = image[..., 1].astype(np.float32)
    r = image[..., 2].astype(np.float32)
    return 0.3 * r + 0.59 * g + 0.11 * b


def _convolve3x3(gray: np.ndarray, kernel: np.ndarray) -> np.ndarray:
    """Свёртка 3×3 через сдвиги (паддинг — крайними пикселями)."""
    padded = np.pad(gray, 1, mode="edge").astype(np.float32)
    H, W = gray.shape
    out = np.zeros((H, W), dtype=np.float32)
    for dy in range(3):
        for dx in range(3):
            w = float(kernel[dy, dx])
            if w != 0.0:
                out += w * padded[dy:dy + H, dx:dx + W]
    return out


_GAUSS3 = np.array([
    [0.0113, 0.0838, 0.0113],
    [0.0838, 0.6193, 0.0838],
    [0.0113, 0.0838, 0.0113],
], dtype=np.float32)

_PREWITT_X = np.array([[-1, 0, 1], [-1, 0, 1], [-1, 0, 1]], dtype=np.float32)
_PREWITT_Y = np.array([[-1, -1, -1], [0, 0, 0], [1, 1, 1]], dtype=np.float32)
_SOBEL_X = np.array([[-1, 0, 1], [-2, 0, 2], [-1, 0, 1]], dtype=np.float32)
_SOBEL_Y = np.array([[-1, -2, -1], [0, 0, 0], [1, 2, 1]], dtype=np.float32)


def _gradient(image: np.ndarray, kx: np.ndarray, ky: np.ndarray,
              smooth: bool, gain: float) -> np.ndarray:
    gray = _to_gray(image)
    if smooth:
        gray = _convolve3x3(gray, _GAUSS3)
    gx = _convolve3x3(gray, kx)
    gy = _convolve3x3(gray, ky)
    mag = np.sqrt(gx * gx + gy * gy) * gain
    mag = np.clip(mag, 0, 255).astype(np.uint8)
    return np.stack([mag, mag, mag], axis=2)


@register_lab(
    name="Границы Превитта",
    category="Границы",
    live=True,
    params=[
        ParamSpec("smooth", "Предв. сглаживание (3×3)", kind="bool", default=True),
        ParamSpec("gain", "Усиление", kind="float",
                  minimum=0.1, maximum=3.0, default=1.0, step=0.1),
    ],
)
def prewitt(image, smooth=True, gain=1.0):
    return _gradient(image, _PREWITT_X, _PREWITT_Y, bool(smooth), float(gain))


@register_lab(
    name="Границы Собеля",
    category="Границы",
    live=True,
    params=[
        ParamSpec("smooth", "Предв. сглаживание (3×3)", kind="bool", default=True),
        ParamSpec("gain", "Усиление", kind="float",
                  minimum=0.1, maximum=3.0, default=1.0, step=0.1),
    ],
)
def sobel(image, smooth=True, gain=1.0):
    return _gradient(image, _SOBEL_X, _SOBEL_Y, bool(smooth), float(gain))