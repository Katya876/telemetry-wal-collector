"""Демонстрация восстановления самописного WAL после «падения» программы."""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from telemetry import TelemetryStore
from telemetry.models import Sample

TS = "2026-12-03T12:00:00+00:00"


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        db, wal = root / "demo.db", root / "wal.log"

        # «Программа упала»: данные есть в WAL, но не применены к SQLite.
        crashed = TelemetryStore(db, wal)
        crashed.stage_reading(Sample(1, TS, "source-1", "obj_0001", 12.5, "float"))
        crashed.stage_trend(Sample(1, TS, "source-1", "trend_00", 75.3, "float", True))
        crashed.flush()
        print(f"До восстановления: строк в БД = {crashed.stats()['readings']}, "
              f"записей в WAL = {crashed.stats()['wal_pending']}")
        crashed.close()

        # Новый запуск дочитывает журнал.
        restored = TelemetryStore(db, wal)
        try:
            applied, total = restored.recover()
            print(f"recover(): применено {applied} из {total}")
            print(f"После восстановления: readings={restored.stats()['readings']}, "
                  f"trend_values={restored.stats()['trend_values']}, "
                  f"wal_pending={restored.stats()['wal_pending']}")
        finally:
            restored.close()


if __name__ == "__main__":
    main()
