import tempfile
import unittest
from pathlib import Path

from telemetry.models import Sample
from telemetry.storage import TelemetryStore

TS = "2026-12-03T10:00:00+00:00"


def sample(object_id="obj_0001", value=10.5, declared="float", is_trend=False):
    return Sample(1, TS, "source-1", object_id, value, declared, is_trend)


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)
        self.db = self.root / "test.db"
        self.wal = self.root / "wal.log"
        self.store = TelemetryStore(self.db, self.wal)

    def tearDown(self):
        self.store.close()
        self.folder.cleanup()

    def test_valid_and_trend_values_are_committed(self):
        self.store.stage_reading(sample())
        self.store.stage_trend(sample("trend_00", 1.25, "float", True))
        applied, total = self.store.checkpoint()
        self.assertEqual((applied, total), (2, 2))
        self.assertEqual(self.store.stats()["readings"], 1)
        self.assertEqual(self.store.stats()["trend_values"], 1)
        self.assertEqual(self.store.stats()["wal_pending"], 0)

    def test_replay_is_idempotent(self):
        self.store.stage_reading(sample())
        self.store.flush()
        record = self.store.wal.read_all()[0]
        self.store.checkpoint()

        # Повторное применение уже записанной операции не должно дублировать строку.
        with self.store.conn:
            applied_again = self.store._apply(record)
        self.assertFalse(applied_again)
        self.assertEqual(self.store.stats()["readings"], 1)

    def test_invalid_value_is_logged_by_object(self):
        self.store.stage_invalid(sample("trend_07", "bad", "bool", True), "expected bool, got str")
        self.store.checkpoint()
        row = self.store.conn.execute(
            "SELECT object_id, is_trend, reason FROM invalid_readings"
        ).fetchone()
        self.assertEqual(row, ("trend_07", 1, "expected bool, got str"))

    def test_recover_reads_wal_left_after_crash(self):
        self.store.stage_reading(sample("obj_0002", 3))
        self.store.stage_invalid(sample("obj_0003", None, "float"), "expected float, got NoneType")
        self.store.flush()
        self.store.close()

        restored = TelemetryStore(self.db, self.wal)
        try:
            applied, _ = restored.recover()
            self.assertEqual(applied, 2)
            stats = restored.stats()
            self.assertEqual(stats["readings"], 1)
            self.assertEqual(stats["invalid_readings"], 1)
            self.assertEqual(stats["wal_pending"], 0)
        finally:
            restored.close()
        # tearDown закроет уже закрытое соединение — это безопасно для sqlite3.

    def test_new_run_appends_after_previous_checkpoint(self):
        self.store.stage_reading(sample("obj_0001", 1.0))
        self.store.checkpoint()
        self.store.close()

        # После перезапуска WAL пуст, но id 1 уже занят в БД.
        restarted = TelemetryStore(self.db, self.wal)
        try:
            restarted.stage_reading(sample("obj_0002", 2.0))
            restarted.checkpoint()
            self.assertEqual(restarted.stats()["readings"], 2)
            self.assertEqual(restarted.stats()["last_wal_seq"], 2)
        finally:
            restarted.close()

    def test_unknown_wal_operation_raises(self):
        self.store.wal.append("replace", "readings", {})
        with self.assertRaises(ValueError):
            self.store.checkpoint()


if __name__ == "__main__":
    unittest.main()
