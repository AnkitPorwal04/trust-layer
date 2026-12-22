"""A trace (spec/trace-v1.md) must give a check exactly what the matching CSV gives it.
Run from the repo root:  python3 -m unittest discover -s tests
"""
from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from test_check import S, inside, run


def write_trace(folder: str, name: str, events: list) -> str:
    path = str(Path(folder) / name)
    with open(path, "w", encoding="utf-8") as f:
        for e in events:
            f.write((e if isinstance(e, str) else json.dumps(e)) + "\n")
    return path


def rows(name: str) -> list[dict]:
    with open(S / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def passk_trace() -> list[dict]:
    return [{"type": "outcome", "task": r["task"], "run": int(r["run"]), "group": r["group"],
             "passed": r["passed"] == "1"} for r in rows("runs.csv")]


def effects_trace() -> list[dict]:
    out = []
    for r in rows("effects.csv"):
        out.append({"type": "reply", "task": r["task"], "passed": r["text_pass"] == "1"})
        out.append({"type": "outcome", "task": r["task"], "passed": r["effect_pass"] == "1"})
    return out


def team_trace() -> list[dict]:
    out = [{"type": "meta", "format": "trustlayer-trace", "version": 1}]
    for r in rows("team.csv"):
        t = r["task"]
        out.append({"type": "eval", "task": t, "agent": "planner", "passed": r["agent_evals_pass"] == "1"})
        fields = {"order": 1, "refunded": True} if r["handoff_complete"] == "1" else {"order": 1}
        out.append({"type": "handoff", "task": t, "from": "planner", "to": "payer", "fields": fields,
                    "required": ["order", "refunded"]})
        out.append({"type": "action", "task": t, "name": "lookup"})
        out += [{"type": "action", "task": t, "name": "pay", "final": True}] * int(r["actions"])
        out.append({"type": "baseline", "task": t, "passed": r["baseline_pass"] == "1"})
        out.append({"type": "outcome", "task": t, "passed": r["outcome_pass"] == "1"})
    return out


class InitTrace(unittest.TestCase):
    def test_example_prints_valid_trace_for_passk(self):
        with tempfile.TemporaryDirectory() as d, inside(d):
            code, out, err = run("init", "trace")
            self.assertEqual((code, err), (0, ""))
            self.assertEqual(list(Path(d).iterdir()), [])
            events = [json.loads(line) for line in out.splitlines()]
            self.assertEqual(events[0], {"type": "meta", "format": "trustlayer-trace", "version": 1})
            outcomes = [(e["task"], e["run"]) for e in events if e["type"] == "outcome"]
            self.assertEqual(outcomes, [(task, n) for task in ("T001", "T002") for n in range(1, 4)])
            self.assertTrue(any(e["type"] == "action" for e in events))
            path = Path("run.jsonl")
            path.write_text(out, encoding="utf-8")
            code, validation, err = run("trace", "validate", str(path))
            self.assertEqual((code, err), (0, ""))
            self.assertIn("valid trace, version 1", validation)
            code, result, err = run("passk", str(path), "--json")
            self.assertEqual((code, err), (0, ""))
            numbers = json.loads(result)
            self.assertEqual((numbers["tasks"], numbers["runs"], numbers["pass^3"]), (2, 6, 0.5))
            self.assertAlmostEqual(numbers["pass@1"], 5 / 6)


class SameAsCsv(unittest.TestCase):
    def check_same(self, argv_csv: list, argv_trace_fn, events: list, name: str):
        with tempfile.TemporaryDirectory() as d:
            path = write_trace(d, name, events)
            self.assertEqual(run(*argv_trace_fn(path)), run(*argv_csv))

    def test_passk(self):
        self.check_same(["passk", str(S / "runs.csv"), "--k", "5"], lambda p: ["passk", p, "--k", "5"],
                        passk_trace(), "runs.jsonl")

    def test_effects(self):
        self.check_same(["effects", str(S / "effects.csv")], lambda p: ["effects", p], effects_trace(), "e.jsonl")

    def test_team(self):
        self.check_same(["team", str(S / "team.csv")], lambda p: ["team", p], team_trace(), "team.ndjson")

    def test_team_gate_exit_code(self):
        with tempfile.TemporaryDirectory() as d:
            path = write_trace(d, "t.jsonl", team_trace())
            self.assertEqual(run("team", path, "--gate")[0], run("team", str(S / "team.csv"), "--gate")[0])


class Validate(unittest.TestCase):
    def test_valid_trace(self):
        with tempfile.TemporaryDirectory() as d:
            code, out, _ = run("trace", "validate", write_trace(d, "t.jsonl", team_trace() + [{"type": "span"}]))
        self.assertEqual(code, 0)
        self.assertIn("valid trace, version 1", out)
        self.assertIn("skipped, type not in version 1: span", out)
        self.assertIn("team      yes", out)

    def test_broken_lines_listed_by_number(self):
        events = [{"type": "outcome", "task": "a", "passed": True}, "not json",
                  {"type": "outcome", "task": "a", "passed": False},
                  {"type": "handoff", "task": "a", "fields": [], "required": []},
                  {"type": "reply", "task": "a", "passed": "maybe"}]
        with tempfile.TemporaryDirectory() as d:
            code, out, _ = run("trace", "validate", write_trace(d, "t.jsonl", events))
        self.assertEqual(code, 2)
        for n in ("line 2:", "line 3: a second outcome", "line 4:", "line 5:"):
            self.assertIn(n, out)
        self.assertNotIn("line 1:", out)

    def test_check_refuses_a_broken_trace(self):
        with tempfile.TemporaryDirectory() as d:
            code, _, err = run("passk", write_trace(d, "t.jsonl", ["{"]))
        self.assertEqual(code, 2)
        self.assertIn("trace validate", err)

    def test_csv_only_checks_say_so(self):
        with tempfile.TemporaryDirectory() as d:
            code, _, err = run("judge", write_trace(d, "t.jsonl", [{"type": "outcome", "task": "a", "passed": 1}]))
        self.assertEqual(code, 2)
        self.assertIn("reads a CSV file for now", err)

    def test_many_runs_name_rows_task_and_run(self):
        events = []
        for run_no in (1, 2):
            events += [{"type": "reply", "task": "a", "run": run_no, "passed": True},
                       {"type": "outcome", "task": "a", "run": run_no, "passed": run_no == 1}]
        from trustlayer_evals.trace import EFFECTS, rows_for
        with tempfile.TemporaryDirectory() as d:
            got = rows_for(write_trace(d, "t.jsonl", events), EFFECTS)
        self.assertEqual([r["task"] for r in got], ["a#1", "a#2"])
        self.assertEqual([r["effect_pass"] for r in got], ["1", "0"])


if __name__ == "__main__":
    unittest.main()
