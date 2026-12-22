"""Cohen's kappa with a seeded bootstrap interval: judge --interval (edition 17's method).
Run from the repo root:  python3 -m unittest discover -s tests
"""
from __future__ import annotations

import unittest

from test_check import S, check, run


class KappaInterval(unittest.TestCase):
    def test_bootstrap_skips_undefined_draws(self):
        self.assertEqual(check.kappa_interval([("yes", "yes"), ("no", "no")]), (1.0, 1.0))
        self.assertIsNone(check.kappa_interval([("yes", "yes")] * 5))
        self.assertIsNone(check.kappa_interval([]))

    def test_perfect_disagreement(self):
        self.assertEqual(check.kappa_interval([("good", "bad"), ("bad", "good")]), (-1.0, 0.0))

    def test_tiny_number_of_draws(self):
        lo, hi = check.kappa_interval([("good", "good"), ("bad", "bad"), ("good", "bad")], n_boot=1)
        self.assertEqual(lo, hi)

    def test_seeded_and_reproducible(self):
        pairs = check.judge_pairs(str(S / "labels_rubric_judge.csv"))
        lo, hi = check.kappa_interval(pairs)
        self.assertEqual((lo, hi), check.kappa_interval(pairs, seed=17))
        self.assertAlmostEqual(lo, 0.7241, places=4)
        self.assertEqual(hi, 1.0)
        self.assertNotEqual(check.kappa_interval(pairs, seed=1), (lo, hi))

    def test_judge_prints_interval_only_when_asked(self):
        path = str(S / "labels_rubric_judge.csv")
        code, out, err = run("judge", path)
        self.assertNotIn("interval", out)
        code, out, err = run("judge", path, "--interval", "--gate")
        self.assertEqual((code, err), (0, ""))
        self.assertIn("kappa 0.93   95% interval 0.72 to 1.00\n", out)
        self.assertEqual(out, run("judge", path, "--interval", "--gate")[1])
        self.assertIn("95% interval 0.73 to 1.00", run("judge", path, "--interval", "--seed", "1")[1])

    def test_tone_judge_interval_and_gate(self):
        path = str(S / "labels_tone_judge.csv")
        code, out, _ = run("judge", path, "--interval", "--gate")
        self.assertEqual(code, 1)
        self.assertIn("kappa 0.00   95% interval 0.00 to 0.00", out)


if __name__ == "__main__":
    unittest.main()
