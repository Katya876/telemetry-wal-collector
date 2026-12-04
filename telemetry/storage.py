"""Хранилище SQLite + применение записей самописного WAL-журнала."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from .models import Sample
from .validation import encode_value
from .wal import WalJournal, WalRecord

SCHEMA = """
CREATE TABLE IF NOT EXISTS readings (
    id         INTEGER PRIMARY KEY,
    ts         TEXT NOT NULL,
    tick       INTEGER NOT NULL,
    source     TEXT NOT NULL,
    object_id  TEXT NOT NULL,
    value_num  REAL,
    value_bool INTEGER,
    value_type TEXT NOT NULL,
    is_trend   INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_readings_object ON readings(object_id);

CREATE TABLE IF NOT EXISTS trend_values (
    id         INTEGER PRIMARY KEY,
    ts         TEXT NOT NULL,
    tick       INTEGER NOT NULL,
    source     TEXT NOT NULL,
    trend_id   TEXT NOT NULL,
    value_num  REAL,
    value_bool INTEGER,
    value_type TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_trend_values_trend ON trend_values(trend_id);

CREATE TABLE IF NOT EXISTS invalid_readings (
    id            INTEGER PRIMARY KEY,
    ts            TEXT NOT NULL,
    tick          INTEGER NOT NULL,
    source        TEXT NOT NULL,
    object_id     TEXT NOT NULL,
    is_trend      INTEGER NOT NULL DEFAULT 0,
    raw_value     TEXT NOT NULL,
    declared_type TEXT NOT NULL,
    reason        TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_invalid_object ON invalid_readings(object_id);

CREATE TABLE IF NOT EXISTS meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
INSERT OR IGNORE INTO meta(key, value) VALUES ('last_wal_seq', '0');
"""


class TelemetryStore:
    def __init__(self, db_path: str | Path, wal_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.wal = WalJournal(wal_path)

        self.conn = sqlite3.connect(self.db_path)
        # WAL ведём сами; у SQLite обычный журнал отката и полная синхронизация.
        self.conn.execute("PRAGMA journal_mode=DELETE")
        self.conn.execute("PRAGMA synchronous=FULL")
        self.conn.executescript(SCHEMA)
        self.conn.commit()

        # Журнал мог быть уплотнён, но id в БД уже заняты — продолжаем нумерацию
        # с максимального существующего id, иначе INSERT OR IGNORE всё отбросит.
        max_id = max(
            int(
                self.conn.execute(
                    f"SELECT COALESCE(MAX(id), 0) FROM {table}"
                ).fetchone()[0]
            )
            for table in ("readings", "trend_values", "invalid_readings")
        )
        self.wal.ensure_min_seq(max(self._last_applied(), max_id))
        self._buffer: list[tuple[str, str, dict[str, Any]]] = []

    # --- этап 1: операция попадает в буфер и затем в WAL ---
    def stage_reading(self, sample: Sample) -> None:
        num, boolean, value_type = encode_value(sample.value, sample.declared_type)
        self._buffer.append(
            (
                "insert",
                "readings",
                {
                    "ts": sample.timestamp,
                    "tick": sample.tick,
                    "source": sample.source,
                    "object_id": sample.object_id,
                    "value_num": num,
                    "value_bool": boolean,
                    "value_type": value_type,
                    "is_trend": int(sample.is_trend),
                },
            )
        )

    def stage_trend(self, sample: Sample) -> None:
        num, boolean, value_type = encode_value(sample.value, sample.declared_type)
        self._buffer.append(
            (
                "insert",
                "trend_values",
                {
                    "ts": sample.timestamp,
                    "tick": sample.tick,
                    "source": sample.source,
                    "trend_id": sample.object_id,
                    "value_num": num,
                    "value_bool": boolean,
                    "value_type": value_type,
                },
            )
        )

    def stage_invalid(self, sample: Sample, reason: str) -> None:
        self._buffer.append(
            (
                "insert",
                "invalid_readings",
                {
                    "ts": sample.timestamp,
                    "tick": sample.tick,
                    "source": sample.source,
                    "object_id": sample.object_id,
                    "is_trend": int(sample.is_trend),
                    "raw_value": repr(sample.value),
                    "declared_type": sample.declared_type,
                    "reason": reason,
                },
            )
        )

    def flush(self) -> int:
        """Сбрасывает накопленные операции в WAL одним fsync."""
        if not self._buffer:
            return 0
        written = len(self.wal.append_batch(self._buffer))
        self._buffer.clear()
        return written

    # --- этап 2: применение WAL к БД и контрольная точка ---
    def _last_applied(self) -> int:
        row = self.conn.execute("SELECT value FROM meta WHERE key='last_wal_seq'").fetchone()
        return int(row[0]) if row else 0

    def _apply(self, record: WalRecord) -> bool:
        """Применяет одну запись WAL. Метод с явной if/elif/else-логикой."""
        payload = record.payload

        if record.op == "insert":
            if record.table == "readings":
                cursor = self.conn.execute(
                    "INSERT OR IGNORE INTO readings "
                    "(id, ts, tick, source, object_id, value_num, value_bool, value_type, is_trend) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        record.seq,
                        payload["ts"],
                        payload["tick"],
                        payload["source"],
                        payload["object_id"],
                        payload.get("value_num"),
                        payload.get("value_bool"),
                        payload["value_type"],
                        payload["is_trend"],
                    ),
                )
            elif record.table == "trend_values":
                cursor = self.conn.execute(
                    "INSERT OR IGNORE INTO trend_values "
                    "(id, ts, tick, source, trend_id, value_num, value_bool, value_type) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        record.seq,
                        payload["ts"],
                        payload["tick"],
                        payload["source"],
                        payload["trend_id"],
                        payload.get("value_num"),
                        payload.get("value_bool"),
                        payload["value_type"],
                    ),
                )
            elif record.table == "invalid_readings":
                cursor = self.conn.execute(
                    "INSERT OR IGNORE INTO invalid_readings "
                    "(id, ts, tick, source, object_id, is_trend, raw_value, declared_type, reason) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        record.seq,
                        payload["ts"],
                        payload["tick"],
                        payload["source"],
                        payload["object_id"],
                        payload["is_trend"],
                        payload["raw_value"],
                        payload["declared_type"],
                        payload["reason"],
                    ),
                )
            else:
                raise ValueError(f"неизвестная таблица WAL: {record.table!r}")
            return cursor.rowcount > 0

        if record.op == "update":
            if record.table != "meta":
                raise ValueError(f"update поддерживается только для meta, получено {record.table!r}")
            self.conn.execute(
                "INSERT OR REPLACE INTO meta(key, value) VALUES (?, ?)",
                (payload["key"], str(payload["value"])),
            )
            return True

        if record.op == "delete":
            if record.table not in ("readings", "trend_values", "invalid_readings"):
                raise ValueError(f"delete для таблицы {record.table!r} не поддерживается")
            cursor = self.conn.execute(
                f"DELETE FROM {record.table} WHERE id = ?", (payload["id"],)
            )
            return cursor.rowcount > 0

        raise ValueError(f"неизвестная операция WAL: {record.op!r}")

    def checkpoint(self) -> tuple[int, int]:
        """Применяет незакоммиченные записи, фиксирует seq и уплотняет WAL.

        Возвращает ``(применено, всего_в_пачке)``.
        """
        self.flush()
        pending = self.wal.pending(self._last_applied())
        if not pending:
            return 0, 0

        applied = 0
        with self.conn:
            for record in pending:
                if self._apply(record):
                    applied += 1
            max_seq = max(record.seq for record in pending)
            self.conn.execute(
                "UPDATE meta SET value = ? WHERE key = 'last_wal_seq'", (str(max_seq),)
            )
        # БД уже зафиксирована — можно убрать применённые записи из журнала.
        self.wal.compact(max_seq)
        return applied, len(pending)

    def recover(self) -> tuple[int, int]:
        """Восстановление после падения: дочитываем остатки WAL."""
        return self.checkpoint()

    # --- удобные запросы ---
    def stats(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for table in ("readings", "trend_values", "invalid_readings"):
            counts[table] = int(
                self.conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            )
        counts["wal_pending"] = len(self.wal.pending(self._last_applied()))
        counts["last_wal_seq"] = self._last_applied()
        return counts

    def recent_trend(self, trend_id: str, limit: int = 10) -> list[tuple]:
        return self.conn.execute(
            "SELECT ts, value_num, value_bool, value_type FROM trend_values "
            "WHERE trend_id = ? ORDER BY id DESC LIMIT ?",
            (trend_id, limit),
        ).fetchall()

    def close(self) -> None:
        self.conn.close()

    def __enter__(self) -> "TelemetryStore":
        return self

    def __exit__(self, *args: object) -> None:
        self.close()
