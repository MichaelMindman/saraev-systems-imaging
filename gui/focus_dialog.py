from __future__ import annotations
from pathlib import Path

import numpy as np

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap, QPainter, QColor, QPen, QImage
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout,
    QLabel, QPushButton, QSpinBox, QTableWidget, QTableWidgetItem,
    QFileDialog, QHeaderView, QAbstractItemView, QMessageBox,
)

from core.focus import (
    focus_stack_scores, best_frame_index, list_images_in_folder,
)


def load_bgr_qimage(path) -> np.ndarray | None:
    """Загрузка изображения через QImage → BGR uint8 (без cv2)."""
    qimg = QImage(str(path))
    if qimg.isNull():
        return None
    qimg = qimg.convertToFormat(QImage.Format.Format_BGR888)
    w, h = qimg.width(), qimg.height()
    ptr = qimg.constBits()
    arr = np.frombuffer(ptr, dtype=np.uint8).reshape(h, qimg.bytesPerLine())
    return arr[:, :w * 3].reshape(h, w, 3).copy()


def _plot_scores(scores: list[float], width: int = 560,
                 height: int = 200, best_idx: int = -1) -> QPixmap:
    pm = QPixmap(width, height)
    pm.fill(QColor(40, 40, 40))
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    if scores:
        n = len(scores)
        vmax = max(scores)
        vmin = min(scores)
        span = vmax - vmin if vmax > vmin else 1.0
        pad_l, pad_r, pad_t, pad_b = 50, 20, 20, 30
        plot_w = width - pad_l - pad_r
        plot_h = height - pad_t - pad_b

        painter.setPen(QPen(QColor(70, 70, 70), 1))
        for k in range(5):
            y = pad_t + int(plot_h * k / 4)
            painter.drawLine(pad_l, y, pad_l + plot_w, y)

        pts = []
        for i, s in enumerate(scores):
            x = pad_l + int(plot_w * i / max(n - 1, 1))
            y = pad_t + plot_h - int(plot_h * (s - vmin) / span)
            pts.append((x, y))

        painter.setPen(QPen(QColor(120, 200, 255), 2))
        for i in range(len(pts) - 1):
            painter.drawLine(*pts[i], *pts[i + 1])

        painter.setPen(Qt.PenStyle.NoPen)
        for i, (x, y) in enumerate(pts):
            color = QColor(255, 80, 80) if i == best_idx else QColor(120, 200, 255)
            painter.setBrush(color)
            painter.drawEllipse(x - 4, y - 4, 8, 8)

        painter.setPen(QColor(220, 220, 220))
        painter.drawText(4, pad_t + 10, f"{vmax:.0f}")
        painter.drawText(4, pad_t + plot_h + 4, f"{vmin:.0f}")
        painter.drawText(pad_l, height - 8, f"1..{n}")

    painter.end()
    return pm


class FocusDialog(QDialog):
    """Class for create window dialog for focus method"""
    open_best_requested = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Автофокус (Diagonal Laplacian)")
        self.resize(760, 620)

        self._folder: Path | None = None
        self._paths: list[Path] = []
        self._scores: list[float] = []
        self._best_idx: int = -1

        self._folder_label = QLabel("Папка не выбрана")
        open_btn = QPushButton("Выбрать папку…")
        open_btn.clicked.connect(self._on_choose_folder)

        row = QHBoxLayout()
        row.addWidget(QLabel("Папка с кадрами:"))
        row.addWidget(self._folder_label, 1)
        row.addWidget(open_btn)

        self._x_spin = QSpinBox()
        self._x_spin.setRange(0, 99999)
        self._x_spin.setValue(100)
        self._y_spin = QSpinBox()
        self._y_spin.setRange(0, 99999)
        self._y_spin.setValue(100)

        form = QFormLayout()
        form.addRow("X точки интереса:", self._x_spin)
        form.addRow("Y точки интереса:", self._y_spin)

        calc_btn = QPushButton("Вычислить")
        calc_btn.clicked.connect(self._on_calc)

        self._table = QTableWidget(0, 3, self)
        self._table.setHorizontalHeaderLabels(["№", "Файл", "Оценка"])
        self._table.verticalHeader().setVisible(False)
        self._table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents)
        self._table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch)
        self._table.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.ResizeToContents)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)

        self._plot = QLabel()
        self._plot.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._best_label = QLabel("—")
        self._open_best_btn = QPushButton("Загрузить лучший в редактор")
        self._open_best_btn.setEnabled(False)
        self._open_best_btn.clicked.connect(self._on_open_best)

        bottom = QHBoxLayout()
        bottom.addWidget(self._best_label, 1)
        bottom.addWidget(self._open_best_btn)

        close_btn = QPushButton("Закрыть")
        close_btn.clicked.connect(self.accept)

        layout = QVBoxLayout(self)
        layout.addLayout(row)
        layout.addLayout(form)
        layout.addWidget(calc_btn, alignment=Qt.AlignmentFlag.AlignRight)
        layout.addWidget(self._table, 1)
        layout.addWidget(self._plot)
        layout.addLayout(bottom)
        layout.addWidget(close_btn, alignment=Qt.AlignmentFlag.AlignRight)

    def _on_choose_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Папка с кадрами")
        if not folder:
            return
        self._folder = Path(folder)
        self._paths = list_images_in_folder(self._folder)
        self._folder_label.setText(
            f"{self._folder}  ({len(self._paths)} кадров)"
        )
        self._scores = []
        self._best_idx = -1
        self._table.setRowCount(0)
        self._plot.clear()
        self._best_label.setText("—")
        self._open_best_btn.setEnabled(False)

    def _on_calc(self) -> None:
        if not self._paths:
            QMessageBox.information(self, "Автофокус",
                                    "Сначала выберите папку с кадрами.")
            return

        x = int(self._x_spin.value())
        y = int(self._y_spin.value())

        images: list[np.ndarray] = []
        valid_paths: list[Path] = []
        skipped = 0
        for p in self._paths:
            img = load_bgr_qimage(p)
            if img is None:
                skipped += 1
                continue
            images.append(img)
            valid_paths.append(p)

        if not images:
            QMessageBox.warning(self, "Автофокус",
                                "Не удалось прочитать ни одного кадра.")
            return

        try:
            scores = focus_stack_scores(images, x, y)
        except ValueError as exc:
            QMessageBox.warning(self, "Автофокус", str(exc))
            return

        self._paths = valid_paths
        self._scores = scores
        self._best_idx = best_frame_index(scores)

        self._table.setRowCount(len(scores))
        for i, (p, s) in enumerate(zip(self._paths, scores)):
            item_no = QTableWidgetItem(str(i + 1))
            item_no.setTextAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            item_file = QTableWidgetItem(p.name)
            item_score = QTableWidgetItem(f"{s:.2f}")
            item_score.setTextAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            if i == self._best_idx:
                bold = item_no.font()
                bold.setBold(True)
                for it in (item_no, item_file, item_score):
                    it.setFont(bold)
                    it.setBackground(QColor(60, 90, 120))
            self._table.setItem(i, 0, item_no)
            self._table.setItem(i, 1, item_file)
            self._table.setItem(i, 2, item_score)

        self._plot.setPixmap(_plot_scores(scores, 560, 200, self._best_idx))

        if self._best_idx >= 0:
            bp = self._paths[self._best_idx]
            self._best_label.setText(
                f"Лучший кадр: № {self._best_idx + 1} — {bp.name} "
                f"(оценка {scores[self._best_idx]:.2f})"
            )
            self._open_best_btn.setEnabled(True)

        if skipped:
            QMessageBox.information(
                self, "Автофокус",
                f"Пропущено {skipped} кадр(ов) — не удалось прочитать."
            )

    def _on_open_best(self) -> None:
        if self._best_idx >= 0:
            self.open_best_requested.emit(str(self._paths[self._best_idx]))
            self.accept()