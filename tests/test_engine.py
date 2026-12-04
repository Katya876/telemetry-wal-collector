import asyncio
import tempfile
import unittest
from pathlib import Path

from telemetry.engine import TelemetryEngine
from telemetry.sources import SourceSet
from telemetry.storage import TelemetryStore
from telemetry.trends import TRENDS
from telemetry.window import WindowManager


class EngineTests(unittest.TestCase):
    def test_two_ticks_end_to_end(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            store = TelemetryStore(root / "engine.db", root / "wal.log")
            window = WindowManager(TRENDS)
            sources = SourceSet.create(TRENDS, count=4, seed=7)
            engine = TelemetryEngine(
                store,
                window,
                sources,
                checkpoint_every=1,
                snapshot_path=root / "snapshot.json",
                verbose=False,
                pace=False,
            )
            try:
                stats = asyncio.run(engine.run(ticks=2))
                self.assertEqual(stats["ticks"], 2)
                self.assertGreater(stats["samples"], 800)
                self.assertGreater(stats["valid"], 0)
                self.assertGreater(stats["invalid"], 0)
                self.assertGreater(stats["trends"], 0)

                db = store.stats()
                self.assertEqual(db["wal_pending"], 0)
                self.assertGreater(db["readings"], 0)
                self.assertGreater(db["trend_values"], 0)
                self.assertGreater(db["invalid_readings"], 0)
                self.assertTrue((root / "snapshot.json").exists())

                sizes = window.sizes()
                self.assertEqual(len(sizes), 20)
                self.assertTrue(all(0 < size <= 3600 for size in sizes.values()))
            finally:
                store.close()

    def test_zero_ticks_does_nothing(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            store = TelemetryStore(root / "empty.db", root / "wal.log")
            engine = TelemetryEngine(
                store,
                WindowManager(TRENDS),
                SourceSet.create(TRENDS, seed=1),
                verbose=False,
                pace=False,
            )
            try:
                stats = asyncio.run(engine.run(ticks=0))
                self.assertEqual(stats["ticks"], 0)
                self.assertEqual(store.stats()["readings"], 0)
            finally:
                store.close()


if __name__ == "__main__":
    unittest.main()
