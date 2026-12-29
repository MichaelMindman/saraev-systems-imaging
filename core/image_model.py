# image_model.py

# The responsibility of the image_model.py module is storing 
# and managing the state of the edited image and its history (undo/redo). 
# It is the "model" in the MVC sense: 
# it knows what the image is and where in the history we currently stand, 
# but not how to display it and how to process it.

from __future__ import annotations
from dataclasses import dataclass, field
from pathlib import Path
import cv2
import numpy as np


@dataclass
class HistoryEntry:
    """HistoryEntry — «запись истории: подпись + снимок»"""
    label: str
    image: np.ndarray


@dataclass
class ImageModel:
    """ImageModel — «документ + история с указателем position»"""
    entries: list[HistoryEntry] = field(default_factory=list)
    position: int = -1          # индекс текущей записи
    path: Path | None = None

    # --- состояние ---
    # Is there a current image (position within individual records)?
    # @property - turns a method into an attribute that can be accessed without parentheses:
    @property
    def has_image(self) -> bool:
        return 0 <= self.position < len(self.entries)

    # Getter of the current image
    @property
    def image(self) -> np.ndarray | None:
        if not self.has_image:
            return None
        return self.entries[self.position].image

    # Combination of “property-flag + refresh menu” 
    # Go to back
    @property
    def can_undo(self) -> bool:
        return self.position > 0

    # Go to forvard
    @property
    def can_redo(self) -> bool:
        return self.position + 1 < len(self.entries)

    # List with all redords of history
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
        """Центральный метод undo/redo-архитектуры.

        Применяет новую операцию: обрезает «отменённое будущее»
        (записи после текущего position), добавляет новую запись
        и сдвигает position на неё. Отменённые шаги теряются
        безвозвратно — ветвление истории не поддерживается.
        """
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

    # 'Jump' at history
    def goto(self, index: int) -> bool:
        if 0 <= index < len(self.entries):
            self.position = index
            return True
        return False

    # Reset to origine image
    def reset(self) -> bool:
        """Вернуться к исходному изображению (первой записи)."""
        if not self.entries:
            return False
        self.position = 0
        return True
