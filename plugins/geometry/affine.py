import math
import numpy as np
from core.registry import register_lab, ParamSpec


def _build_matrix(cx, cy, angle_deg, sx, sy, shx, shy, dx, dy, ref_x, ref_y):
    """Прямая матрица 3×3 (однородные координаты).
    Порядок: отражение → масштаб → сдвиг (shear) → поворот → перенос,
    всё относительно центра (cx, cy).
    ref_x — отражение относительно оси X (горизонтальной, меняет Y);
    ref_y — отражение относительно оси Y (вертикальной, меняет X).
    """
    rx = -1.0 if ref_y else 1.0
    ry = -1.0 if ref_x else 1.0

    M_ref = np.array([[rx, 0, 0], [0, ry, 0], [0, 0, 1]], dtype=np.float64)
    M_scale = np.array([[sx, 0, 0], [0, sy, 0], [0, 0, 1]], dtype=np.float64)
    M_shear = np.array([[1, shx, 0], [shy, 1, 0], [0, 0, 1]], dtype=np.float64)

    th = math.radians(angle_deg)
    c, s = math.cos(th), math.sin(th)
    # Поворот против часовой в экранных координатах (Y вниз):
    # x' = x·cos + y·sin,  y' = -x·sin + y·cos
    M_rot = np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]], dtype=np.float64)

    M_trans = np.array([[1, 0, dx], [0, 1, dy], [0, 0, 1]], dtype=np.float64)
    T_to = np.array([[1, 0, -cx], [0, 1, -cy], [0, 0, 1]], dtype=np.float64)
    T_from = np.array([[1, 0, cx], [0, 1, cy], [0, 0, 1]], dtype=np.float64)

    return M_trans @ T_from @ M_rot @ M_shear @ M_scale @ M_ref @ T_to


def _bilinear_sample(img, x_src, y_src, bg=0):
    """Билинейная выборка из img по вещественным координатам x_src, y_src."""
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


@register_lab(
    name="Аффинное преобразование",
    category="Геометрия",
    live=True,
    params=[
        ParamSpec("angle", "Угол поворота (°)", kind="float",
                  minimum=-180.0, maximum=180.0, default=0.0, step=1.0),
        ParamSpec("scale_x", "Масштаб X", kind="float",
                  minimum=0.1, maximum=3.0, default=1.0, step=0.1),
        ParamSpec("scale_y", "Масштаб Y", kind="float",
                  minimum=0.1, maximum=3.0, default=1.0, step=0.1),
        ParamSpec("shear_x", "Сдвиг X (shear)", kind="float",
                  minimum=-1.0, maximum=1.0, default=0.0, step=0.05),
        ParamSpec("shear_y", "Сдвиг Y (shear)", kind="float",
                  minimum=-1.0, maximum=1.0, default=0.0, step=0.05),
        ParamSpec("dx", "Перенос X (px)", kind="int",
                  minimum=-2000, maximum=2000, default=0, step=1),
        ParamSpec("dy", "Перенос Y (px)", kind="int",
                  minimum=-2000, maximum=2000, default=0, step=1),
        ParamSpec("reflect_x", "Отразить по оси X (гориз.)", kind="bool", default=False),
        ParamSpec("reflect_y", "Отразить по оси Y (верт.)", kind="bool", default=False),
        ParamSpec("expand", "Расширять холст", kind="bool", default=False),
        ParamSpec("bg", "Цвет фона (0-255)", kind="int",
                  minimum=0, maximum=255, default=0, step=1),
    ],
)
def affine_transform(image, angle=0.0, scale_x=1.0, scale_y=1.0,
                     shear_x=0.0, shear_y=0.0, dx=0, dy=0,
                     reflect_x=False, reflect_y=False, expand=False, bg=0):
    H, W = image.shape[:2]
    cx, cy = (W - 1) / 2.0, (H - 1) / 2.0

    M = _build_matrix(cx, cy, float(angle), float(scale_x), float(scale_y),
                      float(shear_x), float(shear_y), float(dx), float(dy),
                      bool(reflect_x), bool(reflect_y))

    if bool(expand):
        corners = np.array([
            [0, 0, 1],
            [W - 1, 0, 1],
            [0, H - 1, 1],
            [W - 1, H - 1, 1],
        ], dtype=np.float64)
        transformed = (M @ corners.T).T
        xs = transformed[:, 0] / transformed[:, 2]
        ys = transformed[:, 1] / transformed[:, 2]
        min_x, max_x = float(xs.min()), float(xs.max())
        min_y, max_y = float(ys.min()), float(ys.max())
        W_out = int(math.ceil(max_x - min_x)) + 1
        H_out = int(math.ceil(max_y - min_y)) + 1
        T_shift = np.array([[1, 0, -min_x],
                            [0, 1, -min_y],
                            [0, 0, 1]], dtype=np.float64)
        M_final = T_shift @ M
    else:
        W_out, H_out = W, H
        M_final = M

    M_inv = np.linalg.inv(M_final)

    xs = np.arange(W_out)
    ys = np.arange(H_out)
    X, Y = np.meshgrid(xs, ys)
    ones = np.ones_like(X, dtype=np.float64)
    P = np.stack([X, Y, ones], axis=-1).astype(np.float64)
    src = P @ M_inv.T
    x_src = src[..., 0] / src[..., 2]
    y_src = src[..., 1] / src[..., 2]

    return _bilinear_sample(image, x_src, y_src, int(bg))