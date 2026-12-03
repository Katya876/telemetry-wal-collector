"""Окно видимости на 3600 элементов.

График строится по точкам: одна точка = одно значение. Держим последние
3600 точек по каждому тренду; более старые вытесняются автоматически.
Графического интерфейса нет — снимок окна сохраняется в JSON.
"""

from __future__ import annotations

import json
from collections import deque
from pathlib import Path
from typing import Any, Iterable

DEFAULT_CAPACITY = 3600


class TrendWindow:
    def __init__(self, trend_id: str, capacity: int = DEFAULT_CAPACITY) -> None:
        if capacity < 1:
            raise ValueError("ёмкость окна должна быть положительной")
        self.trend_id = trend_id
        self.capacity = capacity
        self.points: deque[dict[str, Any]] = deque(maxlen=capacity)

    def add(self, ts: str, value: float | int) -> None:
        self.points.append({"t": ts, "v": value})

    def to_list(self) -> list[dict[str, Any]]:
        return list(self.points)


class WindowManager:
    def __init__(
        self,
        trends: Iterable[Any],
        capacity: int = DEFAULT_CAPACITY,
    ) -> None:
        self.capacity = capacity
        self.windows: dict[str, TrendWindow] = {
            trend.id: TrendWindow(trend.id, capacity) for trend in trends
        }

    def add(self, trend_id: str, ts: str, value: float | int) -> None:
        window = self.windows.get(trend_id)
        if window is None:
            raise KeyError(f"неизвестный тренд: {trend_id!r}")
        window.add(ts, value)

    def to_dict(self) -> dict[str, Any]:
        return {
            "capacity": self.capacity,
            "trends": {
                trend_id: window.to_list() for trend_id, window in self.windows.items()
            },
        }

    def save(self, path: str | Path) -> Path:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = self.to_dict()
        tmp = target.with_name(target.name + ".tmp")
        with tmp.open("w", encoding="utf-8") as stream:
            json.dump(payload, stream, ensure_ascii=False)
        tmp.replace(target)
        return target

    def sizes(self) -> dict[str, int]:
        return {trend_id: len(window.points) for trend_id, window in self.windows.items()}
