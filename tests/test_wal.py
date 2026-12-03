import tempfile
import unittest
from pathlib import Path

from telemetry.wal import WalJournal


class WalTests(unittest.TestCase):
    def test_append_batch_assigns_sequential_ids(self):
        with tempfile.TemporaryDirectory() as folder:
            journal = WalJournal(Path(folder) / "wal.log")
            seqs = journal.append_batch(
                [
                    ("insert", "readings", {"a": 1}),
                    ("insert", "trend_values", {"a": 2}),
                ]
            )
            self.assertEqual(seqs, [1, 2])
            self.assertEqual([record.seq for record in journal.read_all()], [1, 2])
            self.assertEqual([record.table for record in journal.read_all()], ["readings", "trend_values"])

    def test_pending_and_compact(self):
        with tempfile.TemporaryDirectory() as folder:
            journal = WalJournal(Path(folder) / "wal.log")
            journal.append_batch([("insert", "readings", {"n": i}) for i in range(5)])
            self.assertEqual(len(journal.pending(2)), 3)
            journal.compact(2)
            self.assertEqual([record.seq for record in journal.read_all()], [3, 4, 5])

    def test_broken_tail_line_is_ignored(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "wal.log"
            journal = WalJournal(path)
            journal.append("insert", "readings", {"ok": True})
            with path.open("a", encoding="utf-8") as stream:
                stream.write("{broken json\n")
            self.assertEqual(len(journal.read_all()), 1)

    def test_seq_continues_after_reopen(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "wal.log"
            WalJournal(path).append("insert", "readings", {"a": 1})
            reopened = WalJournal(path)
            self.assertEqual(reopened.append("insert", "readings", {"a": 2}), 2)


if __name__ == "__main__":
    unittest.main()
