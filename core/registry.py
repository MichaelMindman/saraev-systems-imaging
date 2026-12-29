from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Callable
import numpy as np


# Описание одного параметра фильтра
@dataclass
class ParamSpec:
    name: str                  # имя параметра (латиницей, как в func: ksize, sigma…)
    label: str                 # отображаемое имя (рус., в форме: «Ядро», «Сигма»)
    kind: str = "int"          # "int" | "float" | "bool" — тип контрола
    minimum: float = 0         # нижняя граница (для слайдера/поля)
    maximum: float = 100       # верхняя
    default: Any = 0           # значение по умолчанию
    step: float = 1            # шаг (слайдер/поле)


# Описание фильтра: имя, категория, функция и параметры
@dataclass
class LabSpec:
    name: str                          # имя фильтра (в меню: «Медианный фильтр»)
    category: str                      # категория (меню: «Фильтрация», «Шум», …)
    func: Callable[..., np.ndarray]    # функция-фильтр: image, **params → ndarray
    params: list[ParamSpec] = field(default_factory=list)  # параметры
    live: bool = True                  # поддерживает ли live-превью


# _REGISTRY — глобальный список
_REGISTRY: list[LabSpec] = []


# Декоратор регистрации: превращает функцию в фильтр и добавляет её в реестр
def register_lab(name: str, category: str,
                 params: list[ParamSpec] | None = None,
                 live: bool = True):
    def deco(func: Callable[..., np.ndarray]):
        _REGISTRY.append(LabSpec(name=name, category=category, func=func,
                                 params=params or [], live=live))
        return func
    return deco


# Копия списка фильтров (без доступа к внутреннему _REGISTRY)
def all_labs() -> list[LabSpec]:
    return list(_REGISTRY)


# Группировка фильтров по категориям: {категория: [фильтры]}
def labs_by_category() -> dict[str, list[LabSpec]]:
    result: dict[str, list[LabSpec]] = {}
    for lab in _REGISTRY:
        result.setdefault(lab.category, []).append(lab)
    return result