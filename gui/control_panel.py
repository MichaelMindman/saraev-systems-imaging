from __future__ import annotations
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QFormLayout, QLabel, QSlider,
    QDoubleSpinBox, QCheckBox, QPushButton,
)
from core.registry import LabSpec, ParamSpec


class ControlPanel(QWidget):
    apply_requested = Signal(object, dict)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._lab: LabSpec | None = None
        self._widgets: dict = {}
        self._layout = QVBoxLayout(self)
        self._title = QLabel("Выберите операцию")
        self._layout.addWidget(self._title)
        self._form_host = QWidget()
        self._form = QFormLayout(self._form_host)
        self._layout.addWidget(self._form_host)
        self._apply_btn = QPushButton("Применить")
        self._apply_btn.clicked.connect(self._on_apply)
        self._apply_btn.setEnabled(False)
        self._layout.addWidget(self._apply_btn)
        self._layout.addStretch(1)

    def set_lab(self, lab: LabSpec) -> None:
        self._lab = lab
        self._widgets.clear()
        while self._form.rowCount():
            self._form.removeRow(0)
        self._title.setText(lab.name)
        for spec in lab.params:
            widget = self._make_widget(spec)
            self._widgets[spec.name] = widget
            self._form.addRow(spec.label, widget)
        self._apply_btn.setEnabled(True)   # активна и для фильтров без параметров

    def _make_widget(self, spec: ParamSpec) -> QWidget:
        if spec.kind == "bool":
            w = QCheckBox()
            w.setChecked(bool(spec.default))
            return w
        if spec.kind == "float":
            w = QDoubleSpinBox()
            w.setRange(spec.minimum, spec.maximum)
            w.setSingleStep(spec.step)
            w.setValue(float(spec.default))
            return w
        w = QSlider()
        w.setRange(int(spec.minimum), int(spec.maximum))
        w.setSingleStep(int(spec.step))
        w.setValue(int(spec.default))
        return w

    def _collect(self) -> dict:
        out = {}
        for name, w in self._widgets.items():
            if isinstance(w, QCheckBox):
                out[name] = w.isChecked()
            elif isinstance(w, QDoubleSpinBox):
                out[name] = w.value()
            elif isinstance(w, QSlider):
                out[name] = w.value()
        return out

    def _on_apply(self) -> None:
        if self._lab is not None:
            self.apply_requested.emit(self._lab, self._collect())