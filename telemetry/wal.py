"""Самописный WAL (write-ahead log) журнал.

Каждая операция сначала пишется в ``wal.log`` как строка JSON и сбрасывается
на диск через ``os.fsync``. Потом (на контрольной точке) записи применяются
к SQLite. Повторное применение безопасных записей идемпотентно: ``id`` строки
совпадает с номером WAL-записи, а вставка идёт через ``INSERT OR IGNORE``.

При перезапуске ``checkpoint()`` дочитывает всё, что осталось в журнале,
то есть журнал восстанавливает состояние БД после падения.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True, slots=True)
class WalRecord:
    seq: int
    op: str
    table: str
    payload: dict


class WalJournal:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.touch(exist_ok=True)
        self._seq = max((record.seq for record in self.read_all()), default=0)

    @property
    def last_seq(self) -> int:
        return self._seq

    def ensure_min_seq(self, value: int) -> None:
        """Продолжить нумерацию после уже применённых записей из прошлых запусков."""
        if value > self._seq:
            self._seq = value

    def read_all(self) -> list[WalRecord]:
        """Читает журнал; битая/неполная последняя строка игнорируется."""
        records: list[WalRecord] = []
        if not self.path.exists():
            return records
        with self.path.open("r", encoding="utf-8") as stream:
            for line in stream:
                line = line.strip()
                if not line:
                    continue
                try:
                    data = json.loads(line)
                    records.append(
                        WalRecord(
                            seq=int(data["seq"]),
                            op=str(data["op"]),
                            table=str(data["table"]),
                            payload=dict(data.get("payload", {})),
                        )
                    )
                except (ValueError, KeyError, TypeError):
                    # Повреждённая хвостовая запись не мешает восстановлению.
                    continue
        return records

    def append(self, op: str, table: str, payload: dict) -> int:
        return self.append_batch([(op, table, payload)])[0]

    def append_batch(self, entries: Iterable[tuple[str, str, dict]]) -> list[int]:
        """Пишет пачку операций одним fsync и возвращает их номера."""
        entries = list(entries)
        if not entries:
            return []

        seqs: list[int] = []
        with self.path.open("a", encoding="utf-8") as stream:
            for op, table, payload in entries:
                self._seq += 1
                seqs.append(self._seq)
                record = {
                    "seq": self._seq,
                    "op": op,
                    "table": table,
                    "payload": payload,
                }
                stream.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        return seqs

    def pending(self, applied_seq: int) -> list[WalRecord]:
        return [record for record in self.read_all() if record.seq > applied_seq]

    def compact(self, applied_seq: int) -> None:
        """Удаляет из файла уже применённые записи (атомарно)."""
        keep = [record for record in self.read_all() if record.seq > applied_seq]
        tmp = self.path.with_name(self.path.name + ".tmp")
        with tmp.open("w", encoding="utf-8") as stream:
            for record in keep:
                stream.write(
                    json.dumps(
                        {
                            "seq": record.seq,
                            "op": record.op,
                            "table": record.table,
                            "payload": record.payload,
                        },
                        ensure_ascii=False,
                        sort_keys=True,
                    )
                    + "\n"
                )
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, self.path)
