import numpy as np
from core.registry import register_lab, ParamSpec


def _to_gray_u8(image: np.ndarray) -> np.ndarray:
    """Y = 0.3R + 0.59G + 0.11B (вход — BGR) → uint8 (H, W)."""
    if image.ndim == 2:
        return np.clip(image, 0, 255).astype(np.uint8)
    b = image[..., 0].astype(np.float32)
    g = image[..., 1].astype(np.float32)
    r = image[..., 2].astype(np.float32)
    return np.clip(0.3 * r + 0.59 * g + 0.11 * b, 0, 255).astype(np.uint8)


def _integral_int64(arr: np.ndarray) -> np.ndarray:
    """Integral (summed-area) image: shape (H+1, W+1), int64.
    S[i+1, j+1] = сумма arr[0..i, 0..j].
    """
    s = np.zeros((arr.shape[0] + 1, arr.shape[1] + 1), dtype=np.int64)
    s[1:, 1:] = arr
    np.cumsum(s, axis=0, out=s)
    np.cumsum(s, axis=1, out=s)
    return s


def _local_sigma_integral(gray_u8: np.ndarray, k: int) -> np.ndarray:
    """Локальное СКО окна N×N (N = 2k+1) через интегральное изображение.

    Дисперсия в окне:  D = E[I²] − (E[I])²
    E[I]   = S1 / N²       (S1 — сумма I по окну)
    E[I²]  = S2 / N²       (S2 — сумма I² по окну)
    σ      = sqrt(max(D, 0))
    S1 и S2 берутся из двух интегральных изображений (I и I²) за 4 обращения.
    """
    H, W = gray_u8.shape
    padded = np.pad(gray_u8, ((k, k), (k, k)), mode="edge")

    s1 = _integral_int64(padded.astype(np.int64))
    sq = padded.astype(np.int64)
    sq *= sq
    s2 = _integral_int64(sq)

    N = 2 * k + 1
    area = float(N * N)

    ys = np.arange(H, dtype=np.int64)[:, None]
    xs = np.arange(W, dtype=np.int64)[None, :]
    y2 = ys + N
    x2 = xs + N

    S1 = s1[y2, x2] - s1[ys, x2] - s1[y2, xs] + s1[ys, xs]
    S2 = s2[y2, x2] - s2[ys, x2] - s2[y2, xs] + s2[ys, xs]

    mean = S1.astype(np.float64) / area
    var = S2.astype(np.float64) / area - mean * mean
    return np.sqrt(np.maximum(var, 0.0))


@register_lab(
    name="Локальное СКО (интегральное изображение)",
    category="Дифференциальные и интегральные",
    live=True,
    params=[
        ParamSpec("k", "K (радиус, окно N=2K+1)", kind="int",
                  minimum=1, maximum=40, default=7, step=1),
        ParamSpec("gain", "Усиление (×)", kind="float",
                  minimum=0.5, maximum=5.0, default=1.0, step=0.1),
    ],
)
def local_sigma(image, k=7, gain=1.0):
    """СКО (σ) в окне N×N через интегральное изображение (лаба 4 СТЗ).

    Окно N=2K+1:  K=7 → 15×15,  K=15 → 31×31,  K=20 → 41×41.
    Выход — σ (0..255, с усилением gain). Ровные области → чёрные,
    перепады яркости / контуры → светлые.
    """
    gray = _to_gray_u8(image)
    sigma = _local_sigma_integral(gray, int(k)) * float(gain)
    out = np.clip(sigma, 0, 255).astype(np.uint8)
    return np.stack([out, out, out], axis=2)