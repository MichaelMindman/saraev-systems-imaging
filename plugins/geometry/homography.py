import math
import numpy as np
from core.registry import register_lab, ParamSpec


def solve_homography(src_pts, dst_pts):
    """Вычисляет матрицу гомографии H (3×3) по 4 парам точек.
    src_pts — 4 точки (x, y) на первом изображении,
    dst_pts — 4 соответствующие точки (x', y') на втором.
    Возвращает H такую, что dst ~ H * src (в однородных координатах).
    """
    A = []
    b = []
    for (x, y), (xp, yp) in zip(src_pts, dst_pts):
        A.append([x, y, 1, 0, 0, 0, -xp * x, -xp * y])
        b.append(xp)
        A.append([0, 0, 0, x, y, 1, -yp * x, -yp * y])
        b.append(yp)
    A = np.array(A, dtype=np.float64)
    b = np.array(b, dtype=np.float64)
    h = np.linalg.solve(A, b)
    return np.array([[h[0], h[1], h[2]],
                     [h[3], h[4], h[5]],
                     [h[6], h[7], 1.0]], dtype=np.float64)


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


@register_lab(
    name="Гомография (ручной ввод H)",
    category="Геометрия",
    live=True,
    params=[
        ParamSpec("h11", "h11", kind="float",
                  minimum=-10.0, maximum=10.0, default=1.0, step=0.01),
        ParamSpec("h12", "h12", kind="float",
                  minimum=-10.0, maximum=10.0, default=0.0, step=0.01),
        ParamSpec("h13", "h13", kind="float",
                  minimum=-2000.0, maximum=2000.0, default=0.0, step=1.0),
        ParamSpec("h21", "h21", kind="float",
                  minimum=-10.0, maximum=10.0, default=0.0, step=0.01),
        ParamSpec("h22", "h22", kind="float",
                  minimum=-10.0, maximum=10.0, default=1.0, step=0.01),
        ParamSpec("h23", "h23", kind="float",
                  minimum=-2000.0, maximum=2000.0, default=0.0, step=1.0),
        ParamSpec("h31", "h31", kind="float",
                  minimum=-1.0, maximum=1.0, default=0.0, step=0.01),
        ParamSpec("h32", "h32", kind="float",
                  minimum=-1.0, maximum=1.0, default=0.0, step=0.01),
        ParamSpec("expand", "Расширять холст", kind="bool", default=False),
        ParamSpec("bg", "Цвет фона (0-255)", kind="int",
                  minimum=0, maximum=255, default=0, step=1),
    ],
)
def homography_transform(image, h11=1.0, h12=0.0, h13=0.0,
                         h21=0.0, h22=1.0, h23=0.0,
                         h31=0.0, h32=0.0, expand=False, bg=0):
    H, W = image.shape[:2]
    Hm = np.array([[float(h11), float(h12), float(h13)],
                   [float(h21), float(h22), float(h23)],
                   [float(h31), float(h32), 1.0]], dtype=np.float64)

    if abs(np.linalg.det(Hm)) < 1e-12:
        return image.copy()

    if bool(expand):
        corners = np.array([[0, 0, 1],
                            [W - 1, 0, 1],
                            [0, H - 1, 1],
                            [W - 1, H - 1, 1]], dtype=np.float64)
        proj = (Hm @ corners.T).T
        ws = proj[:, 2]
        if np.all(np.abs(ws) > 1e-6) and np.all(np.isfinite(ws)):
            xs = proj[:, 0] / ws
            ys = proj[:, 1] / ws
            min_x, max_x = float(xs.min()), float(xs.max())
            min_y, max_y = float(ys.min()), float(ys.max())
            W_out = int(math.ceil(max_x - min_x)) + 1
            H_out = int(math.ceil(max_y - min_y)) + 1
            if 0 < W_out <= 10000 and 0 < H_out <= 10000:
                T = np.array([[1, 0, -min_x],
                              [0, 1, -min_y],
                              [0, 0, 1]], dtype=np.float64)
                H_final = T @ Hm
            else:
                W_out, H_out = W, H
                H_final = Hm
        else:
            W_out, H_out = W, H
            H_final = Hm
    else:
        W_out, H_out = W, H
        H_final = Hm

    H_inv = np.linalg.inv(H_final)

    xs = np.arange(W_out)
    ys = np.arange(H_out)
    X, Y = np.meshgrid(xs, ys)
    ones = np.ones_like(X, dtype=np.float64)
    P = np.stack([X, Y, ones], axis=-1).astype(np.float64)
    src = P @ H_inv.T
    w = src[..., 2]
    valid_w = np.abs(w) > 1e-6
    x_src = np.where(valid_w, src[..., 0] / np.where(valid_w, w, 1.0), -1.0)
    y_src = np.where(valid_w, src[..., 1] / np.where(valid_w, w, 1.0), -1.0)

    return _bilinear_sample(image, x_src, y_src, int(bg))