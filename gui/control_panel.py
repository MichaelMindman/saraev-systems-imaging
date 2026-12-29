from __future__ import annotations
from PySide6.QtCore import Signal, QTimer, Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QSlider,
    QSpinBox, QDoubleSpinBox, QCheckBox, QPushButton, QScrollArea,
)
from core.registry import LabSpec, ParamSpec


class IntParamWidget(QWidget):
    """IntParamWidget — «слайдер + спинбокс»"""

    # Custom Qt signal: emits the new value;
    valueChanged = Signal(int)

    def __init__(self, minimum: int, maximum: int, default: int,
                 step: int, parent=None) -> None:
        super().__init__(parent)
        
        # Create the slider: range, step and default value
        self._slider = QSlider(Qt.Orientation.Horizontal)
        self._slider.setRange(minimum, maximum)
        self._slider.setSingleStep(step)
        self._slider.setValue(default)

        # Create the spin: range, step and default value
        self._spin = QSpinBox()
        self._spin.setRange(minimum, maximum)
        self._spin.setSingleStep(step)
        self._spin.setValue(default)

        # Sync slider <-> spinbox and forward spinbox changes to the outside
        self._slider.valueChanged.connect(self._spin.setValue)
        self._spin.valueChanged.connect(self._slider.setValue)
        self._spin.valueChanged.connect(self.valueChanged.emit)

        # Layout: slider stretches, spinbox keeps its size
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._slider, 1)
        layout.addWidget(self._spin)

    # Read/write the parameter value
    def value(self) -> int:
        return self._spin.value()

    def setValue(self, v: int) -> None:
        self._spin.setValue(v)


class ControlPanel(QWidget):
    """ControlPanel — «динамическая форма параметров»"""
    
    apply_requested = Signal(object, dict)      # request to commit an operation: (filter, params)
    preview_requested = Signal(object, dict)    # request to preview an operation, without committing

    DEBOUNCE_MS = 200       # preview update delay: restart timer on every change, act when it expires

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._lab: LabSpec | None = None    # Choise operation (None)
        self._widgets: dict = {}            # The name of parametr

        # Timer
        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(self.DEBOUNCE_MS)        # 200 ms
        self._debounce.timeout.connect(self._emit_preview)

        # Vertical stack: title label on top
        self._layout = QVBoxLayout(self)
        self._title = QLabel("Выберите операцию")
        self._layout.addWidget(self._title)

        # Scrollable form host for dynamic parameter editors
        self._form_host = QWidget()
        self._form = QFormLayout(self._form_host)
        self._scroll = QScrollArea(self)
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        self._scroll.setWidget(self._form_host)
        self._layout.addWidget(self._scroll, 1)

        # Apply button: disabled until an operation is selected
        self._apply_btn = QPushButton("Применить")
        self._apply_btn.clicked.connect(self._on_apply)
        self._apply_btn.setEnabled(False)
        self._layout.addWidget(self._apply_btn)

        self.setMinimumWidth(260)   # чтобы поле ввода не уезжало за край дока

    def set_lab(self, lab: LabSpec) -> None:
        """Rebuild the parameter form for the given operation."""
        self._debounce.stop()
        self._lab = lab
        self._widgets.clear()
        while self._form.rowCount():
            self._form.removeRow(0)
        self._title.setText(lab.name)
        for spec in lab.params:
            widget = self._make_widget(spec)        # фабрика: по описанию параметра создаёт слайдер/спинбокс/чекбокс
            self._widgets[spec.name] = widget       # регистрируем в реестре
            self._form.addRow(spec.label, widget)   # строка формы: подпись слева, виджет справа
        self._apply_btn.setEnabled(True)

    def _make_widget(self, spec: ParamSpec) -> QWidget:
        """Factory: build an editor widget for the given param spec."""
        if spec.kind == "bool":
            w = QCheckBox()
            w.setChecked(bool(spec.default))
            w.toggled.connect(self._on_param_changed) # checkbox uses toggled, not valueChanged
            return w
        if spec.kind == "float":
            w = QDoubleSpinBox()                        # native float editor
            w.setRange(spec.minimum, spec.maximum)
            w.setSingleStep(spec.step)
            w.setValue(float(spec.default))
            w.valueChanged.connect(self._on_param_changed)
            return w
        # default: integer -> composite slider+spinbox widget
        w = IntParamWidget(
            int(spec.minimum), int(spec.maximum),
            int(spec.default), int(spec.step),
        )
        w.valueChanged.connect(self._on_param_changed)
        return w

    # Collect current values from all editors into {param_name: value}
    def _collect(self) -> dict:
        out = {}
        for name, w in self._widgets.items():
            if isinstance(w, QCheckBox):
                out[name] = w.isChecked()           # checkbox has no .value()
            elif isinstance(w, QDoubleSpinBox):
                out[name] = w.value()               # float
            elif isinstance(w, IntParamWidget):
                out[name] = w.value()               # int
        return out

    # Restart debounce on any editor change (only for live-preview operations)
    def _on_param_changed(self, *_args) -> None:
        if self._lab is not None and self._lab.live:
            self._debounce.start()

    # Debounce fired: publish preview request with current values
    def _emit_preview(self) -> None:
        if self._lab is not None:
            self.preview_requested.emit(self._lab, self._collect())

    # Explicit apply: cancel pending preview, then emit the commit request
    def _on_apply(self) -> None:
        self._debounce.stop()        # a stale preview must not fire after the real apply
        if self._lab is not None:
            self.apply_requested.emit(self._lab, self._collect())