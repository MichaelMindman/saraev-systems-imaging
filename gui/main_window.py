from __future__ import annotations
from pathlib import Path

import cv2                              
import numpy as np                      
from gui.worker import FilterWorker 

from PySide6.QtCore import Qt, QEvent, QThread
from PySide6.QtGui import QPixmap, QImage, QColor
from PySide6.QtWidgets import (
    QMainWindow, QFileDialog, QGraphicsScene, QGraphicsPixmapItem,
    QMessageBox, QGraphicsView, QApplication, QLabel
)

from core.image_model import ImageModel
from core.registry import labs_by_category
from gui.control_panel import ControlPanel
from ui_mainwindow import Ui_MainWindow
import plugins
from gui.metrics_dialog import MetricsDialog
from gui.focus_dialog import FocusDialog
from PySide6.QtGui import QAction, QActionGroup
from gui.theme import load_theme, save_theme, apply_qss, apply_titlebar

import rc_icons
from gui.theme import (
    load_theme, save_theme, apply_qss, apply_titlebar, apply_action_icons,
)
from gui.help_dialog import HelpDialog

class MainWindow(QMainWindow):
    PREVIEW_MAX_SIDE = 1024             

    def __init__(self) -> None:
        super().__init__()
        self.ui = Ui_MainWindow()
        self.ui.setupUi(self)
        self.setWindowTitle("Saraev Systems — Imaging")
        self.resize(1200, 800)

        self._status_xy = QLabel("x: —  y: —")
        self._status_zoom = QLabel("100%")
        self._status_xy.setMinimumWidth(140)
        self._status_zoom.setMinimumWidth(70)
        self.statusBar().addPermanentWidget(self._status_xy)
        self.statusBar().addPermanentWidget(self._status_zoom)

        self.model = ImageModel()
        self._dark_theme = load_theme()
        _app = QApplication.instance()
        if _app is not None:
            apply_qss(_app, self._dark_theme)

        self._preview_image: np.ndarray | None = None
        self._setup_theme_actions()
        self._setup_action_icons()
        self._setup_help_action()

        self._busy = False
        self._thread: QThread | None = None
        self._worker: FilterWorker | None = None
        self._pending_lab = None        # LabSpec, чьё имя попадёт в историю

        # Сцены двух view
        self.scene_before = QGraphicsScene(self)
        self.scene_after = QGraphicsScene(self)
        self.ui.viewBefore.setScene(self.scene_before)
        self.ui.viewAfter.setScene(self.scene_after)
        for view in (self.ui.viewBefore, self.ui.viewAfter):
            view.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
            view.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
            view.setBackgroundBrush(QColor("#2b2b2b"))
            view.setMouseTracking(True)              
            view.viewport().setMouseTracking(True) 
            view.viewport().installEventFilter(self)  
             

        # Зум колесом (перехватываем wheel до QGraphicsView)
        self.ui.viewBefore.viewport().installEventFilter(self)
        self.ui.viewAfter.viewport().installEventFilter(self)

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
        self.control.preview_requested.connect(self._on_preview_lab)   

        # Меню «Фильтр» из реестра
        for category, labs in labs_by_category().items():
            submenu = self.ui.menuFilter.addMenu(category)
            for lab in labs:
                action = submenu.addAction(lab.name)
                action.triggered.connect(lambda checked=False, lab=lab: self._select_lab(lab))

        # Меню «Анализ» (подменю «Фильтр»)
        analysis_menu = self.ui.menuFilter.addMenu("Анализ")
        self._action_metrics = analysis_menu.addAction("Количественные оценки…")
        self._action_metrics.triggered.connect(self._on_metrics)
        self._action_autofocus = analysis_menu.addAction(
            "Автофокус (Diagonal Laplacian)…")
        self._action_autofocus.triggered.connect(self._on_autofocus)

        # Действия
        self.ui.actionOpen.triggered.connect(self._on_open)
        self.ui.actionQuit.triggered.connect(self.close)
        self.ui.actionAbout.triggered.connect(self._on_about)
        self.ui.actionUndo.triggered.connect(self._on_undo)
        self.ui.actionRedo.triggered.connect(self._on_redo)
        self.ui.actionReset.triggered.connect(self._on_reset)
        self.ui.actionSaveAs.triggered.connect(self._on_save_as)
        
        self.ui.actionZoomIn.triggered.connect(self._zoom_in)
        self.ui.actionZoomOut.triggered.connect(self._zoom_out)
        self.ui.actionZoom100.triggered.connect(self._zoom_100)
        self.ui.actionFit.triggered.connect(self._zoom_fit)

        self.ui.listHistory.currentRowChanged.connect(self._on_history_row_changed)

        self._refresh_all()
        self.statusBar().showMessage("Готово. Файл → Открыть…")

        
    # ---------- выбор и применение плагина ----------
    def _select_lab(self, lab) -> None:
        if self._busy:
            return
        self._clear_preview()           # вернуть viewAfter к модели
        self.control.set_lab(lab)
        self.statusBar().showMessage(f"Выбран фильтр: {lab.name}")

    def _on_apply_lab(self, lab, params) -> None:
        if not self.model.has_image or self._busy:
            return
        self._pending_lab = lab
        self._set_busy(True)
        self.statusBar().showMessage(f"Обработка: {lab.name}…")

        thread = QThread(self)
        worker = FilterWorker(lab.func, self.model.image.copy(), params)
        worker.moveToThread(thread)

        thread.started.connect(worker.run)
        worker.finished.connect(self._on_filter_done)
        worker.error.connect(self._on_filter_error)
        worker.finished.connect(thread.quit)
        worker.error.connect(thread.quit)
        thread.finished.connect(worker.deleteLater)
        thread.finished.connect(thread.deleteLater)
        thread.finished.connect(self._on_thread_finished)

        self._thread = thread
        self._worker = worker
        thread.start()

    # ---------- предпросмотр (real-time preview) ----------
    def _on_preview_lab(self, lab, params) -> None:  
        if not self.model.has_image or self._busy:
            return 
                 
        if not self.model.has_image:
            return
        try:
            src = self._downscale_for_preview(self.model.image)
            result = lab.func(src.copy(), **params)
        except Exception as exc:
            self.statusBar().showMessage(f"Ошибка предпросмотра: {exc}")
            return
        self._preview_image = result
        self._show_after(result)
        self.statusBar().showMessage(f"Предпросмотр: {lab.name}")

    def _downscale_for_preview(self, bgr: np.ndarray) -> np.ndarray:   
        h, w = bgr.shape[:2]
        m = max(h, w)
        if m <= self.PREVIEW_MAX_SIDE:
            return bgr
        scale = self.PREVIEW_MAX_SIDE / m
        return cv2.resize(
            bgr,
            (int(w * scale), int(h * scale)),
            interpolation=cv2.INTER_AREA,
        )

    def _show_after(self, bgr: np.ndarray) -> None:            
        self.scene_after.clear()
        self._item_after = self.scene_after.addPixmap(self._to_pixmap(bgr))
        self.ui.viewAfter.fitInView(
            self._item_after, Qt.AspectRatioMode.KeepAspectRatio
        )
        self._update_zoom_label()

    def _clear_preview(self) -> None:                          
        if self._preview_image is not None:
            self._refresh_all()

        # ---------- фоновый поток ----------
    def _on_filter_done(self, result) -> None:
        lab = self._pending_lab
        self._pending_lab = None
        if lab is None:
            return
        self.model.apply(lab.name, result)
        self._refresh_all()
        self.statusBar().showMessage(f"Применено: {lab.name}")

    def _on_filter_error(self, message: str) -> None:
        self._pending_lab = None
        self.statusBar().showMessage(f"Ошибка фильтра: {message}")
        QMessageBox.critical(self, "Ошибка фильтра", message)

    def _on_thread_finished(self) -> None:
        self._thread = None
        self._worker = None
        self._set_busy(False)

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.control.setEnabled(not busy)
        for action in (
            self.ui.actionOpen,
            self.ui.actionUndo,
            self.ui.actionRedo,
            self.ui.actionReset,
            self.ui.actionSaveAs,
        ):
            action.setEnabled(not busy and self._action_should_be_enabled(action))
        if not busy:
            self._update_actions()

    def _action_should_be_enabled(self, action) -> bool:
        if action is self.ui.actionUndo:
            return self.model.can_undo
        if action is self.ui.actionRedo:
            return self.model.can_redo
        if action is self.ui.actionReset:
            return self.model.has_image and self.model.position > 0
        if action is self.ui.actionOpen:
            return True
        if action is self.ui.actionSaveAs:
            return True
        return True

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

    def _on_save_as(self) -> None:
        if not self.model.has_image:
            return
        if self.model.path is not None:
            default = f"{self.model.path.stem}_out.png"
        else:
            default = "image_out.png"
        path, _ = QFileDialog.getSaveFileName(
            self, "Сохранить как", default,
            "PNG (*.png);;JPEG (*.jpg *.jpeg);;BMP (*.bmp);;TIFF (*.tif *.tiff);;Все файлы (*)",
        )
        if not path:
            return
        try:
            saved = self.model.save(path)
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка сохранения", str(exc))
            return
        self.model.path = saved
        self.statusBar().showMessage(f"Сохранено: {saved.name}")

    def _on_history_row_changed(self, row: int) -> None:
        if row < 0:
            return
        if self.model.goto(row):
            self._refresh_all()

    def _on_about(self) -> None:
        from PySide6.QtCore import qVersion
        about = (
            "<h3>Saraev Systems — Imaging</h3>"
            "<p><b>Версия:</b> ver = QApplication.instance().applicationVersion()<br>"
            "<b>Назначение:</b> обработка изображений (фильтрация, шум, "
            "морфология, границы, контуры, геометрия, контрастирование, "
            "анализ качества, автофокус)</p>"
            "<p><b>Автор:</b> Михаил Сараев<br>"
            "<p><b>Дисциплины (модули):</b> системы технического "
            "зрения; теория информации и цифровая обработка сигналов; "
            "методы и алгоритмы обработки изображений</p>"
            "<p><b>Технологии:</b> PySide6 {qt}, OpenCV, NumPy, Python<br>"
            "<b>Лицензия:</b> MIT (см. LICENSE)<br>"
            "<b>Электронная почта:</b> MixailR@mail.ru<br>"
            "<b>Репозиторий:</b> "
            "<a href='https://github.com/MichaelMindman/saraev-systems-imaging'>"
            "github.com/MichaelMindman/saraev-systems-imaging</a></p>"
            "<p style='color:gray;'>© 2026 Михаил Сараев</p>"
        ).format(qt=qVersion())
        QMessageBox.about(self, "О программе", about)
    
    def _on_metrics(self) -> None:
        if not self.model.has_image:
            return
        dlg = MetricsDialog(self.model.image, self)
        dlg.exec()

    def _on_autofocus(self) -> None:
        dlg = FocusDialog(self)
        dlg.open_best_requested.connect(self._on_open_best_frame)
        dlg.exec()

    def _on_open_best_frame(self, path: str) -> None:
        try:
            self.model.load(path)
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка", str(exc))
            return
        self._refresh_all()
        self.statusBar().showMessage(f"Открыт лучший кадр: {Path(path).name}")

        
        # ---------- тема ----------
    def _setup_theme_actions(self) -> None:
        self._action_theme_dark = QAction("Тёмная тема", self)
        self._action_theme_dark.setCheckable(True)

        self._action_theme_light = QAction("Светлая тема", self)
        self._action_theme_light.setCheckable(True)

        self._theme_group = QActionGroup(self)
        self._theme_group.setExclusive(True)
        self._theme_group.addAction(self._action_theme_dark)
        self._theme_group.addAction(self._action_theme_light)

        self.ui.menuWindows.addSeparator()
        self.ui.menuWindows.addAction(self._action_theme_dark)
        self.ui.menuWindows.addAction(self._action_theme_light)

        if self._dark_theme:
            self._action_theme_dark.setChecked(True)
        else:
            self._action_theme_light.setChecked(True)

        self._action_theme_dark.triggered.connect(lambda: self._apply_theme(True))
        self._action_theme_light.triggered.connect(lambda: self._apply_theme(False))

    def _setup_help_action(self) -> None:
        self._action_help = QAction("Возможности ПО", self)
        self._action_help.triggered.connect(self._on_help)

        menu = None
        for act in self.ui.menubar.actions():
            m = act.menu()
            if m is not None and m.title().replace("&", "").strip() == "Справка":
                menu = m
                break
        if menu is None:
            menu = getattr(self.ui, "menuHelp", None)
        if menu is not None:
            menu.addAction(self._action_help)

    def _on_help(self) -> None:
        dlg = HelpDialog(self._dark_theme, self)
        dlg.exec()


    def _apply_theme(self, dark: bool) -> None:
        if self._dark_theme == dark:
            return
        self._dark_theme = dark
        save_theme(dark)

        app = QApplication.instance()
        if app is not None:
            apply_qss(app, dark)
            apply_titlebar(self, dark)

        self._apply_view_background(dark)
        apply_action_icons(self._icon_map, dark)
        self.statusBar().showMessage(
            "Тёмная тема" if dark else "Светлая тема"
        )

    def _apply_view_background(self, dark: bool) -> None:
        color = QColor("#2b2b2b") if dark else QColor("#e8e8e8")
        for view in (self.ui.viewBefore, self.ui.viewAfter):
            view.setBackgroundBrush(color)
        
    def _setup_action_icons(self) -> None:
        self._icon_map = {
            self.ui.actionOpen: ":/icons/open.png",
            self.ui.actionSaveAs: ":/icons/save.png",
            self.ui.actionUndo: ":/icons/undo.png",
            self.ui.actionRedo: ":/icons/redo.png",
            self.ui.actionZoomIn: ":/icons/zoom_in.png",
            self.ui.actionZoomOut: ":/icons/zoom_out.png",
            self.ui.actionZoom100: ":/icons/actual_size.png",
            self.ui.actionFit: ":/icons/fit_screen.png",
            self.ui.actionQuit: ":/icons/exit.png",
    }
        apply_action_icons(self._icon_map, self._dark_theme)

    
        # ---------- зум ----------
    def eventFilter(self, obj, event) -> bool:
        if event.type() == QEvent.Type.MouseMove:
            view = None
            if obj is self.ui.viewBefore.viewport():
                view = self.ui.viewBefore
            elif obj is self.ui.viewAfter.viewport():
                view = self.ui.viewAfter
            if view is not None:
                scene_pos = view.mapToScene(event.position().toPoint())
                if self.model.has_image:
                    h, w = self.model.image.shape[:2]
                    x = int(scene_pos.x())
                    y = int(scene_pos.y())
                    if 0 <= x < w and 0 <= y < h:
                        self._status_xy.setText(f"x: {x}  y: {y}")
                    else:
                        self._status_xy.setText("x: —  y: —")
                else:
                    self._status_xy.setText("x: —  y: —")
            return False

        if event.type() == QEvent.Type.Wheel:
            view = None
            if obj is self.ui.viewBefore.viewport():
                view = self.ui.viewBefore
            elif obj is self.ui.viewAfter.viewport():
                view = self.ui.viewAfter
            if view is not None:
                delta = event.angleDelta().y()
                if delta != 0:
                    factor = 1.15 if delta > 0 else 1 / 1.15
                    scene_pos = view.mapToScene(event.position().toPoint())
                    view.scale(factor, factor)
                    view.centerOn(scene_pos)
                    other = (self.ui.viewAfter
                             if view is self.ui.viewBefore
                             else self.ui.viewBefore)
                    other.setTransform(view.transform())
                    other.centerOn(scene_pos)
                    self._update_zoom_label()      # ← добавить
                    return True

        return super().eventFilter(obj, event)

    def _zoom_in(self) -> None:
        for view in (self.ui.viewBefore, self.ui.viewAfter):
            view.scale(1.15, 1.15)
            self._update_zoom_label()

    def _zoom_out(self) -> None:
        for view in (self.ui.viewBefore, self.ui.viewAfter):
            view.scale(1 / 1.15, 1 / 1.15)
            self._update_zoom_label()

    def _zoom_100(self) -> None:
        for view, item in (
            (self.ui.viewBefore, self._item_before),
            (self.ui.viewAfter, self._item_after),
        ):
            view.resetTransform()
            if item is not None:
                view.centerOn(item)

            self._update_zoom_label()

    def _zoom_fit(self) -> None:
        for view, item in (
            (self.ui.viewBefore, self._item_before),
            (self.ui.viewAfter, self._item_after),
        ):
            if item is not None:
                view.fitInView(item, Qt.AspectRatioMode.KeepAspectRatio)

            self._update_zoom_label()
    
    def _update_zoom_label(self) -> None:
        if not hasattr(self, "_status_zoom"):
            return
        scale = self.ui.viewAfter.transform().m11()
        self._status_zoom.setText(f"{scale * 100:.0f}%")

    # ---------- обновление интерфейса ----------
    def _refresh_all(self) -> None:
        self._preview_image = None
        if hasattr(self, "_status_xy"):
            self._status_xy.setText("x: —  y: —")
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
        self._update_zoom_label()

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

    
        # ---------- фоновый поток ----------
    def _on_filter_done(self, result) -> None:
        lab = self._pending_lab
        self._pending_lab = None
        if lab is None:
            return
        self.model.apply(lab.name, result)
        self._refresh_all()
        self.statusBar().showMessage(f"Применено: {lab.name}")

    def _on_filter_error(self, message: str) -> None:
        self._pending_lab = None
        self.statusBar().showMessage(f"Ошибка фильтра: {message}")
        QMessageBox.critical(self, "Ошибка фильтра", message)

    def _on_thread_finished(self) -> None:
        self._thread = None
        self._worker = None
        self._set_busy(False)

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.control.setEnabled(not busy)
        for action in (
            self.ui.actionOpen,
            self.ui.actionUndo,
            self.ui.actionRedo,
            self.ui.actionReset,
            self.ui.actionSaveAs,
        ):
            action.setEnabled(not busy and self._action_should_be_enabled(action))
        if not busy:
            self._update_actions()

    def _action_should_be_enabled(self, action) -> bool:
        if action is self.ui.actionUndo:
            return self.model.can_undo
        if action is self.ui.actionRedo:
            return self.model.can_redo
        if action is self.ui.actionReset:
            return self.model.has_image and self.model.position > 0
        if action is self.ui.actionOpen:
            return True
        if action is self.ui.actionSaveAs:
            return True
        return True