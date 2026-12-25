import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from core.registry import register_lab, ParamSpec


def _pad(image: np.ndarray, k: int) -> np.ndarray:
    """Паддинг «крайними» пикселями (аналог cv2.BORDER_REPLICATE)."""
    return np.pad(image, ((k, k), (k, k), (0, 0)), mode="edge")


def _erode(image: np.ndarray, k: int) -> np.ndarray:
    """Эрозия: минимум в окне (2k+1)×(2k+1), по каждому каналу."""
    k = int(k)
    N = 2 * k + 1
    H, W = image.shape[:2]
    padded = _pad(image, k)
    out = np.empty_like(image)
    for c in range(image.shape[2]):
        ch = padded[:, :, c]
        windows = sliding_window_view(ch, (N, N))          # (H, W, N, N)
        out[:, :, c] = windows.reshape(H, W, N * N).min(axis=2)
    return out


def _dilate(image: np.ndarray, k: int) -> np.ndarray:
    """Дилатация: максимум в окне (2k+1)×(2k+1)."""
    k = int(k)
    N = 2 * k + 1
    H, W = image.shape[:2]
    padded = _pad(image, k)
    out = np.empty_like(image)
    for c in range(image.shape[2]):
        ch = padded[:, :, c]
        windows = sliding_window_view(ch, (N, N))
        out[:, :, c] = windows.reshape(H, W, N * N).max(axis=2)
    return out


@register_lab(name="Эрозия", category="Морфология", live=True,
              params=[ParamSpec("ksize", "Ядро", kind="int",
                                minimum=3, maximum=31, default=3, step=2),
                      ParamSpec("iters", "Итераций", kind="int",
                                minimum=1, maximum=10, default=1, step=1)])
def erosion(image, ksize=3, iters=1):
    out = image
    for _ in range(int(iters)):
        out = _erode(out, int(ksize) // 2)
    return out


@register_lab(name="Дилатация", category="Морфология", live=True,
              params=[ParamSpec("ksize", "Ядро", kind="int",
                                minimum=3, maximum=31, default=3, step=2),
                      ParamSpec("iters", "Итераций", kind="int",
                                minimum=1, maximum=10, default=1, step=1)])
def dilation(image, ksize=3, iters=1):
    out = image
    for _ in range(int(iters)):
        out = _dilate(out, int(ksize) // 2)
    return out


@register_lab(name="Открытие", category="Морфология", live=True,
              params=[ParamSpec("ksize", "Ядро", kind="int",
                                minimum=3, maximum=31, default=3, step=2)])
def opening(image, ksize=3):
    k = int(ksize) // 2
    return _dilate(_erode(image, k), k)


@register_lab(name="Закрытие", category="Морфология", live=True,
              params=[ParamSpec("ksize", "Ядро", kind="int",
                                minimum=3, maximum=31, default=3, step=2)])
def closing(image, ksize=3):
    k = int(ksize) // 2
    return _erode(_dilate(image, k), k)


@register_lab(name="Верх шляпы (Top-Hat)", category="Морфология", live=True,
              params=[ParamSpec("ksize", "Ядро", kind="int",
                                minimum=3, maximum=31, default=15, step=2)])
def top_hat(image, ksize=15):
    k = int(ksize) // 2
    opened = _dilate(_erode(image, k), k)
    return np.clip(image.astype(np.int16) - opened.astype(np.int16), 0, 255).astype(np.uint8)


@register_lab(name="Низ шляпы (Black-Hat)", category="Морфология", live=True,
              params=[ParamSpec("ksize", "Ядро", kind="int",
                                minimum=3, maximum=31, default=15, step=2)])
def black_hat(image, ksize=15):
    k = int(ksize) // 2
    closed = _erode(_dilate(image, k), k)
    return np.clip(closed.astype(np.int16) - image.astype(np.int16), 0, 255).astype(np.uint8)