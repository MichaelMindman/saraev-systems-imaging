from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Callable
import numpy as np


@dataclass
class ParamSpec:
    name: str
    label: str
    kind: str = "int"          # "int" | "float" | "bool"
    minimum: float = 0
    maximum: float = 100
    default: Any = 0
    step: float = 1


@dataclass
class LabSpec:
    name: str
    category: str
    func: Callable[..., np.ndarray]
    params: list[ParamSpec] = field(default_factory=list)
    live: bool = True          # поддерживает ли real-time preview


_REGISTRY: list[LabSpec] = []


def register_lab(name: str, category: str,
                 params: list[ParamSpec] | None = None,
                 live: bool = True):
    def deco(func: Callable[..., np.ndarray]):
        _REGISTRY.append(LabSpec(name=name, category=category, func=func,
                                 params=params or [], live=live))
        return func
    return deco


def all_labs() -> list[LabSpec]:
    return list(_REGISTRY)


def labs_by_category() -> dict[str, list[LabSpec]]:
    result: dict[str, list[LabSpec]] = {}
    for lab in _REGISTRY:
        result.setdefault(lab.category, []).append(lab)
    return result