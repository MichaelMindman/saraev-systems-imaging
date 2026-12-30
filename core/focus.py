from __future__ import annotations
import re
from pathlib import Path

import numpy as np


def to_gray(image: np.ndarray) -> np.ndarray:
    """BGR → gray uint8 (Y = 0.3R + 0.59G + 0.11B)."""
    if image.ndim == 2:
        return np.clip(image, 0, 255).astype(np.uint8)
    b = image[..., 0].astype(np.float32)
    g = image[..., 1].astype(np.float32)
    r = image[..., 2].astype(np.float32)
    return np.clip(0.3 * r + 0.59 * g + 0.11 * b, 0, 255).astype(np.uint8)

# Contur mask
_SQRT2_INV = 1.0 / np.sqrt(2.0)

_LX = np.array([[0, 0, 0], [-1, 2, -1], [0, 0, 0]], dtype=np.float32)
_LY = np.array([[0, -1, 0], [0, 2, 0], [0, -1, 0]], dtype=np.float32)
_LX1 = np.array([[0, 0, 1], [0, -2, 0], [1, 0, 0]], dtype=np.float32) * _SQRT2_INV
_LX2 = np.array([[1, 0, 0], [0, -2, 0], [0, 0, 1]], dtype=np.float32) * _SQRT2_INV
_MASKS = (_LX, _LY, _LX1, _LX2)


def diagonal_laplacian_score(gray: np.ndarray, x: int, y: int) -> float:
    """Diagonal Laplacian score в точке (x, y): 4 свёртки 3×3 + сумма |·|."""
    H, W = gray.shape
    if not (1 <= x < W - 1 and 1 <= y < H - 1):
        raise ValueError(
            f"Точка ({x}, {y}) вне диапазона [1..{W - 2}] × [1..{H - 2}]"
        )
    window = gray[y - 1:y + 2, x - 1:x + 2].astype(np.float32)
    return sum(abs(float(np.sum(window * m))) for m in _MASKS)


def focus_stack_scores(images: list[np.ndarray], x: int, y: int) -> list[float]:
    """Score nearest focuses area"""
    return [diagonal_laplacian_score(to_gray(img), x, y) for img in images]


def best_frame_index(scores: list[float]) -> int:
    """Return best of frame for the better focus area"""
    if not scores:
        return -1
    return int(np.argmax(scores))


_IMAGE_EXTS = {".bmp", ".png", ".jpg", ".jpeg", ".tif", ".tiff"}


def natural_key(p: Path):
    """Sort and order number of frame (1.bmp, 2.bmp ... n.bmp)"""
    return [int(t) if t.isdigit() else t.lower()
            for t in re.split(r"(\d+)", p.stem)]


def list_images_in_folder(folder) -> list[Path]:
    """ Assembler frame in order (1.bmp, 2.bmp ... n.bmp)"""
    root = Path(folder)
    return sorted(
        [p for p in root.iterdir()
         if p.is_file() and p.suffix.lower() in _IMAGE_EXTS],
        key=natural_key,
    )