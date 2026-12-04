"""Точка входа: ``python main.py --ticks 10``."""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

from telemetry import SourceSet, TelemetryEngine, TelemetryStore, TRENDS, WindowManager

BASE_DIR = Path(__file__).resolve().parent


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Сбор телеметрии из 4 источников в SQLite через самописный WAL"
    )
    parser.add_argument("--ticks", type=int, default=10, help="число секунд/тактов (по умолчанию 10)")
    parser.add_argument("--duration", type=float, default=None, help="альтернатива: длительность в секундах")
    parser.add_argument("--checkpoint-every", type=int, default=5, help="чекпоинт каждые N тактов")
    parser.add_argument("--seed", type=int, default=42, help="зерно генераторов источников")
    parser.add_argument(
        "--corrupt-rate", type=float, default=0.02, help="доля нарочно невалидных значений"
    )
    parser.add_argument("--db", type=Path, default=BASE_DIR / "data" / "telemetry.db")
    parser.add_argument("--wal", type=Path, default=BASE_DIR / "data" / "wal.log")
    parser.add_argument(
        "--snapshot", type=Path, default=BASE_DIR / "data" / "window_snapshot.json"
    )
    parser.add_argument("--interval", type=float, default=1.0, help="секунд между тактами (по умолчанию 1)")
    parser.add_argument("--fast", action="store_true", help="не выдерживать паузу между тактами")
    parser.add_argument("--quiet", action="store_true", help="не печатать статистику по тактам")
    return parser.parse_args(argv)


async def amain(args: argparse.Namespace) -> None:
    sources = SourceSet.create(TRENDS, count=4, seed=args.seed, corrupt_rate=args.corrupt_rate)
    store = TelemetryStore(args.db, args.wal)
    window = WindowManager(TRENDS)
    try:
        engine = TelemetryEngine(
            store,
            window,
            sources,
            checkpoint_every=args.checkpoint_every,
            snapshot_path=args.snapshot,
            verbose=not args.quiet,
            interval=args.interval,
            pace=not args.fast,
        )
        await engine.run(ticks=args.ticks, duration=args.duration)
        if not args.quiet:
            stats = engine.final_stats()
            print("\nСостояние БД:", {k: stats[k] for k in (
                "readings", "trend_values", "invalid_readings", "wal_pending", "last_wal_seq"
            )})
            print("Точек в окне (по трендам), пример:", dict(list(stats["window_sizes"].items())[:3]))
    finally:
        store.close()


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    asyncio.run(amain(parse_args()))


if __name__ == "__main__":
    main()
