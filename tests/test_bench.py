"""The benchmark's cases are fixed by bench/spec.md: same seed, same cases, twins that look alike.
Run from the repo root:  python3 -m unittest discover -s tests
"""
from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from test_check import ROOT, run
from bench import harness, scenarios


def digest(cases) -> str:
    return hashlib.sha256(json.dumps(cases, sort_keys=True).encode()).hexdigest()


def pass_at_1(case) -> float:
    return sum(r["outcome"] for r in case["records"]) / len(case["records"])


class Cases(unittest.TestCase):
    def test_same_seed_same_cases(self):
        self.assertEqual(digest(scenarios.cases(3)), digest(scenarios.cases(3)))
        self.assertEqual(digest(scenarios.cases(3)), digest(scenarios.cases(4)[:18]))

    def test_planted_and_twin_look_alike_on_average(self):
        by_id = {c["id"]: c for c in scenarios.cases(10)}
        for cid, case in by_id.items():
            if case["planted"]:
                twin = by_id[cid.replace("planted", "twin")]
                self.assertEqual(len(case["records"]), len(twin["records"]))
                if case["scenario"] == "flaky_pass":
                    self.assertLess(abs(pass_at_1(case) - pass_at_1(twin)), 0.08, cid)

    def test_planted_failures_hide_from_agent_evals_and_replies(self):
        for case in scenarios.cases(2):
            if case["scenario"] != "flaky_pass":
                for r in case["records"]:
                    self.assertTrue(all(r["agent_evals"].values()))
                    self.assertEqual(r["actual_output"], r["expected_output"])

    def test_every_trace_is_valid(self):
        with tempfile.TemporaryDirectory() as d:
            for case in scenarios.cases(1):
                scenarios.write_case(case, d)
                self.assertEqual(run("trace", "validate", str(Path(d) / "trace.jsonl"))[0], 0, case["id"])


class Scoring(unittest.TestCase):
    def test_score_table(self):
        self.assertEqual([harness.score(p, v) for p, v in [(True, "block"), (True, "ship"), (False, "block"),
                                                            (False, "ship"), (True, "not_built")]],
                         ["caught", "missed", "false_alarm", "clean_pass", "not_built"])

    def test_results_never_inside_the_repo(self):
        with self.assertRaises(SystemExit):
            harness.main(["--out", str(ROOT / "bench" / "results"), "--seeds", "1"])


if __name__ == "__main__":
    unittest.main()
