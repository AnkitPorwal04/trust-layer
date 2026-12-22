"""The samples come from the editions, so check.py must print the editions' numbers.
Run from the repo root:  python3 -m unittest discover -s tests
"""
from __future__ import annotations

import contextlib
import io
import json
import os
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
            p.write_text(json.dumps([{"item": "judge", "run": good}, {"item": "gone", "run": ["effects", "nope.csv"]}]),
                         encoding="utf-8")
            code, out, _ = run("gate", str(p))
            self.assertEqual(code, 1)
            self.assertIn("DID NOT RUN  gone", out)


@contextlib.contextmanager
def inside(folder: str):
    """Run in another folder, the way a user runs init in their own project."""
    here = os.getcwd()
    os.chdir(folder)
    try:
        yield
    finally:
        os.chdir(here)


class Start(unittest.TestCase):
    def test_welcome_and_version(self):
        code, out, _ = run()
        self.assertEqual(code, 0)
        self.assertTrue(out.rstrip().endswith("Start here: trustlayer-evals demo"))
        for name, _ in check.QUESTIONS:
            self.assertIn(f"  {name} ", out)
        with self.assertRaises(SystemExit) as stop, contextlib.redirect_stdout(io.StringIO()) as out:
            check.main(["--version"])
        self.assertEqual(stop.exception.code, 0)
        self.assertEqual(out.getvalue().strip(), f"trustlayer-evals {check.__version__}")

    def test_one_version_everywhere(self):
        self.assertIn(f'version = "{check.__version__}"', (ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        self.assertIn(f'VERSION = "{check.__version__}"', (ROOT / "telemetry.py").read_text(encoding="utf-8"))
        self.assertIn(f"\nversion: {check.__version__}\n", (ROOT / "CITATION.cff").read_text(encoding="utf-8"))
        self.assertIn(f"anupsahoo/trust-layer@v{check.__version__}", (ROOT / "README.md").read_text(encoding="utf-8"))

    def test_demo_runs_anywhere(self):
        with tempfile.TemporaryDirectory() as d, inside(d):
            code, out, err = run("demo")
            self.assertEqual(os.listdir(d), [])
        lines = out.strip().split("\n")
        self.assertEqual((code, err), (0, ""))
        self.assertIn("not your agent", lines[0])
        self.assertEqual(lines[-1].strip(), "trustlayer-evals init team")
        self.assertIn("40 tasks", out)
        self.assertIn("wrong, though every agent eval passed: 8 of 11", out)
        self.assertIn("verdict: DO NOT SHIP", out)


class Init(unittest.TestCase):
    def test_every_example_is_read_by_its_check(self):
        with tempfile.TemporaryDirectory() as d, inside(d):
            for name, (file, *_, nxt) in check.EXAMPLES.items():
                code, out, _ = run("init", name)
                self.assertEqual(code, 0, name)
                self.assertTrue(Path(file).exists())
                self.assertIn(nxt, out)
            for name, (file, *_) in check.EXAMPLES.items():
                if name != "gate":
                    self.assertEqual(run(name, file)[0], 0, name)
            code, out, _ = run("gate", "release.json")
            self.assertEqual(code, 1)          # the tiny examples miss the bar, but both items run
            self.assertNotIn("DID NOT RUN", out)

    def test_never_overwrites(self):
        with tempfile.TemporaryDirectory() as d, inside(d):
            Path("team.csv").write_text("mine\n", encoding="utf-8")
            code, _, err = run("init", "team")
            self.assertEqual(code, 2)
            self.assertIn("already exists", err)
            self.assertEqual(Path("team.csv").read_text(encoding="utf-8"), "mine\n")

    def test_errors_name_the_tool_and_point_to_init(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "team.csv"
            p.write_text("task,passed\nA,1\n", encoding="utf-8")
            code, _, err = run("team", str(p))
            self.assertEqual(code, 2)
            self.assertTrue(all(line.startswith("trustlayer-evals: ") for line in err.strip().split("\n")))
            self.assertNotIn("check.py:", err)
            self.assertIn("trustlayer-evals init team", err)


class Report(unittest.TestCase):
    def test_report_keeps_output_and_exit_code(self):
        with tempfile.TemporaryDirectory() as d:
            page = Path(d) / "team.html"
            plain = run("team", str(S / "team.csv"), "--gate")
            code, out, err = run("team", str(S / "team.csv"), "--gate", "--report", str(page))
            self.assertEqual((code, out), plain[:2])
            self.assertIn("report saved", err)
            text = page.read_text(encoding="utf-8")
        for part in ("The team check", "team.csv", check.__version__, "right for the customer at least 90%",
                     'class="verdict bad"', "DO NOT SHIP", "187 of 200"):
            self.assertIn(part, text)
        self.assertNotIn(str(S), text)                    # the file name, not its folder
        self.assertNotRegex(text, r"(src|href)=|<script|@import|url\(")

    def test_every_check_and_gate_write_a_page(self):
        cases = {"passk": "runs.csv", "judge": "labels_rubric_judge.csv", "effects": "effects.csv",
                 "drift": "scores.csv", "calibrate": "answers.csv"}
        with tempfile.TemporaryDirectory() as d:
            for name, file in cases.items():
                page = Path(d) / f"{name}.html"
                self.assertEqual(run(name, str(S / file), "--report", str(page))[0], 0)
                self.assertIn(f"The {name} check", page.read_text(encoding="utf-8"))
            listing = Path(d) / "list.json"
            listing.write_text(json.dumps([{"item": "judge", "run": ["judge", str(S / "labels_rubric_judge.csv")]}]),
                               encoding="utf-8")
            self.assertEqual(run("gate", str(listing), "--report", str(Path(d) / "gate.html"))[0], 0)
            self.assertIn('class="verdict ok"', (Path(d) / "gate.html").read_text(encoding="utf-8"))

    def test_text_is_escaped(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x&y.csv"
            p.write_text("id,human,judge\n1,<i>good</i>,<i>good</i>\n2,bad,bad\n", encoding="utf-8")
            page = Path(d) / "r.html"
            run("judge", str(p), "--report", str(page))
            text = page.read_text(encoding="utf-8")
        self.assertNotIn("<i>", text)
        self.assertIn("&lt;i&gt;", text)
        self.assertIn("x&amp;y.csv", text)


def flat_jsonl(csv_path: Path, out: Path) -> str:
    """The CSV as flat JSON Lines: pass and fail as true and false, other whole numbers as numbers."""
    import csv

    def value(k: str, v: str):
        if k.endswith(("pass", "passed", "complete")):
            return v == "1"
        return int(v) if v.isdigit() else v
    with open(csv_path, newline="", encoding="utf-8") as f, open(out, "w", encoding="utf-8") as w:
        for row in csv.DictReader(f):
            typed = {k: value(k, v) for k, v in row.items()}
            w.write(json.dumps(typed) + "\n")
    return str(out)


class JSONLines(unittest.TestCase):
    CASES = [("passk", "runs.csv"), ("judge", "labels_tone_judge.csv"), ("effects", "effects.csv"),
             ("team", "team.csv"), ("drift", "scores.csv"), ("calibrate", "answers.csv")]

    def test_every_check_prints_the_same_from_flat_rows(self):
        with tempfile.TemporaryDirectory() as d:
            for name, sample in self.CASES:
                with self.subTest(check=name):
                    path = flat_jsonl(S / sample, Path(d) / "rows.jsonl")
                    want = run(name, str(S / sample))
                    got = run(name, path)
                    self.assertEqual(got[0], want[0])
                    self.assertEqual(got[1].replace(path, "F"), want[1].replace(str(S / sample), "F"))

    def test_passk_sample(self):
        r = check.passk_numbers(str(S / "runs.jsonl"), 3)
        self.assertEqual((r["tasks"], r["runs"]), (2, 6))
        self.assertAlmostEqual(r["pass^3"], 0.5)

    def test_keys_without_case_extra_keys_and_null(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "effects.ndjson"
            p.write_text('{"Task":"A","Text_Pass":true,"Effect_Pass":false,"extra":[1]}\n\n'
                         '{"task":"B","text_pass":"1","effect_pass":1,"note":null}\n', encoding="utf-8")
            self.assertEqual(check.effects_numbers(str(p))["said_not_done"], ["A"])
            self.assertEqual(run("effects", str(p), "--gate")[0], 1)

    def test_a_trace_is_still_read_as_a_trace(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "t.jsonl"
            p.write_text('{"type": "meta", "format": "trustlayer-trace", "version": 1}\n'
                         '{"type": "outcome", "task": "a", "passed": true}\n', encoding="utf-8")
            self.assertEqual(check.passk_numbers(str(p), 1)["runs"], 1)
            self.assertIn("not a trace", run("judge", str(p))[2])

    def test_bad_lines_give_the_line_number(self):
        cases = [('{"task":"A","passed":1}\n{"task":', "line 2: not valid JSON"),
                 ('{"task":"A","passed":1}\n\n[]', "line 3: each line must be one JSON object"),
                 ('{"task":"A","passed":[1]}', "line 1: passed must be text"),
                 ('{"task":"A"}', "Missing: passed"),
                 ('{"task":"A","passed":true}\n\n{"task":"A","passed":"maybe"}', "row 3: cannot read")]
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bad.jsonl"
            for content, expected in cases:
                with self.subTest(content=content):
                    p.write_text(content, encoding="utf-8")
                    code, _, err = run("passk", str(p))
                    self.assertEqual(code, 2)
                    self.assertIn(expected, err)


class JsonOutput(unittest.TestCase):
    def json_run(self, *argv: str) -> dict:
        code, out, err = run(*argv, "--json")
        self.assertEqual(err, "")
        self.assertEqual(code, run(*argv)[0])            # the same exit code as the text
        data = json.loads(out)
        self.assertEqual(out, json.dumps(data, sort_keys=True) + "\n")
        return data

    def test_passk_json(self):
        path = str(S / "runs.csv")
        data = self.json_run("passk", path)
        expected = check.passk_numbers(path, 3)
        expected["interval"] = list(expected["interval"])
        for key in ("tasks", "runs", "pass@1", "pass@3", "pass^3", "interval", "never_failed", "never_passed"):
            self.assertEqual(data[key], expected[key])
        self.assertEqual(data["groups"]["5 tools"]["tasks"], 50)
        self.assertEqual((data["check"], data["k"], data["bar"]), ("passk", 3, 0.7))
        self.assertFalse(data["ok"])
        self.assertEqual(data["verdict"], "DO NOT SHIP")

    def test_judge_json(self):
        path = str(S / "labels_rubric_judge.csv")
        data = self.json_run("judge", path)
        expected = check.judge_numbers(path)
        for key in ("n", "agreement", "luck", "kappa", "human", "judge"):
            self.assertEqual(data[key], expected[key])
        for h, row in data["table"].items():
            for j, count in row.items():
                self.assertEqual(count, expected["table"][(h, j)])
        self.assertEqual(sum(sum(row.values()) for row in data["table"].values()), expected["n"])
        self.assertTrue(data["ok"])
        self.assertEqual(data["verdict"], "TRUST THE JUDGE")

    def test_effects_json(self):
        path = str(S / "effects.csv")
        data = self.json_run("effects", path)
        for key, value in check.effects_numbers(path).items():
            self.assertEqual(data[key], value)
        self.assertEqual((data["text_rate"], data["effect_rate"], data["said_not_done_count"]), (1.0, 0.25, 9))
        self.assertFalse(data["ok"])

    def test_team_json(self):
        data = self.json_run("team", str(S / "team.csv"))
        self.assertEqual((data["n"], data["evals"], data["right"], data["hidden"]), (200, 187, 150, 38))
        self.assertEqual((data["right_rate"], data["bar"], data["ok"], data["verdict"]), (0.75, 0.9, False, "DO NOT SHIP"))

    def test_drift_json(self):
        data = self.json_run("drift", str(S / "scores.csv"))
        flags = {name: s["flag"] for name, s in data["slices"].items() if s["flag"]}
        self.assertEqual(flags, {"refunds": {"week": 4, "direction": "down"}, "product": {"week": 9, "direction": "up"}})
        self.assertEqual(set(data["slices"]["account"]["weeks"][0]), {"week", "passed", "total"})
        self.assertFalse(data["ok"])
        self.assertEqual(data["verdict"], "A SLICE GOT WORSE")

    def test_calibrate_json(self):
        data = self.json_run("calibrate", str(S / "answers.csv"))
        self.assertEqual((data["n"], data["min_bucket"], len(data["buckets"])), (1000, 30, 4))
        self.assertAlmostEqual(data["right"], 86.1)
        self.assertEqual(data["verdict"], "DO NOT TRUST THE NUMBER YET")

    def test_gate_json(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "list.json"
            good = ["judge", str(S / "labels_rubric_judge.csv")]
            p.write_text(json.dumps([{"item": "judge", "run": good}, {"item": "gone", "run": ["effects", "nope.csv"]}]),
                         encoding="utf-8")
            data = self.json_run("gate", str(p))
        self.assertEqual([(i["item"], i["result"], i["code"]) for i in data["items"]],
                         [("judge", "ok", 0), ("gone", "DID NOT RUN", 2)])
        self.assertEqual((data["passed"], data["total"], data["ok"], data["verdict"]), (1, 2, False, "STOP THE LAUNCH"))

    def test_json_preserves_gate_exit_codes(self):
        cases = [
            ("passk", "runs.csv", "--gate"),
            ("passk", "runs.csv", "--gate", "--bar", "0.5"),
            ("judge", "labels_tone_judge.csv", "--gate"),
            ("judge", "labels_rubric_judge.csv", "--gate"),
            ("effects", "effects.csv", "--gate"),
            ("team", "team.csv", "--gate"),
            ("team", "team.csv", "--gate", "--bar", "0.7"),
            ("drift", "scores.csv", "--gate"),
            ("calibrate", "answers.csv", "--gate"),
            ("calibrate", "answers.csv", "--gate", "--bar", "50"),
            ("gate", "release.json"),
        ]
        for name, sample, *flags in cases:
            with self.subTest(check=name, sample=sample, flags=flags), inside(str(ROOT)):
                data = self.json_run(name, str(S / sample), *flags)
                self.assertEqual(data["ok"], run(name, str(S / sample), *flags)[0] == 0)

    def test_undefined_kappa_is_null(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "labels.csv"
            p.write_text("human,judge\ngood,good\n", encoding="utf-8")
            data = self.json_run("judge", str(p), "--gate")
        self.assertIsNone(data["kappa"])
        self.assertIsNone(data["verdict"])
        self.assertFalse(data["ok"])

    def test_json_invalid_input(self):
        code, out, err = run("judge", "no_such_file.csv", "--json")
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("cannot open", err)

    def test_json_with_report_keeps_the_text_page(self):
        with tempfile.TemporaryDirectory() as d:
            page = Path(d) / "team.html"
            code, out, err = run("team", str(S / "team.csv"), "--json", "--report", str(page))
            self.assertEqual((code, json.loads(out)["right"]), (0, 150))
            self.assertIn("report saved", err)
            self.assertIn("187 of 200", page.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
