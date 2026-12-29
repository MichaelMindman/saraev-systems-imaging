from __future__ import annotations
import html

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QTextBrowser, QPushButton,
)

from core.registry import labs_by_category


def _esc(text: str) -> str:
    return html.escape(str(text))

# Format num for HTML
def _fmt_num(x) -> str:
    try:
        return f"{float(x):g}"
    except (TypeError, ValueError):
        return str(x)


def _param_rows(lab) -> str:
    """HTML для ячейки «Параметры»: по одному параметру на строку."""
    if not lab.params:
        return "—"

    parts: list[str] = []
    for p in lab.params:
        label = f"<b>{_esc(p.label)}</b>"
        name = f'<span class="muted">[{_esc(p.name)}]</span>'

        if p.kind == "bool":
            state = "вкл." if p.default else "выкл."
            line = f"{label} {name} — флажок, по умолч. {state}"
        else:
            control = "слайдер" if p.kind == "int" else "число"
            rng = f"{_fmt_num(p.minimum)}…{_fmt_num(p.maximum)}"
            dflt = _fmt_num(p.default)
            step = ""
            try:
                if float(p.step) != 1.0:
                    step = f", шаг {_fmt_num(p.step)}"
            except (TypeError, ValueError):
                pass
            line = f"{label} {name} — {control}, {rng}, по умолч. {dflt}{step}"

        parts.append(f'<div style="margin-bottom: 4px;">{line}</div>')

    return "".join(parts)


def build_help_html(dark: bool = True) -> str:
    """HTML-справка. Список фильтров строится из реестра (labs_by_category)."""
    text_color = "#e6e6e6" if dark else "#222222"
    muted = "#a0a0a0" if dark else "#666666"
    border = "#444444" if dark else "#c0c0c0"
    head_bg = "#2f2f2f" if dark else "#e8e8e8"

    rows = []
    for category, labs in labs_by_category().items():
        for lab in labs:
            params_cell = _param_rows(lab)
            note = "live-превью" if lab.live else "только «Применить»"
            rows.append(
                f"<tr>"
                f"<td>{_esc(category)}</td>"
                f"<td>{_esc(lab.name)}</td>"
                f"<td width=\"52%\">{params_cell}</td>"
                f"<td>{_esc(note)}</td>"
                f"</tr>"
            )
    table_rows = "\n".join(rows)

    return f"""
<html>
<head>
<style>
  body {{ color: {text_color}; font-family: "Segoe UI", Arial, sans-serif; font-size: 10pt; }}
  h2 {{ margin-top: 14px; }}
  h3 {{ margin-bottom: 4px; }}
  table {{ border-collapse: collapse; margin-top: 6px; }}
  th {{ background-color: {head_bg}; border: 1px solid {border}; padding: 4px 8px; text-align: left; }}
  td {{ border: 1px solid {border}; padding: 5px 8px; vertical-align: top; }}
  .muted {{ color: {muted}; }}
</style>
</head>
<body>

<h2>Saraev Systems — Imaging</h2>
<p>Десктопное приложение для обработки изображений (ЦОС / СТЗ) на PySide6.
В одном инструменте собраны лабораторные работы: фильтрация, шум, Retinex,
морфология, границы, контуры, геометрия, контрастирование, интегральные
изображения, анализ качества и автофокус.</p>

<h3>Как работать</h3>
<ol>
  <li><b>Файл → Открыть…</b> (Ctrl+O) — загрузить изображение.</li>
  <li><b>Фильтр → категория → фильтр</b> — выбрать операцию.</li>
  <li>В доке <b>«Операции»</b> задать параметры (слайдеры / поля ввода).</li>
  <li><b>«Применить»</b> — выполнить (в полном разрешении, через поток).</li>
  <li>Лёгкие фильтры дополнительно показывают <b>live-превью</b> при движении параметра.</li>
  <li>История: <b>Правка → Отменить/Повторить/Сбросить</b> или клик по доке «История».</li>
  <li><b>Файл → Сохранить как…</b> — сохранить текущее состояние («После»).</li>
</ol>

<h3>Фильтры и операции</h3>
<p class="muted">Список строится автоматически из реестра плагинов
(<code>@register_lab</code>). В скобках — имя параметра в коде.</p>
<table>
  <tr><th>Категория</th><th>Операция</th><th>Параметры</th><th>Режим</th></tr>
  {table_rows}
</table>

<h3>Анализ (меню «Фильтр → Анализ»)</h3>
<ul>
  <li><b>Количественные оценки…</b> — Kn (контраст), число уровней N/Nn,
      средняя яркость, СКО, энтропия, ИПК (IQI) + гистограмма яркости.
      Удобно сравнивать «до» и «после».</li>
  <li><b>Автофокус (Diagonal Laplacian)…</b> — по папке с серией кадров
      (focal stack) и точке интереса (x, y) считает оценку резкости
      каждого кадра, строит график, показывает лучший кадр; лучший можно
      загрузить в редактор.</li>
</ul>

<h3>Просмотр и зум</h3>
<ul>
  <li>Колесо мыши над «До»/«После» — синхронный зум к точке курсора.</li>
  <li><b>Ctrl+=</b> / <b>Ctrl+-</b> — увеличить/уменьшить; <b>Ctrl+1</b> — 100%;
      <b>Ctrl+0</b> — по размеру окна.</li>
  <li>Левая кнопка мыши — панорамирование.</li>
  <li>В статус-баре справа — координаты пикселя под курсором и масштаб (%).</li>
</ul>

<h3>Темы</h3>
<p><b>Окна → Тёмная тема / Светлая тема</b>. Выбор сохраняется
(<code>QSettings</code>) и применяется при следующем запуске.</p>

<h3>Ограничения</h3>
<ul>
  <li>Один документ (одно изображение за раз); многодокументные вкладки — в планах.</li>
  <li>Нет слоёв, выделений/ROI, кистей.</li>
  <li>«Сохранить как» сохраняет текущее состояние («После»).</li>
  <li>Гомография — ручной ввод H; дисторсия Брауна — ручной k1.</li>
  <li>Тяжёлые фильтры (Retinex MSR, сигма, билатеральный, контуры, дисторсия)
      не имеют live-превью — только «Применить».</li>
</ul>

<p class="muted">Михаил Сараев · MIT · 2026</p>

</body>
</html>
"""


class HelpDialog(QDialog):
    """Assembler dialog help """
    def __init__(self, dark: bool = True, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Возможности ПО")
        self.resize(900, 700)


        browser = QTextBrowser(self)
        browser.setOpenExternalLinks(True)
        browser.setHtml(build_help_html(dark))
        browser.setFrameShape(QTextBrowser.Shape.NoFrame)

        close_btn = QPushButton("Закрыть")
        close_btn.clicked.connect(self.accept)

        layout = QVBoxLayout(self)
        layout.addWidget(browser, 1)
        layout.addWidget(close_btn, alignment=Qt.AlignmentFlag.AlignRight)