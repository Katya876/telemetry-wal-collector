import unittest

from telemetry.sources import SourceSet, TelemetrySource
from telemetry.trends import TRENDS
from telemetry.validation import SUPPORTED_TYPES


class SourceTests(unittest.TestCase):
    def test_four_sources_with_range_100_600(self):
        sources = SourceSet.create(TRENDS, seed=1, corrupt_rate=0.0)
        self.assertEqual(len(sources), 4)
        for source in sources.sources:
            batch = source.generate(0, "2026-12-03T10:00:00+00:00")
            ordinary = [item for item in batch if not item.is_trend]
            self.assertTrue(100 <= len(ordinary) <= 600)
            # 20 трендов приходят гарантированно; часть может попасться и в случайной пачке.
            trend_ids = {item.object_id for item in batch if item.is_trend}
            self.assertEqual(trend_ids, {trend.id for trend in TRENDS})
            self.assertGreaterEqual(sum(item.is_trend for item in batch), 20)
            self.assertTrue(all(item.declared_type in SUPPORTED_TYPES for item in batch))

    def test_trends_come_every_second(self):
        source = TelemetrySource("source-1", TRENDS, seed=5, corrupt_rate=0.0)
        for tick in range(3):
            batch = source.generate(tick, "ts")
            ids = {item.object_id for item in batch if item.is_trend}
            self.assertEqual(ids, {trend.id for trend in TRENDS})

    def test_invalid_values_can_be_generated(self):
        source = TelemetrySource("source-1", TRENDS, seed=3, corrupt_rate=0.5)
        batch = source.generate(0, "ts")
        self.assertGreater(sum(1 for item in batch if not isinstance(item.value, (bool, int, float))), 0)


if __name__ == "__main__":
    unittest.main()
