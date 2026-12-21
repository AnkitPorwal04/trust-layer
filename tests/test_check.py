"""The samples come from the editions, so check.py must print the editions' numbers.
Run from the repo root:  python3 -m unittest discover -s tests
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import check  # noqa: E402

S = ROOT / "samples"


def run(*argv: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = check.main(list(argv))
    return code, out.getvalue(), err.getvalue()


class PassK(unittest.TestCase):
    def test_edition_19_numbers(self):
        r = check.passk_numbers(str(S / "runs.csv"), 3)
        self.assertEqual((r["tasks"], r["runs"], r["never_failed"]), (200, 4000, 22))
        self.assertAlmostEqual(r["pass@1"], 0.79825, places=9)
        self.assertAlmostEqual(r["pass^3"], 0.53829, places=3)
        self.assertAlmostEqual(check.passk_numbers(str(S / "runs.csv"), 5)["pass^5"], 0.388675, places=3)

    def test_groups_match_edition_19(self):
        g = check.passk_numbers(str(S / "runs.csv"), 5)["groups"]
        self.assertEqual(list(g), ["1 tool", "2 tools", "3 tools", "5 tools"])
        self.assertEqual([x["tasks"] for x in g.values()], [50, 50, 50, 50])
        self.assertAlmostEqual(g["1 tool"]["pass^5"], 0.66276, places=3)
        self.assertAlmostEqual(g["5 tools"]["pass^5"], 0.137, places=3)
        self.assertAlmostEqual(g["5 tools"]["pass@1"], 0.67, places=9)
        self.assertEqual(g["3 tools"]["never_failed"], 1)

    def test_no_group_column_means_no_groups(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "runs.csv"
            p.write_text("task,passed\nA,1\nA,1\nA,0\n", encoding="utf-8")
            self.assertNotIn("groups", check.passk_numbers(str(p), 3))
            p.write_text("task,group,passed\nA,x,1\nA,y,1\nA,x,0\n", encoding="utf-8")
            code, _, err = run("passk", str(p))
            self.assertEqual(code, 2)
            self.assertIn("two groups", err)

    def test_interval_contains_the_estimate(self):
        r = check.passk_numbers(str(S / "runs.csv"), 3)
        lo, hi = r["interval"]
        self.assertLess(lo, r["pass^3"])
        self.assertGreater(hi, r["pass^3"])

    def test_gate_blocks_under_the_bar(self):
        self.assertEqual(run("passk", str(S / "runs.csv"))[0], 0)
        self.assertEqual(run("passk", str(S / "runs.csv"), "--gate")[0], 1)
        self.assertEqual(run("passk", str(S / "runs.csv"), "--gate", "--bar", "0.5")[0], 0)

    def test_estimators(self):
        self.assertEqual(check.pass_hat_k(20, 20, 5), 1.0)
        self.assertEqual(check.pass_hat_k(20, 4, 5), 0.0)
        self.assertEqual(check.pass_at_k(20, 0, 5), 0.0)
        self.assertEqual(check.pass_at_k(20, 17, 5), 1.0)
        self.assertAlmostEqual(check.pass_hat_k(3, 2, 2), 1 / 3)

    def test_too_few_runs_is_an_error(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "runs.csv"
            p.write_text("task,passed\nA,1\nA,0\n", encoding="utf-8")
            code, _, err = run("passk", str(p))
            self.assertEqual(code, 2)
            self.assertIn("at least 3 runs", err)


class Judge(unittest.TestCase):
    def test_tone_judge_agrees_by_luck(self):
        r = check.judge_numbers(str(S / "labels_tone_judge.csv"))
        self.assertEqual(r["n"], 40)
        self.assertAlmostEqual(r["agreement"], 0.80)
        self.assertAlmostEqual(r["luck"], 0.80)
        self.assertAlmostEqual(r["kappa"], 0.0)
        self.assertEqual(run("judge", str(S / "labels_tone_judge.csv"), "--gate")[0], 1)

    def test_rubric_judge(self):
        r = check.judge_numbers(str(S / "labels_rubric_judge.csv"))
        self.assertAlmostEqual(r["agreement"], 0.975)
        self.assertAlmostEqual(r["kappa"], 0.9254, places=4)
        self.assertEqual(run("judge", str(S / "labels_rubric_judge.csv"), "--gate")[0], 0)

    def test_one_label_everywhere_has_no_kappa(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "labels.csv"
            p.write_text("human,judge\ngood,good\ngood,good\n", encoding="utf-8")
            self.assertIsNone(check.judge_numbers(str(p))["kappa"])
            self.assertEqual(run("judge", str(p), "--gate")[0], 1)


class Effects(unittest.TestCase):
    def test_replay_agent(self):
        r = check.effects_numbers(str(S / "effects.csv"))
        self.assertEqual((r["n"], r["text"], r["effect"], len(r["said_not_done"])), (12, 12, 3, 9))
        self.assertEqual(run("effects", str(S / "effects.csv"), "--gate")[0], 1)


class Input(unittest.TestCase):
    def test_missing_column_and_bad_value(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.csv"
            p.write_text("task,result\nA,1\n", encoding="utf-8")
            code, _, err = run("passk", str(p))
            self.assertEqual(code, 2)
            self.assertIn("Missing: passed", err)
            p.write_text("Task,Passed\nA,maybe\n", encoding="utf-8")
            code, _, err = run("passk", str(p))
            self.assertEqual(code, 2)
            self.assertIn("row 2", err)

    def test_missing_file(self):
        self.assertEqual(run("judge", "no_such_file.csv")[0], 2)


class Team(unittest.TestCase):
    def test_edition_20_numbers(self):
        r = check.team_numbers(str(S / "team.csv"))
        self.assertEqual((r["n"], r["evals"], r["right"], r["hidden"]), (200, 187, 150, 38))
        self.assertEqual((r["twice"], r["gap"], r["both"], r["neither"], r["baseline"]), (22, 28, 8, 8, 167))
        self.assertEqual(run("team", str(S / "team.csv"), "--gate")[0], 1)

    def test_baseline_is_optional(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "t.csv"
            p.write_text("task,outcome_pass,agent_evals_pass,handoff_complete,actions\nA,1,1,1,1\n", encoding="utf-8")
            code, out, _ = run("team", str(p), "--gate")
            self.assertEqual(code, 0)
            self.assertNotIn("baseline", out)


class Drift(unittest.TestCase):
    def test_edition_21_flags(self):
        r = check.drift_numbers(str(S / "scores.csv"))
        self.assertEqual({k: v["flag"] for k, v in r.items()},
                         {"billing": None, "refunds": (4, "down"), "shipping": None, "account": None, "product": (9, "up")})
        self.assertEqual(run("drift", str(S / "scores.csv"), "--gate")[0], 1)

    def test_a_perfect_start_does_not_crash(self):
        self.assertIsNone(check.drift_flags([(w, 50, 50) for w in range(1, 6)]))
        self.assertEqual(check.drift_flags([(1, 50, 50), (2, 50, 50), (3, 50, 50), (4, 30, 50)]), (4, "down"))


class Calibrate(unittest.TestCase):
    def test_edition_22_numbers(self):
        r = check.calibrate_numbers(str(S / "answers.csv"))
        self.assertEqual([b["n"] for b in r["buckets"]], [62, 100, 144, 694])
        self.assertAlmostEqual(r["buckets"][1]["right"], 49.0)

    def test_gate_blocks_and_zero_to_one_is_refused(self):
        self.assertEqual(run("calibrate", str(S / "answers.csv"), "--gate")[0], 1)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "a.csv"
            p.write_text("confidence,passed\n0.9,1\n", encoding="utf-8")
            self.assertEqual(run("calibrate", str(p))[0], 2)


class Gate(unittest.TestCase):
    def test_missing_log_is_never_a_pass(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "list.json"
            good = ["judge", str(S / "labels_rubric_judge.csv")]
            p.write_text(json.dumps([{"item": "judge", "run": good}]), encoding="utf-8")
            self.assertEqual(run("gate", str(p))[0], 0)
            p.write_text(json.dumps([{"item": "judge", "run": good}, {"item": "gone", "run": ["effects", "nope.csv"]}]), encoding="utf-8")
            code, out, _ = run("gate", str(p))
            self.assertEqual(code, 1)
            self.assertIn("DID NOT RUN  gone", out)


if __name__ == "__main__":
    unittest.main()
