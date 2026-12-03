"""Генераторы телеметрии.

Четыре независимых источника. Раз в секунду каждый отдаёт случайное число
объектов из диапазона 100..600 (диапазон задаёт источник), плюс значения
всех 20 трендов. Источники создаются локально — внешние сервисы не нужны.
"""

from __future__ import annotations

import random
from typing import Iterable

from .models import SUPPORTED_TYPES, Sample, Trend


class TelemetrySource:
    def __init__(
        self,
        name: str,
        trends: Iterable[Trend],
        *,
        min_objects: int = 100,
        max_objects: int = 600,
        pool_size: int = 1000,
        corrupt_rate: float = 0.02,
        seed: int | None = None,
    ) -> None:
        if min_objects < 1 or max_objects < min_objects:
            raise ValueError("некорректный диапазон числа объектов")
        if not 0.0 <= corrupt_rate <= 1.0:
            raise ValueError("corrupt_rate должен быть в [0, 1]")

        self.name = name
        self.trends = tuple(trends)
        self.trend_ids = {trend.id for trend in self.trends}
        self.min_objects = min_objects
        self.max_objects = max_objects
        self.corrupt_rate = corrupt_rate
        self.rng = random.Random(seed)

        if len(self.trends) > pool_size:
            raise ValueError("трендов больше, чем размер пула объектов")

        # Пул из 1000 объектов: первые 20 — тренды, остальные — обычные.
        self.pool: tuple[str, ...] = tuple(
            [trend.id for trend in self.trends]
            + [f"obj_{i:04d}" for i in range(pool_size - len(self.trends))]
        )
        self.types: dict[str, str] = {
            obj_id: self.rng.choice(SUPPORTED_TYPES) for obj_id in self.pool
        }
        for trend in self.trends:
            self.types[trend.id] = trend.declared_type

    def generate(self, tick: int, timestamp: str) -> list[Sample]:
        """Формирует пачку значений за одну секунду."""
        count = self.rng.randint(self.min_objects, self.max_objects)
        samples: list[Sample] = []

        for _ in range(count):
            obj_id = self.rng.choice(self.pool)
            declared = self.types[obj_id]
            value = self._value(declared)
            if self.rng.random() < self.corrupt_rate:
                value = self._corrupt()
            samples.append(
                Sample(tick, timestamp, self.name, obj_id, value, declared, obj_id in self.trend_ids)
            )

        # Тренды приходят каждый такт гарантированно.
        for trend in self.trends:
            value = self._value(trend.declared_type)
            if self.rng.random() < self.corrupt_rate:
                value = self._corrupt()
            samples.append(
                Sample(tick, timestamp, self.name, trend.id, value, trend.declared_type, True)
            )

        return samples

    def _value(self, declared: str) -> object:
        if declared == "bool":
            return self.rng.choice((True, False))
        if declared == "int":
            return self.rng.randint(0, 10_000)
        return round(self.rng.uniform(-500.0, 500.0), 3)

    def _corrupt(self) -> object:
        """Нарочно невалидное значение, чтобы проверить логирование по трендам."""
        return self.rng.choice(
            (None, "bad-value", [], {}, float("nan"), float("inf"), complex(1, 2))
        )


class SourceSet:
    """Набор из четырёх источников (по условию задания)."""

    def __init__(self, sources: list[TelemetrySource]) -> None:
        if not sources:
            raise ValueError("нужен хотя бы один источник")
        self.sources = tuple(sources)

    @classmethod
    def create(
        cls,
        trends: Iterable[Trend],
        *,
        count: int = 4,
        seed: int | None = None,
        corrupt_rate: float = 0.02,
    ) -> "SourceSet":
        sources = [
            TelemetrySource(
                name=f"source-{index + 1}",
                trends=trends,
                corrupt_rate=corrupt_rate,
                seed=None if seed is None else seed + index,
            )
            for index in range(count)
        ]
        return cls(sources)

    def __len__(self) -> int:
        return len(self.sources)
