from __future__ import annotations
import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap, QPainter, QColor, QPen
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QTableWidget, QTableWidgetItem, QLabel,
    QPushButton, QHeaderView, QAbstractItemView,
)
from core.metrics import compute_metrics


def _histogram_pixmap(hist: np.ndarray, width: int = 700, height: int = 200) -> QPixmap:
    """Столбчатая гистограмма как QPixmap (логарифмическая шкала высот)."""
    pm = QPixmap(width, height)
    pm.fill(QColor(40, 40, 40))
    painter = QPainter(pm)

    log = np.log1p(hist.astype(np.float64))
    max_log = float(log.max()) if log.max() > 0 else 1.0

    bar_w = width / 256.0
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(120, 200, 255))

    for i in range(256):
        h = (log[i] / max_log) * (height - 10)
        if h > 0:
            x = int(i * bar_w)
            w = max(1, int(bar_w))
            painter.drawRect(x, height - int(h), w, int(h))

    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(QColor(200, 200, 200), 1))
    painter.drawRect(0, 0, width - 1, height - 1)
    painter.end()
    return pm


class MetricsDialog(QDialog):
    """Create window with dialog (metrics info)"""
    def __init__(self, image: np.ndarray, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Количественные оценки изображения")
        self.resize(760, 560)

        m = compute_metrics(image)

        # Set table widget
        table = QTableWidget(11, 2, self)
        table.setHorizontalHeaderLabels(["Параметр", "Значение"])
        table.verticalHeader().setVisible(False)
        table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents)
        table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch)

        rows = [
            ("Контраст (Kn)", f"{m['contrast_kn']:.4f}"),
            ("Число уровней (N)", f"{m['levels']}"),
            ("Число уровней (Nn)", f"{m['levels_n']:.4f}"),
            ("Средняя яркость (L_average)", f"{m['brightness']}"),
            ("СКО (Sigma)", f"{m['sigma']:.4f}"),
            ("Энтропия (H)", f"{m['entropy']:.4f}"),
            ("Min / Max яркость", f"{m['min_val']} / {m['max_val']}"),
            ("Sigma_n", f"{m['sigma_n']:.4f}"),
            ("L_average_n", f"{m['brightness_n']:.4f}"),
            ("Entropy_n", f"{m['entropy_n']:.4f}"),
            ("ИПК (IQI)", f"{m['iqi']:.4f}"),
        ]

        # Write row date
        for row, (name, value) in enumerate(rows):
            table.setItem(row, 0, QTableWidgetItem(name))
            table.setItem(row, 1, QTableWidgetItem(value))
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)

        # Creat histogram
        hist_label = QLabel("Гистограмма яркости (логарифмическая шкала)")
        hist_img = QLabel()
        hist_img.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hist_img.setPixmap(_histogram_pixmap(m["histogram"], 700, 200))

        # Creat button
        close_btn = QPushButton("Закрыть")
        close_btn.clicked.connect(self.accept)

        # Creat vertiral box layout
        layout = QVBoxLayout(self)
        layout.addWidget(table)
        layout.addWidget(hist_label)
        layout.addWidget(hist_img)
        layout.addWidget(close_btn, alignment=Qt.AlignmentFlag.AlignRight)