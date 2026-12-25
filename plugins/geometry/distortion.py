import numpy as np
from core.registry import register_lab, ParamSpec


def _bilinear_sample(img, x_src, y_src, bg=0):
    H, W = img.shape[:2]
    x0 = np.floor(x_src).astype(np.int32)
    y0 = np.floor(y_src).astype(np.int32)
    dx = (x_src - x0)[..., None]
    dy = (y_src - y0)[..., None]

    x0c = np.clip(x0, 0, W - 1)
    x1c = np.clip(x0 + 1, 0, W - 1)
    y0c = np.clip(y0, 0, H - 1)
    y1c = np.clip(y0 + 1, 0, H - 1)

    I00 = img[y0c, x0c].astype(np.float32)
    I10 = img[y0c, x1c].astype(np.float32)
    I01 = img[y1c, x0c].astype(np.float32)
    I11 = img[y1c, x1c].astype(np.float32)

    out = (I00 * (1 - dx) * (1 - dy) +
           I10 * dx * (1 - dy) +
           I01 * (1 - dx) * dy +
           I11 * dx * dy)

    valid = (x_src >= 0) & (x_src <= W - 1) & (y_src >= 0) & (y_src <= H - 1)
    out[~valid] = bg
    return np.clip(out, 0, 255).astype(np.uint8)


def _solve_undistort_r(r_d: np.ndarray, k1: float, iters: int = 10) -> np.ndarray:
    """Решить r + k1·r³ = r_d (r ≥ 0) методом Ньютона."""
    r = r_d.copy()
    for _ in range(iters):
        f = r + k1 * r * r * r - r_d
        df = 1.0 + 3.0 * k1 * r * r
        # защита от нулевого/отрицательного знаменателя
        df = np.where(np.abs(df) < 1e-6, np.sign(df + 1e-12) * 1e-6 + 1e-6, df)
        r_new = r - f / df
        r_new = np.maximum(r_new, 0.0)
        r = np.where(np.isfinite(r_new), r_new, r)
    # где Ньютон не сошёлся — оставляем r_d (нет искажения в этой точке)
    residual = np.abs(r + k1 * r * r * r - r_d)
    r = np.where(residual > 1e-2, r_d, r)
    return r


@register_lab(
    name="Дисторсия Брауна",
    category="Геометрия",
    live=True,
    params=[
        ParamSpec("k1", "k1 (радиальный, безразм.)", kind="float",
                  minimum=-0.6, maximum=0.6, default=0.2, step=0.01),
        ParamSpec("expand", "Расширить холст (+10% с каждой стороны)",
                  kind="bool", default=False),
        ParamSpec("bg", "Цвет фона (0-255)", kind="int",
                  minimum=0, maximum=255, default=0, step=1),
    ],
)
def brown_distortion(image, k1=0.2, expand=False, bg=0):
    """Радиальная дисторсия Брауна первого порядка:
        r_d = r · (1 + k1 · r²),  r — нормированное расстояние от центра.

    Обратное отображение + билинейная интерполяция.
    k1 > 0: края растягиваются наружу (похоже на устранение «бочки»
            или внесение «подушки»);
    k1 < 0: края сжимаются внутрь (похоже на устранение «подушки»
            или внесение «бочки»);
    k1 = 0: без изменений.

    Связь с лабой: k1 = d · (max(W, H)/2)².
      d =  3e-7 при 1920×1080  → k1 ≈  0.28;
      d = -9e-7 при  706×584   → k1 ≈ -0.11.
    """
    H, W = image.shape[:2]
    k1 = float(k1)

    scale = max(W, H) / 2.0
    cx = (W - 1) / 2.0
    cy = (H - 1) / 2.0

    pad = int(round(max(W, H) * 0.1)) if bool(expand) else 0
    W_out = W + 2 * pad
    H_out = H + 2 * pad
    cx_out = cx + pad
    cy_out = cy + pad

    xs = np.arange(W_out, dtype=np.float64)
    ys = np.arange(H_out, dtype=np.float64)
    X, Y = np.meshgrid(xs, ys)

    xn = (X - cx_out) / scale
    yn = (Y - cy_out) / scale
    r_d = np.sqrt(xn * xn + yn * yn)

    if abs(k1) < 1e-9:
        x_src = X - pad
        y_src = Y - pad
    else:
        r = _solve_undistort_r(r_d, k1)
        ratio = np.where(r_d > 1e-9, r / np.maximum(r_d, 1e-9), 1.0)
        x_src_n = xn * ratio
        y_src_n = yn * ratio
        x_src = x_src_n * scale + cx
        y_src = y_src_n * scale + cy

    return _bilinear_sample(image, x_src, y_src, int(bg))