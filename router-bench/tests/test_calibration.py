import unittest

from runner.calibrate import calibrate


class CalibrationTest(unittest.TestCase):
    def test_all_fixtures_behave(self):
        rep = calibrate()
        self.assertEqual(rep["failures"], [], "\n".join(rep["failures"][:20]))
        self.assertEqual(len(rep["tasks"]), 20)
        for t in rep["tasks"]:
            self.assertGreaterEqual(t["variants"], 5, t)
            self.assertGreaterEqual(t["bad"], t["variants"] * 2, t)


if __name__ == "__main__":
    unittest.main()
