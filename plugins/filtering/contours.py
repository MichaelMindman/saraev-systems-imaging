import math
import numpy as np
from core.registry import register_lab, ParamSpec


# ---------- серый, свёртка 3x3, маски ----------
_GAUSS3 = np.array([
    [0.0113, 0.0838, 0.0113],
    [0.0838, 0.6193, 0.0838],
    [0.0113, 0.0838, 0.0113],
], dtype=np.float32)

_SOBEL_X = np.array([[-1, 0, 1], [-2, 0, 2], [-1, 0, 1]], dtype=np.float32)
_SOBEL_Y = np.array([[-1, -2, -1], [0, 0, 0], [1, 2, 1]], dtype=np.float32)


def _to_gray(image: np.ndarray) -> np.ndarray:
    if image.ndim == 2:
        return image.astype(np.float32)
    b = image[..., 0].astype(np.float32)
    g = image[..., 1].astype(np.float32)
    r = image[..., 2].astype(np.float32)
    return 0.3 * r + 0.59 * g + 0.11 * b


def _convolve3x3(gray: np.ndarray, kernel: np.ndarray) -> np.ndarray:
    padded = np.pad(gray, 1, mode="edge").astype(np.float32)
    H, W = gray.shape
    out = np.zeros((H, W), dtype=np.float32)
    for dy in range(3):
        for dx in range(3):
            w = float(kernel[dy, dx])
            if w != 0.0:
                out += w * padded[dy:dy + H, dx:dx + W]
    return out


def _otsu(gray_u8: np.ndarray) -> int:
    hist = np.bincount(gray_u8.ravel(), minlength=256)
    total = hist.sum()
    if total == 0:
        return 0
    sum_total = float(np.dot(np.arange(256), hist))
    w_b = 0.0
    sum_b = 0.0
    max_var = -1.0
    thresh = 0
    for t in range(256):
        w_b += hist[t]
        if w_b == 0:
            continue
        w_f = total - w_b
        if w_f == 0:
            break
        sum_b += t * hist[t]
        m_b = sum_b / w_b
        m_f = (sum_total - sum_b) / w_f
        var = w_b * w_f * (m_b - m_f) ** 2
        if var > max_var:
            max_var = var
            thresh = t
    return thresh


def _build_mask(image: np.ndarray, invert: bool) -> np.ndarray:
    gray = _to_gray(image)
    mid = np.count_nonzero((gray > 10) & (gray < 245)) / gray.size
    if mid < 0.05:
        return (gray > 128) if invert else (gray < 128)

    gray_s = _convolve3x3(gray, _GAUSS3)
    gx = _convolve3x3(gray_s, _SOBEL_X)
    gy = _convolve3x3(gray_s, _SOBEL_Y)
    mag = np.sqrt(gx * gx + gy * gy)
    mag_u8 = np.clip(mag, 0, 255).astype(np.uint8)
    t = _otsu(mag_u8)
    return mag_u8 > max(t, 15)


def _boundary_mask(mask: np.ndarray) -> np.ndarray:
    padded = np.pad(mask, 1, mode="constant", constant_values=False)
    all_fg = (
        padded[:-2, :-2] & padded[:-2, 1:-1] & padded[:-2, 2:] &
        padded[1:-1, :-2] & padded[1:-1, 2:] &
        padded[2:, :-2] & padded[2:, 1:-1] & padded[2:, 2:]
    )
    return mask & ~all_fg


# ---------- трассировка контура (Moore-Neighbor) ----------
_DIRS = [(0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1)]


def _trace_contour(mask: np.ndarray, x0: int, y0: int):
    H, W = mask.shape
    contour = [(x0, y0)]
    cur_x, cur_y = x0, y0
    back_idx = -1
    max_steps = H * W * 2
    for _ in range(max_steps):
        if back_idx == -1:
            start_i, count = 0, 8
        else:
            start_i, count = (back_idx + 1) % 8, 7
        found = False
        for i in range(count):
            d = (start_i + i) % 8
            dx, dy = _DIRS[d]
            nx, ny = cur_x + dx, cur_y + dy
            if 0 <= nx < W and 0 <= ny < H and mask[ny, nx]:
                if (nx, ny) == (x0, y0) and len(contour) > 2:
                    return contour, True
                back_idx = (d + 4) % 8
                cur_x, cur_y = nx, ny
                contour.append((nx, ny))
                found = True
                break
        if not found:
            break
    return contour, False


def _mark_visited(visited: np.ndarray, contour):
    H, W = visited.shape
    xs = np.array([p[0] for p in contour], dtype=np.int32)
    ys = np.array([p[1] for p in contour], dtype=np.int32)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            x2 = xs + dx
            y2 = ys + dy
            valid = (x2 >= 0) & (x2 < W) & (y2 >= 0) & (y2 < H)
            visited[y2[valid], x2[valid]] = True


# ---------- RDP (Дуглас–Пекер) ----------
def _point_line_dist(px, py, x1, y1, x2, y2):
    dx = x2 - x1
    dy = y2 - y1
    denom = math.hypot(dx, dy)
    if denom == 0:
        return math.hypot(px - x1, py - y1)
    return abs(dx * (py - y1) - dy * (px - x1)) / denom


def _rdp_open(points, eps, min_dist=0.01):
    n = len(points)
    if n <= 2:
        return points[:]
    keep = [False] * n
    keep[0] = keep[-1] = True
    stack = [(0, n - 1)]
    while stack:
        start, end = stack.pop()
        if end <= start + 1:
            continue
        x1, y1 = points[start]
        x2, y2 = points[end]
        max_d = -1.0
        max_i = start
        for i in range(start + 1, end):
            d = _point_line_dist(points[i][0], points[i][1], x1, y1, x2, y2)
            if d > max_d:
                max_d = d
                max_i = i
        if (end - start) > eps and max_d > min_dist:
            keep[max_i] = True
            stack.append((start, max_i))
            stack.append((max_i, end))
    return [points[i] for i in range(n) if keep[i]]


def _rdp_contour(points, eps, closed, min_dist=0.01):
    if not closed or len(points) < 4:
        return _rdp_open(points, eps, min_dist), closed
    x0, y0 = points[0]
    far_i = 0
    max_d = -1.0
    for i, (x, y) in enumerate(points):
        d = (x - x0) ** 2 + (y - y0) ** 2
        if d > max_d:
            max_d = d
            far_i = i
    if far_i == 0 or far_i == len(points) - 1:
        far_i = len(points) // 2
    arc1 = points[:far_i + 1]
    arc2 = points[far_i:] + [points[0]]
    a1 = _rdp_open(arc1, eps, min_dist)
    a2 = _rdp_open(arc2, eps, min_dist)
    combined = a1[:-1] + a2[:-1]
    return combined, True


# ---------- рисование без cv2 ----------
def _draw_line(out, x0, y0, x1, y1, color, thickness=1):
    H, W = out.shape[:2]
    x0, y0, x1, y1 = int(x0), int(y0), int(x1), int(y1)
    dx, dy = abs(x1 - x0), abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx - dy
    r = max(0, int(thickness) // 2)
    while True:
        for oy in range(-r, r + 1):
            for ox in range(-r, r + 1):
                if abs(ox) + abs(oy) <= r:
                    xx, yy = x0 + ox, y0 + oy
                    if 0 <= xx < W and 0 <= yy < H:
                        out[yy, xx] = color
        if x0 == x1 and y0 == y1:
            break
        e2 = 2 * err
        if e2 > -dy:
            err -= dy
            x0 += sx
        if e2 < dx:
            err += dx
            y0 += sy


def _draw_dot(out, x, y, color, radius=2):
    H, W = out.shape[:2]
    for oy in range(-radius, radius + 1):
        for ox in range(-radius, radius + 1):
            if ox * ox + oy * oy <= radius * radius:
                xx, yy = int(x) + ox, int(y) + oy
                if 0 <= xx < W and 0 <= yy < H:
                    out[yy, xx] = color


@register_lab(
    name="Кусочно-линейная аппроксимация контуров",
    category="Контуры",
    live=False,
    params=[
        ParamSpec("eps", "Эпсилон (макс. длина сегмента, точек)", kind="int",
                  minimum=1, maximum=200, default=12, step=1),
        ParamSpec("min_dist", "Мин. отклонение от прямой (px)", kind="float",
                  minimum=0.0, maximum=5.0, default=0.01, step=0.1),
        ParamSpec("min_length", "Мин. длина контура (точек)", kind="int",
                  minimum=3, maximum=200, default=15, step=1),
        ParamSpec("line_width", "Толщина линии", kind="int",
                  minimum=1, maximum=5, default=1, step=1),
        ParamSpec("show_points", "Показывать вершины", kind="bool", default=True),
        ParamSpec("overlay", "Наложить на изображение", kind="bool", default=False),
        ParamSpec("largest_only", "Только самый длинный контур", kind="bool", default=False),
        ParamSpec("invert", "Инвертировать (светлый контур)", kind="bool", default=False),
    ],
)
def contour_approximation(image, eps=12, min_dist=0.01, min_length=15,
                          line_width=1, show_points=True, overlay=False,
                          largest_only=False, invert=False):
    bgr = image if image.ndim == 3 else np.stack([image] * 3, axis=2)
    mask = _build_mask(bgr, bool(invert))
    if not np.any(mask):
        return bgr.copy()

    bmask = _boundary_mask(mask)
    coords = np.argwhere(bmask)
    visited = np.zeros_like(mask, dtype=bool)

    all_contours = []
    for (y0, x0) in coords:
        if visited[y0, x0]:
            continue
        contour, closed = _trace_contour(bmask, int(x0), int(y0))
        _mark_visited(visited, contour)
        if len(contour) >= int(min_length):
            all_contours.append((contour, closed))

    if not all_contours:
        return bgr.copy()
    if largest_only:
        all_contours.sort(key=lambda c: len(c[0]), reverse=True)
        all_contours = all_contours[:1]

    out = bgr.copy() if overlay else np.full_like(bgr, 255)
    line_color = (255, 0, 0)
    point_color = (0, 0, 255)
    drawn = False

    for contour, closed in all_contours:
        approx, closed = _rdp_contour(contour, float(eps), closed, float(min_dist))
        if len(approx) < 2:
            continue
        drawn = True
        for i in range(len(approx) - 1):
            _draw_line(out, *approx[i], *approx[i + 1], line_color, int(line_width))
        if closed:
            _draw_line(out, *approx[-1], *approx[0], line_color, int(line_width))
        if show_points:
            for (x, y) in approx:
                _draw_dot(out, x, y, point_color, radius=max(1, int(line_width)))

    return out if drawn else bgr.copy()