"""Плагины: фильтры и геометрические преобразования.

При импорте каждого модуля срабатывает декоратор @register_lab(...)
и фильтр попадает в core.registry._REGISTRY.
"""

import importlib
import pkgutil
import sys


def load_all() -> None:
    """Импортировать все плагины (регистрация в реестре — побочный эффект)."""
    if getattr(sys, "frozen", False):
        # PyInstaller: модули лежат в PYZ-архиве, pkgutil.walk_packages
        # их не видит (листинг каталога пуст). Импортируем явно.
        # При добавлении нового плагина — добавить сюда.
        from .filtering import (  # noqa: F401
            median,
            gaussian,
            invert,
            linear_filter,
            noise,
            sigma_filter,
            bilateral,
            retinex,
            morphology,
            edges,
            contours,
            contrast,
            integral,
        )
        from .geometry import affine, homography, distortion  # noqa: F401
    else:
        for info in pkgutil.walk_packages(__path__, prefix=f"{__name__}."):
            importlib.import_module(info.name)