import runpy
import unittest
from pathlib import Path

monitor = runpy.run_path(str(Path(__file__).with_name("kodi-health.py")))
tick = monitor["tick"]
tick.__globals__["diag"] = lambda: "Test"


class HealthTest(unittest.TestCase):
    def test_startup(self):
        for start, now in [(0, 500), (10, 189)]:
            tick((0, 0), start, now, self.fail, self.fail)

    def test_threshold_and_recovery(self):
        events = []
        prev = (0, 0)
        for i, reply in enumerate(["timeout", "timeout", "OK", "timeout", "timeout", "timeout", "timeout", "OK"]):
            prev, _ = tick(prev, 1, 200 + i * 30, lambda: reply, events.append)
            self.assertEqual(len(events), int(i >= 5) + int(i == 7))
        self.assertIn("wieder", events[-1])

    def test_restart_resets_counter(self):
        prev, _ = tick((1, 2), 500, 501, self.fail, self.fail)
        self.assertEqual(prev, (500, 0))


if __name__ == "__main__":
    unittest.main()
