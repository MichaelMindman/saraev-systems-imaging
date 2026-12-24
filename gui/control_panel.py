from __future__ import annotations
from PySide6.QtCore import Signal, QTimer, Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QSlider,
    QSpinBox, QDoubleSpinBox, QCheckBox, QPushButton, QScrollArea,
)
from core.registry import LabSpec, ParamSpec


class IntParamWidget(QWidget):
    """Слайдер + числовое поле (синхронизированы)."""

    valueChanged = Signal(int)

    def __init__(self, minimum: int, maximum: int, default: int,
                 step: int, parent=None) -> None:
        super().__init__(parent)
        self._slider = QSlider(Qt.Orientation.Horizontal)
        self._slider.setRange(minimum, maximum)
        self._slider.setSingleStep(step)
        self._slider.setValue(default)

        self._spin = QSpinBox()
        self._spin.setRange(minimum, maximum)
        self._spin.setSingleStep(step)
        self._spin.setValue(default)

        self._slider.valueChanged.connect(self._spin.setValue)
        self._spin.valueChanged.connect(self._slider.setValue)
        self._spin.valueChanged.connect(self.valueChanged.emit)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._slider, 1)
        layout.addWidget(self._spin)

    def value(self) -> int:
        return self._spin.value()

    def setValue(self, v: int) -> None:
        self._spin.setValue(v)


class ControlPanel(QWidget):
    apply_requested = Signal(object, dict)
    preview_requested = Signal(object, dict)

    DEBOUNCE_MS = 200

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._lab: LabSpec | None = None
        self._widgets: dict = {}

        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(self.DEBOUNCE_MS)
        self._debounce.timeout.connect(self._emit_preview)

        self._layout = QVBoxLayout(self)
        self._title = QLabel("Выберите операцию")
        self._layout.addWidget(self._title)

        self._form_host = QWidget()
        self._form = QFormLayout(self._form_host)
        self._scroll = QScrollArea(self)
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        self._scroll.setWidget(self._form_host)
        self._layout.addWidget(self._scroll, 1)

        self._apply_btn = QPushButton("Применить")
        self._apply_btn.clicked.connect(self._on_apply)
        self._apply_btn.setEnabled(False)
        self._layout.addWidget(self._apply_btn)

        self.setMinimumWidth(260)   # чтобы поле ввода не уезжало за край дока

    def set_lab(self, lab: LabSpec) -> None:
        self._debounce.stop()
        self._lab = lab
        self._widgets.clear()
        while self._form.rowCount():
            self._form.removeRow(0)
        self._title.setText(lab.name)
        for spec in lab.params:
            widget = self._make_widget(spec)
            self._widgets[spec.name] = widget
            self._form.addRow(spec.label, widget)
        self._apply_btn.setEnabled(True)

    def _make_widget(self, spec: ParamSpec) -> QWidget:
        if spec.kind == "bool":
            w = QCheckBox()
            w.setChecked(bool(spec.default))
            w.toggled.connect(self._on_param_changed)
            return w
        if spec.kind == "float":
            w = QDoubleSpinBox()
            w.setRange(spec.minimum, spec.maximum)
            w.setSingleStep(spec.step)
            w.setValue(float(spec.default))
            w.valueChanged.connect(self._on_param_changed)
            return w
        w = IntParamWidget(
            int(spec.minimum), int(spec.maximum),
            int(spec.default), int(spec.step),
        )
        w.valueChanged.connect(self._on_param_changed)
        return w

    def _collect(self) -> dict:
        out = {}
        for name, w in self._widgets.items():
            if isinstance(w, QCheckBox):
                out[name] = w.isChecked()
            elif isinstance(w, QDoubleSpinBox):
                out[name] = w.value()
            elif isinstance(w, IntParamWidget):
                out[name] = w.value()
        return out

    def _on_param_changed(self, *_args) -> None:
        if self._lab is not None and self._lab.live:
            self._debounce.start()

    def _emit_preview(self) -> None:
        if self._lab is not None:
            self.preview_requested.emit(self._lab, self._collect())

    def _on_apply(self) -> None:
        self._debounce.stop()
        if self._lab is not None:
            self.apply_requested.emit(self._lab, self._collect())