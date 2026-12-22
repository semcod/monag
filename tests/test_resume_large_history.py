"""Large archived ticket files are read; a file over its limit is named (ticket-190)."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from monag import resume

TICKETS = "sprint:\n  tickets:\n    {id}:\n      id: {id}\n      name: Example\n      status: {status}\n      priority: normal\n"


class LargeHistoryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.sprints = self.root / ".planfile" / "sprints"
        self.sprints.mkdir(parents=True)

    def write(self, name, ticket, status, size):
        text = TICKETS.format(id=ticket, status=status)
        (self.sprints / name).write_text(text + "#" * (size - len(text)))

    def read(self):
        with patch.object(resume, "ACTIVE_READ_LIMIT", 1_000), patch.object(resume, "HISTORY_READ_LIMIT", 4_000):
            tickets, _, errors = resume.planfile(self.root)
        return {t["id"]: t["status"] for t in tickets}, errors

    def test_history_larger_than_the_active_limit_is_read(self):
        self.write("current.yaml", "PLF-001", "open", 500)
        self.write("history-2026-11-05.yaml", "PLF-002", "blocked", 3_000)
        self.write("archive-2026-06.yaml", "PLF-003", "done", 3_000)
        self.assertEqual(self.read(), ({"PLF-001": "open", "PLF-002": "blocked", "PLF-003": "done"}, []))

    def test_a_file_at_its_limit_is_read(self):
        self.write("current.yaml", "PLF-001", "open", 1_000)
        self.write("history-2026-11-05.yaml", "PLF-002", "done", 4_000)
        self.assertEqual(self.read()[1], [])

    def test_oversized_history_is_still_an_error_and_names_the_limit(self):
        self.write("current.yaml", "PLF-001", "open", 500)
        self.write("history-2026-11-05.yaml", "PLF-002", "done", 4_001)
        tickets, errors = self.read()
        self.assertEqual(tickets, {"PLF-001": "open"})
        self.assertEqual(len(errors), 1)
        self.assertIn("history-2026-11-05.yaml: file exceeds the", errors[0])
        self.assertTrue(errors[0].historical)

    def test_the_active_list_keeps_its_smaller_limit(self):
        self.write("current.yaml", "PLF-001", "open", 1_001)
        tickets, errors = self.read()
        self.assertEqual(tickets, {})
        self.assertEqual([(e.kind, e.historical) for e in errors], [("file_error", False)])

    def test_the_released_limits_cover_the_observed_files(self):
        self.assertEqual(resume.ACTIVE_READ_LIMIT, 5_000_000)
        self.assertGreaterEqual(resume.HISTORY_READ_LIMIT, 2 * 9_496_872)


if __name__ == "__main__":
    unittest.main()
