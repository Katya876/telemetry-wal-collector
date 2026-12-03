"""Модели данных телеметрии."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

ScalarType = Literal["bool", "int", "float"]
SUPPORTED_TYPES: tuple[ScalarType, ...] = ("bool", "int", "float")


@dataclass(frozen=True, slots=True)
class Trend:
    """Заранее предопределённый объект системы журналирования."""

    id: str
    name: str
    declared_type: ScalarType
    unit: str = ""

    def to_dict(self) -> dict[str, str]:
        return {
            "id": self.id,
            "name": self.name,
            "type": self.declared_type,
            "unit": self.unit,
        }


@dataclass(frozen=True, slots=True)
class Sample:
    """Одно скалярное значение, полученное от источника за секунду."""

    tick: int
    timestamp: str
    source: str
    object_id: str
    value: Any
    declared_type: ScalarType
    is_trend: bool = False


@dataclass(frozen=True, slots=True)
class Rejected:
    """Невалидное значение, которое логируется по идентификатору объекта/тренда."""

    tick: int
    timestamp: str
    source: str
    object_id: str
    raw_value: str
    declared_type: ScalarType
    is_trend: bool
    reason: str


@dataclass(frozen=True, slots=True)
class TickStats:
    """Итоги одной секунды (одного такта)."""

    tick: int
    sources: int
    samples: int
    valid: int
    invalid: int
    trends: int
    wal_appends: int
    checkpointed: bool
