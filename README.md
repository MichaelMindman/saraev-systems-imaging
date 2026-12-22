# Saraev Systems — Imaging

Проект по обработке изображений (ЦОС) на PySide6.
Лабораторные работы магистратуры, собранные в одно приложение:
фильтрация, морфология, границы, анализ — всё своими реализациями (numpy/OpenCV).

## Запуск

```bash
pip install -r requirements.txt
pyside6-uic mainwindow.ui -o ui_mainwindow.py
python main.py