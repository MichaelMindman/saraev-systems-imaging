# Saraev Systems — Imaging

[![build](https://github.com/MichaelMindman/saraev-systems-imaging/actions/workflows/build.yml/badge.svg)](https://github.com/MichaelMindman/saraev-systems-imaging/actions/workflows/build.yml)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/)
[![PySide6](https://img.shields.io/badge/PySide6-6.12-green)](https://doc.qt.io/qtforpython-6/)
![DSP](https://img.shields.io/badge/DSP-Image%20Processing-blueviolet)
![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20Linux-lightgrey)
![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)



Десктопное приложение для обработки изображений (цифровая обработка сигналов / системы
технического зрения), собранное на **PySide6**. В одном инструменте — лабораторные
работы выполненные в магистратуре по ЦОС и СТЗ: фильтрация, шум, Retinex, морфология, границы, контуры,
геометрия, контрастирование, интегральные изображения, анализ качества и автофокус.

Интерфейс в духе фоторедактора: два view «До / После», панель параметров фильтра,
история операций с undo/redo, два меню (фильтры по категориям и анализ), тёмная/светлая
тема.

![MainWindow](doc/Screen_README.png)

![demo](doc/demo.gif)

*Демо: фильтр → применить.*

## Возможности

### Фильтры (`Фильтр → …`)

| Категория | Что внутри |
|---|---|
| **Фильтрация** | Медианный, Гауссово размытие, Инверсия, Линейный (равномерный), Сигма-фильтр, Билатеральный |
| **Шум** | Белый гауссов, Соль и перец |
| **Retinex** | SSR, MSR (три масштаба) |
| **Морфология** | Эрозия, Дилатация, Открытие, Закрытие, Top-Hat, Black-Hat |
| **Границы** | Превитт, Собель (с опцией гауссова сглаживания 3×3) |
| **Контуры** | Кусочно-линейная аппроксимация (Moore-Neighbor + RDP) |
| **Геометрия** | Аффинное преобразование (поворот/масштаб/сдвиг/перенос/отражение), Гомография (ручной ввод H), Дисторсия Брауна |
| **Контрастирование** | Линейное контрастирование (авто L/R по Δ%), Эквализация гистограммы |
| **Дифференциальные и интегральные** | Локальное СКО через интегральное изображение |
| **Анализ** | Количественные оценки (Kn, N, L_average, Sigma, Entropy, IQI), Автофокус (Diagonal Laplacian по focal stack) |

### Принципы

- **Своя реализация алгоритмов** — без готовых фильтров OpenCV там, где это имело смысл:
  Retinex, сигма-фильтр, билатеральный, морфология, границы, контуры, интегральные
  изображения, локальное СКО — на NumPy. OpenCV — только для загрузки/сохранения
  изображений (`imdecode`/`imencode`) и нескольких базовых операций.
- **Live-превью** для лёгких фильтров (debounce 200 мс, считается на уменьшенной копии
  ≤1024 px), **«Применить»** — в полном разрешении через `QThread`, интерфейс не
  замирает.
- **История операций** с указателем `position`: undo / redo / сброс / клик по истории.
- **Плагины**: новый фильтр = один файл с `@register_lab(...)` в `plugins/filtering/` —
  меню и панель параметров строятся автоматически (по `ParamSpec`).
- **Две темы** (тёмная/светлая, QSS + color scheme + DWM title bar на Windows),
  сохраняются в `QSettings`.

## Запуск
### Из исходников (Windows / Linux / macOS)

Требуется Python 3.10+.

```bash
git clone https://github.com/MichaelMindman/saraev-systems-imaging
cd saraev-systems-imaging

python -m venv .venv
# Linux/macOS:
source .venv/bin/activate
# Windows:
# .venv\Scripts\activate

pip install -r requirements.txt

pyside6-uic mainwindow.ui -o ui_mainwindow.py
pyside6-rcc icons.qrc -o rc_icons.py

python main.py
```

`ui_mainwindow.py` и `rc_icons.py` — генерируются из `mainwindow.ui` и `icons.qrc`, в
репозиторий не коммитятся (см. `.gitignore`).

### Тесты (опционально)

```bash
pip install -r requirements-dev.txt
pytest -q
```

12 тестов: `core` (ImageModel, гомография, метрики, автофокус), `plugins` (реестр,
структура `LabSpec`/`ParamSpec`), `gui` (smoke через `pytest-qt`). Те же тесты
прогоняются в CI перед сборкой (`QT_QPA_PLATFORM=offscreen`).

### Готовые сборки

Собираются автоматически в **GitHub Actions** (workflow [`build`](../../actions/workflows/build.yml))
для Windows и Linux:

- Windows: артефакт `SaraevSystems-Windows` → `SaraevSystems.exe`
- Linux: артефакт `SaraevSystems-Linux`

Скачать: вкладка **Actions → build → последний запуск → Artifacts**.

> На «голом» Ubuntu для Qt могут понадобиться системные библиотеки:
> `sudo apt install libxcb-cursor0 libxkbcommon-x11-0`.

## Архитектура

```
saraev-systems-imaging/
├── main.py                      точка входа: QApplication + тема + версия
├── mainwindow.ui                исходник интерфейса (Qt Designer)
├── style_dark.qss / style_light.qss
├── icons.qrc + icons/           иконки (Material Icons, Google)
├── requirements.txt             зависимости пользователя
├── requirements-dev.txt         зависимости разработки (pytest, pytest-qt)
├── pytest.ini                   pythonpath=., testpaths=tests
├── LICENSE                      MIT
├── README.md
├── doc/                         скриншоты + demo.gif
│
├── .github/workflows/build.yml  CI: Windows + Linux, тесты, PyInstaller
│
├── core/                        логика без Qt
│   ├── image_model.py           ImageModel + HistoryEntry (история, undo/redo, save)
│   ├── registry.py              ParamSpec, LabSpec, @register_lab, реестр
│   ├── metrics.py               количественные оценки (Kn, N, L_average, Sigma, Entropy, IQI)
│   └── focus.py                 Diagonal Laplacian (автофокус, focal stack)
│
├── plugins/                     плагины (чистые функции ndarray → ndarray)
│   ├── __init__.py              load_all() (walk_packages в dev, явные импорты во frozen)
│   ├── filtering/               median, gaussian, invert, linear_filter, noise,
│   │                            sigma_filter, bilateral, retinex, morphology,
│   │                            edges, contours, contrast, integral
│   └── geometry/                affine, homography, distortion
│
├── gui/                         Qt-слой
│   ├── main_window.py           MainWindow: связка модели, панели, меню, доков, сцен
│   ├── control_panel.py         ControlPanel: динамическая форма параметров + превью
│   ├── worker.py                FilterWorker (QThread)
│   ├── theme.py                 QSS, color scheme, DWM title bar, перекраска иконок
│   ├── metrics_dialog.py        диалог количественных оценок + гистограмма
│   ├── focus_dialog.py          диалог автофокуса (focal stack, график)
│   └── help_dialog.py           справка «Возможности ПО» (таблица фильтров из реестра)
│
└── tests/                       pytest + pytest-qt
    ├── test_core.py             ImageModel, гомография, метрики, контраст, автофокус
    ├── test_plugins.py          реестр, структура LabSpec/ParamSpec, медиана/инверсия
    └── test_gui.py              MainWindow smoke: открытие → apply → undo/redo, preview
```

**Правила:**
- `core/` и `plugins/` **не импортируют PySide6** — только NumPy/OpenCV/pathlib;
- плагин = чистая функция `ndarray → ndarray`, регистрируется `@register_lab(...)`;
- `ImageModel` — единственный владелец истории; GUI читает `image`, `can_undo`,
  `history_labels` и вызывает `undo/redo/goto/apply/reset`;
- `ControlPanel` не знает про модель — общается сигналом `apply_requested(LabSpec, dict)`;
- `MainWindow` — единственное место, где связываются модель, панель, меню, доки и сцены.

### Поток данных

```
файл → cv2.imdecode → np.ndarray (BGR)
     → ImageModel.load → entries[0]  («До» = исходник)
     → фильтр: lab.func(image.copy(), **params)
     → ImageModel.apply → entries[position] («После» = текущее)
     → _to_pixmap → QPixmap → QGraphicsScene → QGraphicsView
```

**Live-превью (`lab.live = True`)** — параллельный путь, история не меняется:

```
слайдер → ControlPanel._debounce(200 мс) → _on_preview_lab
        → _downscale_for_preview(model.image)   (≤1024 px)
        → lab.func(src, **params) → _show_after()   [только viewAfter]
```

**Сохранение:** `model.save(path)` → `cv2.imencode(ext, image)` → `buf.tofile(path)`
(обход `cv2.imwrite` — работает с кириллицей в пути).

## Что реализовано

- **PySide6**: QtWidgets, Qt Designer (`.ui`), `pyside6-uic`, `pyside6-rcc`, сигналы и
  слоты, `QGraphicsView` (зум/пан), `QDockWidget`, `QAction`, `QSettings`, QSS,
  `QThread` + `Signal`/`Slot` между потоками, Model/View (`QAbstractTableModel`),
  `QImage`/`QPixmap`, превью и сохранение.
- **ЦОС/СТЗ** (свои реализации): шум (белый гауссов, соль и перец); линейный,
  сигма- и билатеральный фильтры; Retinex SSR/MSR; морфология; Превитт/Собель;
  кусочно-линейная аппроксимация контуров (Moore + RDP); аффинные и проективные
  (гомография) преобразования; дисторсия Брауна; линейное контрастирование и
  эквализация; интегральные изображения (локальное СКО); количественные оценки
  (Kn, N, L_average, Sigma, Entropy, IQI); автофокус Diagonal Laplacian.
- **Инженерия**: plugin registry (`@register_lab`, `ParamSpec` → автогенерация формы);
  тесты `pytest` + `pytest-qt` (12 шт.: `core`, `plugins`, `gui`); CI (GitHub Actions,
  Windows + Linux, `QT_QPA_PLATFORM=offscreen`, тесты → PyInstaller); PyInstaller
  (`--collect-submodules plugins`, `--add-data` для QSS/icons); `QSettings` (тема
  между запусками); QSS-темы + DWM title bar (Windows); иконки Material Icons
  (`.qrc` + `pyside6-rcc`); `__init__.py` с `frozen`-веткой (явные импорты для
  PyInstaller); история с undo/redo/сброс.

## Ограничения

- Один документ (одно изображение за раз); многодокументные вкладки — в планах.
- Нет слоёв, выделений/ROI, кистей — проект не про это.
- «Сохранить как» пишет текущее состояние («После»), исходник остаётся в истории.
- Дисторсия Брауна и гомография — вручную (без автоматической оценки параметров).

## Лицензия

Код распространяется по лицензии [MIT](LICENSE) — свободное использование,
изменение и распространение с сохранением копирайта.

Иконки — [Material Icons](https://fonts.google.com/icons) (Google, Apache 2.0).