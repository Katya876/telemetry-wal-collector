import json
import tempfile
import unittest
from pathlib import Path

from telemetry.trends import TRENDS
from telemetry.window import WindowManager


class WindowTests(unittest.TestCase):
    def test_fixed_capacity_evicts_oldest(self):
        manager = WindowManager(TRENDS[:1], capacity=3)
        for index in range(5):
            manager.add(TRENDS[0].id, f"t{index}", index)
        points = manager.windows[TRENDS[0].id].to_list()
        self.assertEqual([point["v"] for point in points], [2, 3, 4])
        self.assertEqual(manager.sizes()[TRENDS[0].id], 3)

    def test_default_capacity_is_3600(self):
        manager = WindowManager(TRENDS[:1])
        self.assertEqual(manager.capacity, 3600)

    def test_save_creates_json_snapshot(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "nested" / "snapshot.json"
            manager = WindowManager(TRENDS[:1], capacity=5)
            manager.add(TRENDS[0].id, "t0", 1.5)
            manager.save(path)
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(data["capacity"], 5)
            self.assertEqual(data["trends"][TRENDS[0].id], [{"t": "t0", "v": 1.5}])


if __name__ == "__main__":
    unittest.main()
