"""Оркестрация сбора: 4 источника параллельно, валидация, WAL, окно 3600."""

from __future__ import annotations

import asyncio
import time
from datetime import datetime, timezone
from itertools import chain
from pathlib import Path
from typing import Any

from .sources import SourceSet
from .storage import TelemetryStore
from .validation import validate_scalar
from .window import WindowManager


class TelemetryEngine:
    def __init__(
        self,
        store: TelemetryStore,
        window: WindowManager,
        sources: SourceSet,
        *,
        checkpoint_every: int = 5,
        snapshot_path: str | Path = "data/window_snapshot.json",
        verbose: bool = True,
        interval: float = 1.0,
        pace: bool = True,
    ) -> None:
        if checkpoint_every < 1:
            raise ValueError("checkpoint_every должен быть >= 1")
        if interval <= 0:
            raise ValueError("interval должен быть > 0")
        self.store = store
        self.window = window
        self.sources = sources
        self.checkpoint_every = checkpoint_every
        self.snapshot_path = Path(snapshot_path)
        self.verbose = verbose
        self.interval = interval
        self.pace = pace
        self.totals: dict[str, int] = {
            "ticks": 0,
            "samples": 0,
            "valid": 0,
            "invalid": 0,
            "trends": 0,
            "wal_appends": 0,
            "checkpoints": 0,
        }

    def _log(self, message: str) -> None:
        if self.verbose:
            print(message)

    async def run(
        self, *, ticks: int | None = None, duration: float | None = None
    ) -> dict[str, int]:
        """Работает пока не кончатся ``ticks`` или ``duration`` секунд.

        Если оба параметра не заданы — выполняет 10 тактов.
        """
        if ticks is None and duration is None:
            ticks = 10
        started = time.monotonic()
        self.store.recover()  # дочитываем WAL, оставшийся после прошлого запуска

        tick = 0
        while True:
            if ticks is not None and tick >= ticks:
                break
            if duration is not None and time.monotonic() - started >= duration:
                break

            tick_started = time.monotonic()
            timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
            # Источники опрашиваются параллельно; у каждого есть своя секунда.
            batches = await asyncio.gather(
                *(
                    asyncio.to_thread(source.generate, tick, timestamp)
                    for source in self.sources.sources
                )
            )
            samples = list(chain.from_iterable(batches))

            valid = invalid = trends = 0
            for sample in samples:
                is_valid, reason = validate_scalar(sample.value, sample.declared_type)
                if not is_valid:
                    # Невалидное значение логируем по идентификатору объекта/тренда.
                    self.store.stage_invalid(sample, reason)
                    invalid += 1
                    continue

                if sample.is_trend:
                    self.store.stage_trend(sample)
                    stored = (
                        int(sample.value)
                        if sample.declared_type == "bool"
                        else float(sample.value)
                    )
                    self.window.add(sample.object_id, sample.timestamp, stored)
                    trends += 1
                else:
                    self.store.stage_reading(sample)
                valid += 1

            wal_appends = self.store.flush()

            is_last = (
                (ticks is not None and tick + 1 >= ticks)
                or (duration is not None and time.monotonic() - started >= duration)
            )
            checkpointed = tick % self.checkpoint_every == 0 or is_last
            if checkpointed:
                self.store.checkpoint()
                self.window.save(self.snapshot_path)
                self.totals["checkpoints"] += 1

            self.totals["ticks"] += 1
            self.totals["samples"] += len(samples)
            self.totals["valid"] += valid
            self.totals["invalid"] += invalid
            self.totals["trends"] += trends
            self.totals["wal_appends"] += wal_appends

            self._log(
                f"[{timestamp}] такт {tick:>3}: источников={len(self.sources)}, "
                f"объектов={len(samples)}, валидных={valid}, невалидных={invalid}, "
                f"трендов={trends}, WAL +{wal_appends}, "
                f"чекпоинт={'да' if checkpointed else 'нет'}"
            )

            # По условию заказчика сбор идёт раз в секунду.
            if self.pace:
                remaining = self.interval - (time.monotonic() - tick_started)
                if remaining > 0:
                    await asyncio.sleep(remaining)
            tick += 1

        self._log(
            f"Итого: тактов={self.totals['ticks']}, объектов={self.totals['samples']}, "
            f"валидных={self.totals['valid']}, невалидных={self.totals['invalid']}, "
            f"чекпоинтов={self.totals['checkpoints']}"
        )
        self._log(f"База: {self.store.db_path} | WAL: {self.store.wal.path} | снимок: {self.snapshot_path}")
        return dict(self.totals)

    def final_stats(self) -> dict[str, Any]:
        result: dict[str, Any] = dict(self.totals)
        result.update(self.store.stats())
        result["window_sizes"] = self.window.sizes()
        return result
