import unittest

from pilot_effort import demo, report


def row(tid, outcome="accepted", calls=1, seconds=30):
    return dict(task_id=tid, outcome=outcome, calls_attempted=calls,
                human_verification_seconds=seconds)


class EffortTests(unittest.TestCase):
    def test_synthetic_rank_reversal(self):
        d = demo()
        a, b = [d[k]["metrics"] for k in ("single", "paired")]
        self.assertAlmostEqual(a["accepted_per_100_attempted_calls"], 750/11)
        self.assertAlmostEqual(b["accepted_per_100_attempted_calls"], 56.25)
        self.assertEqual(a["verification_seconds_per_accepted_task"], 30)
        self.assertAlmostEqual(b["verification_seconds_per_accepted_task"], 25/3)
        self.assertEqual(d["actual_model_calls"], 0)

    def test_failed_calls_and_human_time_count(self):
        d = report([row("a"), row("b", "rejected", 2, 20),
                    row("c", "blocked", 3, 10)], ["a", "b", "c"], setup_seconds=120)
        self.assertEqual(d["model_calls_attempted"], 6)
        self.assertEqual(d["verification_seconds_per_accepted_task"], 60)
        self.assertEqual(d["one_time_checker_setup_seconds"], 120)

    def test_unknown_time_is_not_zero(self):
        d = report([row("a"), row("b", "unverified", 0, None)], ["a", "b"])
        self.assertIsNone(d["verification_seconds_per_accepted_task"])
        self.assertEqual(d["tasks_with_unknown_seconds_by_outcome"]["unverified"], 1)
        self.assertEqual(d["strict_acceptance_rate"], .5)

    def test_undefined_ratios(self):
        self.assertIsNone(report([row("a", calls=0)], ["a"])["accepted_per_100_attempted_calls"])
        self.assertIsNone(report([row("a", "blocked")], ["a"])["verification_seconds_per_accepted_task"])

    def test_missing_duplicate_unexpected_and_invalid_fail(self):
        for rows, ids in (([row("a")], ["a", "b"]),
                          ([row("a"), row("a")], ["a", "b"]),
                          ([row("x")], ["a"]),
                          ([row("a", calls=True)], ["a"])):
            with self.assertRaises(ValueError):
                report(rows, ids)
