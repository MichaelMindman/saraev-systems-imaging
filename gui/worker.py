from __future__ import annotations
from typing import Any, Callable

from PySide6.QtCore import QObject, Signal
import numpy as np


class FilterWorker(QObject):
    """Выполняет lab.func(image, **params) в рабочем потоке."""

    finished = Signal(object)   # np.ndarray — результат
    error = Signal(str)         # текст ошибки

    def __init__(self, func: Callable[..., np.ndarray],
                 image: np.ndarray, params: dict[str, Any]) -> None:
        super().__init__()
        self._func = func
        self._image = image
        self._params = params

    def run(self) -> None:
        try:
            result = self._func(self._image, **self._params)
        except Exception as exc:          # noqa: BLE001
            self.error.emit(str(exc))
        else:
            self.finished.emit(result)