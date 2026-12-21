from __future__ import annotations
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap, QImage, QColor
from PySide6.QtWidgets import (
    QMainWindow, QFileDialog, QGraphicsScene, QGraphicsPixmapItem,
    QMessageBox, QGraphicsView,
)

from core.image_model import ImageModel
from core.registry import labs_by_category
from gui.control_panel import ControlPanel
from ui_mainwindow import Ui_MainWindow
import plugins


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.ui = Ui_MainWindow()
        self.ui.setupUi(self)
        self.setWindowTitle("Saraev Systems — Imaging")
        self.resize(1200, 800)

        self.model = ImageModel()

        # Сцены двух view
        self.scene_before = QGraphicsScene(self)
        self.scene_after = QGraphicsScene(self)
        self.ui.viewBefore.setScene(self.scene_before)
        self.ui.viewAfter.setScene(self.scene_after)
        for view in (self.ui.viewBefore, self.ui.viewAfter):
            view.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
            view.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
            view.setBackgroundBrush(QColor("#2b2b2b"))

        self._item_before: QGraphicsPixmapItem | None = None
        self._item_after: QGraphicsPixmapItem | None = None

        # Доки справа, вертикально
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.ui.dockOperations)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.ui.dockHistory)
        self.splitDockWidget(self.ui.dockOperations, self.ui.dockHistory, Qt.Orientation.Vertical)

        # Меню «Окна»
        self.ui.menuWindows.addAction(self.ui.dockOperations.toggleViewAction())
        self.ui.menuWindows.addAction(self.ui.dockHistory.toggleViewAction())

        # Плагины → ControlPanel в доке «Операции»
        plugins.load_all()
        self.control = ControlPanel(self)
        self.ui.dockOperations.setWidget(self.control)
        self.control.apply_requested.connect(self._on_apply_lab)

        # Меню «Фильтр» из реестра
        for category, labs in labs_by_category().items():
            submenu = self.ui.menuFilter.addMenu(category)
            for lab in labs:
                action = submenu.addAction(lab.name)
                action.triggered.connect(lambda checked=False, lab=lab: self._select_lab(lab))

        # Действия
        self.ui.actionOpen.triggered.connect(self._on_open)
        self.ui.actionQuit.triggered.connect(self.close)
        self.ui.actionAbout.triggered.connect(self._on_about)
        self.ui.actionUndo.triggered.connect(self._on_undo)
        self.ui.actionRedo.triggered.connect(self._on_redo)
        self.ui.actionReset.triggered.connect(self._on_reset)
        self.ui.actionSaveAs.triggered.connect(
            lambda: self.statusBar().showMessage("Сохранить как — будет позже")
        )
        self.ui.actionZoomIn.triggered.connect(
            lambda: self.statusBar().showMessage("Увеличить — будет позже")
        )
        self.ui.actionZoomOut.triggered.connect(
            lambda: self.statusBar().showMessage("Уменьшить — будет позже")
        )
        self.ui.actionZoom100.triggered.connect(
            lambda: self.statusBar().showMessage("100% — будет позже")
        )
        self.ui.actionFit.triggered.connect(
            lambda: self.statusBar().showMessage("По размеру — будет позже")
        )

        self.ui.listHistory.currentRowChanged.connect(self._on_history_row_changed)

        self._refresh_all()
        self.statusBar().showMessage("Готово. Файл → Открыть…")

    # ---------- выбор и применение плагина ----------
    def _select_lab(self, lab) -> None:
        self.control.set_lab(lab)
        self.statusBar().showMessage(f"Выбран фильтр: {lab.name}")

    def _on_apply_lab(self, lab, params) -> None:
        if not self.model.has_image:
            return
        result = lab.func(self.model.image.copy(), **params)
        self.model.apply(lab.name, result)
        self._refresh_all()
        self.statusBar().showMessage(f"Применено: {lab.name}")

    # ---------- действия ----------
    def _on_open(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Открыть изображение", "",
            "Изображения (*.png *.jpg *.jpeg *.bmp *.tif *.tiff);;Все файлы (*)",
        )
        if not path:
            return
        try:
            self.model.load(path)
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка", str(exc))
            return
        self._refresh_all()
        self.statusBar().showMessage(
            f"{Path(path).name} — {self.model.image.shape[1]}×{self.model.image.shape[0]}"
        )

    def _on_undo(self) -> None:
        if self.model.undo():
            self._refresh_all()
            self.statusBar().showMessage(
                f"Отменено → {self.model.entries[self.model.position].label}"
            )

    def _on_redo(self) -> None:
        if self.model.redo():
            self._refresh_all()
            self.statusBar().showMessage(
                f"Повторено → {self.model.entries[self.model.position].label}"
            )

    def _on_reset(self) -> None:
        if self.model.reset():
            self._refresh_all()
            self.statusBar().showMessage("Сброшено к исходному")

    def _on_history_row_changed(self, row: int) -> None:
        if row < 0:
            return
        if self.model.goto(row):
            self._refresh_all()

    def _on_about(self) -> None:
        QMessageBox.about(
            self, "О программе",
            "Saraev Systems — Imaging\n\n"
            "Учебный проект по обработке изображений (ЦОС).\n"
            "PySide6, OpenCV, NumPy."
        )

    # ---------- обновление интерфейса ----------
    def _refresh_all(self) -> None:
        self._update_views()
        self._update_history_panel()
        self._update_actions()

    def _update_views(self) -> None:
        self.scene_before.clear()
        self.scene_after.clear()
        self._item_before = None
        self._item_after = None
        if not self.model.has_image:
            return

        original = self.model.entries[0].image
        current = self.model.image

        self._item_before = self.scene_before.addPixmap(self._to_pixmap(original))
        self._item_after = self.scene_after.addPixmap(self._to_pixmap(current))

        for view, item in (
            (self.ui.viewBefore, self._item_before),
            (self.ui.viewAfter, self._item_after),
        ):
            view.fitInView(item, Qt.AspectRatioMode.KeepAspectRatio)

    @staticmethod
    def _to_pixmap(bgr) -> QPixmap:
        rgb = bgr[:, :, ::-1].copy()
        h, w, _ = rgb.shape
        qimg = QImage(rgb.data, w, h, 3 * w, QImage.Format.Format_RGB888)
        return QPixmap.fromImage(qimg)

    def _update_history_panel(self) -> None:
        self.ui.listHistory.blockSignals(True)
        self.ui.listHistory.clear()
        for entry in self.model.entries:
            self.ui.listHistory.addItem(entry.label)
        if self.model.has_image:
            self.ui.listHistory.setCurrentRow(self.model.position)
        self.ui.listHistory.blockSignals(False)

    def _update_actions(self) -> None:
        self.ui.actionUndo.setEnabled(self.model.can_undo)
        self.ui.actionRedo.setEnabled(self.model.can_redo)
        self.ui.actionReset.setEnabled(self.model.has_image and self.model.position > 0)