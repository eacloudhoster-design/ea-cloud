import unittest
from sample import summarize
from simulate import run, TIERS


class CapacityTests(unittest.TestCase):
    def test_tiers(self):
        for n in TIERS:
            row = run(n, 4)
            self.assertEqual(row['duplicates_dropped'], (n - 1) * 20)
            self.assertLessEqual(row['p50_ms'], row['p95_ms'])
            self.assertLessEqual(row['p95_ms'], row['p99_ms'])

    def test_recovery_and_budget(self):
        row = run(500, 32)
        self.assertEqual(row['reconnect_waits'], 1)
        self.assertGreater(row['ack_reconciled'], 0)
        self.assertEqual(row['rand_at_six'], 16800)
        self.assertEqual(row['rand_at_three'], 33400)

    def test_unit_restart(self):
        old = (1, 0, 1, 0, 0)
        self.assertEqual(summarize(old, (1, 500000, 3, 123, 0))['cores'], .25)
        self.assertIsNone(summarize(old, (2, 500000, 3, 123, 0))['cores'])
        self.assertEqual(summarize(old, None)['status'], 'unavailable')
