# image_model.py

from __future__ import annotations
from dataclasses import dataclass, field
from pathlib import Path
import cv2
import numpy as np


@dataclass
class HistoryEntry:
    label: str
    image: np.ndarray


@dataclass
class ImageModel:
    entries: list[HistoryEntry] = field(default_factory=list)
    position: int = -1          # индекс текущей записи
    path: Path | None = None

    # --- состояние ---
    @property
    def has_image(self) -> bool:
        return 0 <= self.position < len(self.entries)

    @property
    def image(self) -> np.ndarray | None:
        if not self.has_image:
            return None
        return self.entries[self.position].image

    @property
    def can_undo(self) -> bool:
        return self.position > 0

    @property
    def can_redo(self) -> bool:
        return self.position + 1 < len(self.entries)

    @property
    def history_labels(self) -> list[str]:
        return [e.label for e in self.entries]

    # --- действия ---
    def load(self, path: str | Path) -> None:
        p = Path(path)
        data = np.fromfile(str(p), dtype=np.uint8)
        img = cv2.imdecode(data, cv2.IMREAD_COLOR)
        if img is None:
            raise ValueError(f"Не удалось открыть изображение: {p}")
        self.path = p
        self.entries = [HistoryEntry(f"Открыт {p.name}", img)]
        self.position = 0

    def save(self, path: str | Path) -> Path:
        """Сохранить текущее изображение (состояние «После») в файл.
        Возвращает фактический путь (с добавленным расширением, если его не было).
        """
        if not self.has_image:
            raise ValueError("Нет изображения для сохранения")
        p = Path(path)
        ext = p.suffix.lower()
        if not ext:
            ext = ".png"
            p = p.with_suffix(ext)
        params = []
        if ext in (".jpg", ".jpeg"):
            params = [cv2.IMWRITE_JPEG_QUALITY, 95]
        ok, buf = cv2.imencode(ext, self.image, params)
        if not ok:
            raise ValueError(f"Не удалось сохранить изображение: {p}")
        buf.tofile(str(p))          # tofile — чтобы работали пути с кириллицей
        return p

    def apply(self, label: str, new_image: np.ndarray) -> None:
        """Применить операцию: обрезать «будущее» и добавить новую запись."""
        if not self.has_image:
            return
        self.entries = self.entries[: self.position + 1]
        self.entries.append(HistoryEntry(label, new_image))
        self.position = len(self.entries) - 1

    def undo(self) -> bool:
        if not self.can_undo:
            return False
        self.position -= 1
        return True

    def redo(self) -> bool:
        if not self.can_redo:
            return False
        self.position += 1
        return True

    def goto(self, index: int) -> bool:
        if 0 <= index < len(self.entries):
            self.position = index
            return True
        return False

    def reset(self) -> bool:
        """Вернуться к исходному изображению (первой записи)."""
        if not self.entries:
            return False
        self.position = 0
        return True
