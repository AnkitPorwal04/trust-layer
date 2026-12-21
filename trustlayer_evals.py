"""The Trust Layer: run the checks on your own agent's logs.

Six checks and a gate, one file, standard library only.

  python3 check.py passk   runs.csv      pass@1, pass@k and pass^k from repeat runs
  python3 check.py judge   labels.csv    does the judge agree with a human, beyond luck
  python3 check.py effects effects.csv   said it against did it
  python3 check.py team    team.csv      every agent passed, was the customer right
  python3 check.py drift   scores.csv    did one topic get worse while the average held
  python3 check.py calibrate answers.csv how sure it said against how often it was right
  python3 check.py gate    release.json  every check on your list, stop if one fails

  trustlayer-evals demo                  the team check on a built-in sample, no files needed
  trustlayer-evals init team             an example team.csv to fill in, for any check

Add --gate to exit with code 1 when the bar is missed, so CI can block a release.
Add --report result.html to also save the result as one page to share or print.
The CSV formats are in the README and in samples/.
"""
from __future__ import annotations

import argparse
import contextlib
import csv
import html
import io
import json
import random
import re
import sys
import tempfile
from collections import Counter
from datetime import datetime
from math import comb, sqrt
from pathlib import Path

__version__ = "0.4.0"

YES = {"1", "true", "t", "yes", "y", "pass", "passed", "ok", "success"}
NO = {"0", "false", "f", "no", "n", "fail", "failed", "error", "failure"}


class BadInput(Exception):
    pass


class MissingColumns(BadInput):
    """The file is missing, or lacks a column the check needs. The error also points to init."""


# Reading the CSV ----------------------------------------------------------------
def read_rows(path: str, needed: tuple[str, ...], optional: tuple[str, ...] = ()) -> list[dict]:
    """Rows of the CSV with the needed columns, header matched without case.
    Optional columns are included when the file has them."""
    try:
        f = open(path, newline="", encoding="utf-8-sig")
    except OSError as err:
        raise MissingColumns(f"cannot open {path}: {err.strerror}") from None
    with f:
        reader = csv.DictReader(f)
        names = {(n or "").strip().lower(): n for n in (reader.fieldnames or [])}
        missing = [c for c in needed if c not in names]
        if missing:
            raise MissingColumns(f"{path} needs the columns {', '.join(needed)}. Missing: {', '.join(missing)}")
        wanted = needed + tuple(c for c in optional if c in names)
        rows = [{c: (row[names[c]] or "").strip() for c in wanted} for row in reader]
    if not rows:
        raise BadInput(f"{path} has a header and no rows")
    return rows


def as_bool(value: str, path: str, line: int) -> bool:
    v = value.lower()
    if v in YES:
        return True
    if v in NO:
        return False
    raise BadInput(f"{path}, row {line}: cannot read {value!r} as pass or fail. Use 1 or 0.")


# Check 1: repeat runs (edition 19) ------------------------------------------------
def pass_at_k(n: int, c: int, k: int) -> float:
    """Chance that at least one of k runs works, from c passes in n runs (unbiased)."""
    return 1.0 if n - c < k else 1 - comb(n - c, k) / comb(n, k)


def pass_hat_k(n: int, c: int, k: int) -> float:
    """Chance that all k runs work, from c passes in n runs (unbiased)."""
    return comb(c, k) / comb(n, k)


def interval(counts: list[tuple[int, int]], k: int, n_boot: int = 1000, seed: int = 191) -> tuple[float, float]:
    """Bootstrap 95% interval for mean pass^k. Resample the tasks, and inside each task
    resample its runs. Basic (reflected) interval, clipped to 0 and 1."""
    rng = random.Random(seed)
    means = []
    for _ in range(n_boot):
        total = 0.0
        for _ in counts:
            n, c = counts[rng.randrange(len(counts))]
            c_star = sum(rng.random() < c / n for _ in range(n))
            total += pass_hat_k(n, c_star, k)
        means.append(total / len(counts))
    means.sort()
    point = sum(pass_hat_k(n, c, k) for n, c in counts) / len(counts)
    lo = 2 * point - means[int(0.975 * n_boot) - 1]
    hi = 2 * point - means[int(0.025 * n_boot)]
    return max(0.0, lo), min(1.0, hi)


def passk_summary(counts: list[tuple[int, int]], k: int) -> dict:
    def mean(f) -> float:
        return sum(f(n, c) for n, c in counts) / len(counts)

    return {
        "tasks": len(counts),
        "runs": sum(n for n, _ in counts),
        "pass@1": mean(lambda n, c: c / n),
        f"pass@{k}": mean(lambda n, c: pass_at_k(n, c, k)),
        f"pass^{k}": mean(lambda n, c: pass_hat_k(n, c, k)),
        "interval": interval(counts, k),
        "never_failed": sum(n == c for n, c in counts),
        "never_passed": sum(c == 0 for _, c in counts),
    }


def passk_numbers(path: str, k: int) -> dict:
    by_task: dict[str, list[bool]] = {}
    group_of: dict[str, str] = {}
    for line, row in enumerate(read_rows(path, ("task", "passed"), optional=("group",)), start=2):
        if not row["task"]:
            raise BadInput(f"{path}, row {line}: the task column is empty")
        by_task.setdefault(row["task"], []).append(as_bool(row["passed"], path, line))
        group = row.get("group", "")
        if group_of.setdefault(row["task"], group) != group:
            raise BadInput(f"{path}, row {line}: task {row['task']!r} is in two groups, "
                           f"{group_of[row['task']]!r} and {group!r}")
    short = [t for t, runs in by_task.items() if len(runs) < k]
    if short:
        raise BadInput(f"pass^{k} needs at least {k} runs of every task. "
                       f"{len(short)} task(s) have fewer, the first is {short[0]!r}.")
    result = passk_summary([(len(runs), sum(runs)) for runs in by_task.values()], k)
    names = list(dict.fromkeys(g for g in group_of.values() if g))
    if names:        # one summary per group, in the order the groups first appear
        result["groups"] = {g: passk_summary([(len(runs), sum(runs)) for t, runs in by_task.items()
                                              if group_of[t] == g], k) for g in names}
    return result


def cmd_passk(args) -> int:
    k = args.k
    r = passk_numbers(args.csv, k)
    lo, hi = r["interval"]
    ok = r[f"pass^{k}"] >= args.bar
    print(f"{r['tasks']} tasks, {r['runs']} runs")
    if "groups" in r:
        width = max(len("group"), *(len(g) for g in r["groups"])) + 2
        print(f"{'group':<{width}}{'tasks':>6}{'pass@1':>9}{f'pass@{k}':>9}{f'pass^{k}':>9}{'never failed':>15}")
        for g, x in r["groups"].items():
            print(f"{g:<{width}}{x['tasks']:>6}{x['pass@1']:>9.1%}{x[f'pass@{k}']:>9.1%}{x[f'pass^{k}']:>9.1%}"
                  f"{str(x['never_failed']) + ' of ' + str(x['tasks']):>15}")
        print("all groups together:")
    print(f"pass@1   {r['pass@1']:>6.1%}   one run works")
    if k > 1:
        print(f"pass@{k}   {r[f'pass@{k}']:>6.1%}   at least one of {k} runs works")
        print(f"pass^{k}   {r[f'pass^{k}']:>6.1%}   all {k} runs work   95% interval {lo:.0%} to {hi:.0%}")
    print(f"tasks that never failed: {r['never_failed']} of {r['tasks']}")
    print(f"tasks that never passed: {r['never_passed']} of {r['tasks']}")
    print(f"release bar: pass^{k} at least {args.bar:.0%}   verdict: {'SHIP' if ok else 'DO NOT SHIP'}")
    return 1 if args.gate and not ok else 0


# Check 2: the judge against a human (edition 17) ------------------------------------
def judge_numbers(path: str) -> dict:
    rows = read_rows(path, ("human", "judge"))
    pairs = [(r["human"].lower(), r["judge"].lower()) for r in rows]
    for line, (h, j) in enumerate(pairs, start=2):
        if not h or not j:
            raise BadInput(f"{path}, row {line}: human and judge both need a label")
    n = len(pairs)
    human, judge = Counter(h for h, _ in pairs), Counter(j for _, j in pairs)
    p_o = sum(h == j for h, j in pairs) / n                                  # observed agreement
    p_e = sum(human[label] * judge[label] for label in human) / (n * n)      # agreement by luck alone
    return {"n": n, "agreement": p_o, "luck": p_e,
            "kappa": None if p_e == 1 else (p_o - p_e) / (1 - p_e),
            "table": Counter(pairs), "human": human, "judge": judge}


def cmd_judge(args) -> int:
    r = judge_numbers(args.csv)
    labels = sorted(set(r["human"]) | set(r["judge"]))
    width = max(12, *(len(x) + 8 for x in labels))
    print(f"{r['n']} labelled items")
    print(" " * width + "".join(f"{'judge ' + x:>{width}}" for x in labels))
    for h in labels:
        print(f"{'human ' + h:<{width}}" + "".join(f"{r['table'][(h, j)]:>{width}}" for j in labels))
    if r["kappa"] is None:
        print("kappa is not defined: human and judge each used one label, the same one.")
        print("Add items the human marked the other way before trusting this judge.")
        return 1 if args.gate else 0
    print(f"agreement {r['agreement']:.1%}   luck alone {r['luck']:.1%}   kappa {r['kappa']:.2f}")
    if len(r["judge"]) == 1:
        print(f"the judge gave one answer to everything: {next(iter(r['judge']))!r}")
    ok = r["kappa"] >= args.bar
    print(f"bar: kappa at least {args.bar:.2f}   verdict: {'TRUST THE JUDGE' if ok else 'DO NOT TRUST THE JUDGE YET'}")
    return 1 if args.gate and not ok else 0


# Check 3: said it against did it (edition 18) ---------------------------------------
def effects_numbers(path: str) -> dict:
    rows = read_rows(path, ("task", "text_pass", "effect_pass"))
    said_not_done = []
    text = effect = 0
    for line, row in enumerate(rows, start=2):
        t, e = as_bool(row["text_pass"], path, line), as_bool(row["effect_pass"], path, line)
        text, effect = text + t, effect + e
        if t and not e:
            said_not_done.append(row["task"])
    return {"n": len(rows), "text": text, "effect": effect, "said_not_done": said_not_done}


def cmd_effects(args) -> int:
    r = effects_numbers(args.csv)
    gap = r["said_not_done"]
    shown = f"   ({', '.join(gap[:10])}{' ...' if len(gap) > 10 else ''})" if gap else ""
    print(f"{r['n']} tasks")
    print(f"reply looked right:     {r['text']} of {r['n']}   {r['text'] / r['n']:.0%}")
    print(f"effect was right:       {r['effect']} of {r['n']}   {r['effect'] / r['n']:.0%}")
    print(f"said it, did not do it: {len(gap)}{shown}")
    return 1 if args.gate and gap else 0


# Check 4: said it was sure against was right (edition 22) -------------------------------
def calibrate_numbers(path: str) -> dict:
    rows = read_rows(path, ("confidence", "passed"))
    items = []
    for line, row in enumerate(rows, start=2):
        try:
            c = float(row["confidence"].rstrip("%"))
        except ValueError:
            raise BadInput(f"{path}, row {line}: cannot read {row['confidence']!r} as a confidence from 0 to 100") from None
        if not 0 <= c <= 100:
            raise BadInput(f"{path}, row {line}: confidence must be from 0 to 100")
        items.append((c, as_bool(row["passed"], path, line)))
    if max(c for c, _ in items) <= 1:
        raise BadInput(f"{path}: every confidence is 1 or less. Use 0 to 100, not 0 to 1.")
    buckets = []
    for lo, hi in ((0, 50), (50, 70), (70, 80), (80, 85), (85, 90), (90, 95), (95, 101)):
        b = [(c, ok) for c, ok in items if lo <= c < hi]
        if b:
            buckets.append({"lo": lo, "hi": min(hi - 1, 100), "n": len(b), "said": sum(c for c, _ in b) / len(b),
                            "right": 100 * sum(ok for _, ok in b) / len(b)})
    return {"n": len(items), "said": sum(c for c, _ in items) / len(items),
            "right": 100 * sum(ok for _, ok in items) / len(items), "buckets": buckets}


MIN_BUCKET = 30   # fewer answers than this is too few to judge a bucket


def cmd_calibrate(args) -> int:
    r = calibrate_numbers(args.csv)
    print(f"{r['n']} answers   said {r['said']:.0f}% sure on average   right {r['right']:.0f}%")
    judged = []
    for b in r["buckets"]:
        note = "" if b["n"] >= MIN_BUCKET else "   too few to judge"
        if not note:
            judged.append(b["said"] - b["right"])
        print(f"said {b['lo']:>2} to {b['hi']:<3} {b['n']:>5} answers   right {b['right']:>3.0f}%   gap {b['said'] - b['right']:+.0f} points{note}")
    if not judged:
        print(f"no group has {MIN_BUCKET} answers yet. Collect more before trusting the number it says.")
        return 1 if args.gate else 0
    ok = max(judged) <= args.bar
    print(f"bar: no group oversure by more than {args.bar:.0f} points   verdict: {'TRUST THE NUMBER' if ok else 'DO NOT TRUST THE NUMBER YET'}")
    return 1 if args.gate and not ok else 0


# Check 5: a team of agents (edition 20) ---------------------------------------------------
def team_numbers(path: str) -> dict:
    rows = read_rows(path, ("task", "outcome_pass", "agent_evals_pass", "handoff_complete", "actions"), ("baseline_pass",))
    out = {"n": len(rows), "evals": 0, "right": 0, "hidden": 0, "twice": 0, "gap": 0, "both": 0, "neither": 0,
           "baseline": 0 if "baseline_pass" in rows[0] else None}
    for line, row in enumerate(rows, start=2):
        right, evals, complete = (as_bool(row[c], path, line) for c in ("outcome_pass", "agent_evals_pass", "handoff_complete"))
        try:
            twice = int(row["actions"]) > 1
        except ValueError:
            raise BadInput(f"{path}, row {line}: actions must be a whole number, got {row['actions']!r}") from None
        out["evals"], out["right"] = out["evals"] + evals, out["right"] + right
        if out["baseline"] is not None:
            out["baseline"] += as_bool(row["baseline_pass"], path, line)
        if not right:
            out["hidden"] += evals
            out["twice"] += twice
            out["gap"] += not complete
            out["both"] += twice and not complete
            out["neither"] += not twice and complete
    return out


def cmd_team(args) -> int:
    r = team_numbers(args.csv)
    n, wrong = r["n"], r["n"] - r["right"]
    print(f"{n} tasks")
    print(f"every agent eval passed:   {r['evals']} of {n}   {r['evals'] / n:.1%}")
    print(f"right for the customer:    {r['right']} of {n}   {r['right'] / n:.1%}")
    print(f"wrong, though every agent eval passed: {r['hidden']} of {wrong}")
    if wrong:
        print(f"what the {wrong} wrong tasks had (a task can have both):")
        for label, key in (("the action ran more than once", "twice"), ("a handoff note was missing a field", "gap"),
                           ("both", "both"), ("neither", "neither")):
            print(f"  {label:<36}{r[key]:>4}")
    if r["baseline"] is not None:
        diff = r["right"] - r["baseline"]
        print(f"baseline on the same tasks: {r['baseline']} of {n}   {r['baseline'] / n:.1%}   "
              f"team right minus baseline right: {f'{diff:+d}' if diff else '0'}")
    ok = r["right"] / n >= args.bar
    print(f"bar: right for the customer at least {args.bar:.0%}   verdict: {'SHIP' if ok else 'DO NOT SHIP'}")
    return 1 if args.gate and not ok else 0


# Check 6: is one topic getting worse (edition 21) -------------------------------------------
BASELINE_WEEKS = 3


def drift_flags(weeks: list[tuple[int, int, int]]) -> tuple[int, str] | None:
    """Lab control rules on (week, passed, total) rows. The normal range comes from the first
    BASELINE_WEEKS rows. Returns the first flagged week and its direction, or None."""
    passed, total = (sum(w[i] for w in weeks[:BASELINE_WEEKS]) for i in (1, 2))
    mean = min(max(passed / total, 0.5 / total), 1 - 0.5 / total)     # a perfect start still gets a little spread
    z = [(p / t - mean) / sqrt(mean * (1 - mean) / t) for _, p, t in weeks]
    for i in range(BASELINE_WEEKS, len(z)):
        for run, limit in ((1, 3), (2, 2), (4, 1)):
            last = z[max(0, i - run + 1):i + 1]
            if len(last) == run and (all(v > limit for v in last) or all(v < -limit for v in last)):
                return weeks[i][0], "up" if z[i] > 0 else "down"
    return None


def drift_numbers(path: str) -> dict:
    counts: dict[str, dict[int, list[int]]] = {}
    for line, row in enumerate(read_rows(path, ("week", "slice", "passed")), start=2):
        try:
            week = int(row["week"])
        except ValueError:
            raise BadInput(f"{path}, row {line}: week must be a whole number, got {row['week']!r}") from None
        cell = counts.setdefault(row["slice"], {}).setdefault(week, [0, 0])
        cell[0] += as_bool(row["passed"], path, line)
        cell[1] += 1
    slices = {}
    for name, by_week in counts.items():
        weeks = [(w, *by_week[w]) for w in sorted(by_week)]
        if len(weeks) <= BASELINE_WEEKS:
            raise BadInput(f"{path}: {name} has {len(weeks)} weeks. It needs at least {BASELINE_WEEKS + 1}")
        slices[name] = {"weeks": weeks, "flag": drift_flags(weeks)}
    return slices


def cmd_drift(args) -> int:
    slices = drift_numbers(args.csv)
    weeks = sorted({w for s in slices.values() for w, _, _ in s["weeks"]})
    width = max(10, *(len(n) + 2 for n in slices))
    print(f"{len(slices)} slices, weeks {weeks[0]} to {weeks[-1]}, normal range from the first {BASELINE_WEEKS} weeks")
    print(f"{'slice':<{width}}" + "".join(f"{w:>6}" for w in weeks) + "   first flag")
    for name, s in slices.items():
        rate = {w: p / t for w, p, t in s["weeks"]}
        flag = "week {} {}".format(*s["flag"]) if s["flag"] else "none"
        print(f"{name:<{width}}" + "".join(f"{rate[w]:>6.0%}" if w in rate else " " * 6 for w in weeks) + f"   {flag}")
    print("rules: 1-3s one week beyond 3 sd, 2-2s two weeks in a row beyond 2 sd, 4-1s four weeks in a row beyond 1 sd")
    worse = any(s["flag"] and s["flag"][1] == "down" for s in slices.values())
    print(f"verdict: {'A SLICE GOT WORSE' if worse else 'NO SLICE GOT WORSE'}")
    return 1 if args.gate and worse else 0


# Every check on one list (edition 23) -----------------------------------------------------
def cmd_gate(args) -> int:
    """The list is JSON: [{"item": "judge agrees", "run": ["judge", "labels.csv"]}, ...].
    An item that cannot run counts as failed. A missing log is never a pass."""
    try:
        items = json.loads(Path(args.list).read_text(encoding="utf-8"))
        pairs = [(i["item"], [str(x) for x in i["run"]]) for i in items]
    except (OSError, ValueError, KeyError, TypeError) as err:
        raise BadInput(f"cannot read the checklist {args.list}: {err}") from None
    if not pairs:
        raise BadInput(f"{args.list} has no items")
    stopped = []
    for item, run in pairs:
        if not run or run[0] == "gate":
            raise BadInput(f"{item}: run must name a check, and not gate itself")
        quiet = io.StringIO()
        try:
            with contextlib.redirect_stdout(quiet), contextlib.redirect_stderr(quiet):
                code = main([*run, "--gate"])
        except SystemExit:
            code = 2
        word = {0: "ok", 1: "FAIL"}.get(code, "DID NOT RUN")
        print(f"{word:<12} {item}")
        if code:
            stopped.append(item)
    print(f"{len(pairs) - len(stopped)} of {len(pairs)} ok   verdict: {'STOP THE LAUNCH' if stopped else 'CLEAR TO SHIP'}")
    return 1 if stopped else 0


# Getting started: the welcome, the demo and the example files --------------------------------
QUESTIONS = (
    ("passk", "Does the agent pass every time, or only once?"),
    ("judge", "Does the judge agree with a human, beyond luck?"),
    ("effects", "Did the agent do it, or only say it?"),
    ("team", "Every agent passed. Was the customer right?"),
    ("drift", "Did one topic get worse while the average held?"),
    ("calibrate", "When it says it is sure, is it right?"),
    ("gate", "Can we ship? Runs every check on your list."),
)


def welcome() -> str:
    lines = [f"trustlayer-evals {__version__}: checks for agent reliability, run on the logs you already have.", ""]
    lines += [f"  {name:<11}{question}" for name, question in QUESTIONS]
    lines += ["", "trustlayer-evals init <check> makes an example file. trustlayer-evals <check> --help shows the options.",
              "Start here: trustlayer-evals demo"]
    return "\n".join(lines)


# 40 made-up tasks for a team of agents, as (how many, outcome_pass, agent_evals_pass, handoff_complete, actions,
# baseline_pass). 11 are wrong for the customer and 8 of those passed every agent's own test.
DEMO_TEAM = ((25, 1, 1, 1, 1, 1), (2, 1, 1, 1, 1, 0), (2, 1, 0, 1, 1, 1), (3, 0, 1, 1, 2, 0), (3, 0, 1, 0, 1, 1),
             (2, 0, 1, 0, 2, 0), (1, 0, 0, 1, 1, 1), (2, 0, 0, 1, 1, 0))


def cmd_demo(args) -> int:
    rows = [r for count, *r in DEMO_TEAM for _ in range(count)]
    text = "task,outcome_pass,agent_evals_pass,handoff_complete,actions,baseline_pass\n" + \
        "".join(f"D{i:02d}," + ",".join(map(str, r)) + "\n" for i, r in enumerate(rows, start=1))
    print("Sample data built into the tool, not your agent: 40 made-up tasks handled by a team of agents.")
    print("This is the real team check, the same one that runs on your own log:")
    print()
    try:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "team.csv"
            path.write_text(text, encoding="utf-8")
            cmd_team(argparse.Namespace(csv=str(path), bar=0.90, gate=False))
    except (OSError, BadInput) as err:
        print(f"trustlayer-evals: the demo could not run here: {err}", file=sys.stderr)
    print()
    print("Every agent's own test can pass while the customer still gets the wrong result.")
    print("Next, make an example file in this folder and put your own log in it:")
    print("  trustlayer-evals init team")
    return 0


# check: (file, contents, [(column, what it means)], a note, the command to run next)
EXAMPLES = {
    "passk": ("passk.csv",
              "task,group,run,passed\nrefund-01,1 tool,1,1\nrefund-01,1 tool,2,1\nrefund-01,1 tool,3,1\n"
              "refund-02,2 tools,1,1\nrefund-02,2 tools,2,0\nrefund-02,2 tools,3,1\n"
              "refund-03,2 tools,1,0\nrefund-03,2 tools,2,1\nrefund-03,2 tools,3,0\n",
              [("task", "the name of the task. The same task has one row for every run"),
               ("group", "optional. A label to split the results by, for example how many tools the task needs"),
               ("run", "which run the row is. The check ignores it; it helps you read the file"),
               ("passed", "1 if that run worked, 0 if it did not")],
              "Every task needs at least 3 runs, or set a smaller --k.", "trustlayer-evals passk passk.csv"),
    "judge": ("judge.csv",
              "id,human,judge\nR01,good,good\nR02,good,good\nR03,bad,good\nR04,bad,bad\nR05,good,bad\nR06,bad,bad\n",
              [("id", "the item that was graded. The check ignores it; it helps you read the file"),
               ("human", "the label a person gave, for example good or bad"),
               ("judge", "the label your judge gave, using the same words as the human")],
              "Use at least 30 items before you trust the result.", "trustlayer-evals judge judge.csv"),
    "effects": ("effects.csv",
                "task,text_pass,effect_pass\nT01,1,1\nT02,1,0\nT03,0,0\nT04,1,1\n",
                [("task", "the name of the task"),
                 ("text_pass", "1 if the reply said the right thing"),
                 ("effect_pass", "1 if the system of record shows it happened, for example the refund was paid")],
                "", "trustlayer-evals effects effects.csv"),
    "team": ("team.csv",
             "task,outcome_pass,agent_evals_pass,handoff_complete,actions,baseline_pass\n"
             "T01,1,1,1,1,1\nT02,0,1,1,2,0\nT03,0,1,0,1,1\nT04,1,1,1,1,1\nT05,1,0,1,1,0\n",
             [("task", "the name of the task"),
              ("outcome_pass", "1 if the customer got the right result in the end"),
              ("agent_evals_pass", "1 if every agent's own test passed"),
              ("handoff_complete", "1 if every note passed between the agents had all its fields"),
              ("actions", "how many times the final action ran, for example how many refunds were sent"),
              ("baseline_pass", "optional. 1 if one agent alone, or your old system, got the same task right")],
             "", "trustlayer-evals team team.csv"),
    "drift": ("drift.csv",
              "week,slice,passed\n" + "".join(f"{w},{s},{p}\n" for w in (1, 2, 3, 4) for s, results in
                                             (("billing", (1, 1)), ("refunds", (1, 0) if w == 4 else (1, 1)))
                                             for p in results),
              [("week", "the week number: 1, 2, 3 and so on"),
               ("slice", "the topic the question belongs to, for example billing or refunds"),
               ("passed", "1 if the answer was right")],
              "The first 3 weeks set the normal range, so every topic needs at least 4 weeks.",
              "trustlayer-evals drift drift.csv"),
    "calibrate": ("calibrate.csv",
                  "confidence,passed\n99,1\n95,1\n90,0\n85,1\n70,0\n60,1\n",
                  [("confidence", "how sure the agent said it was, from 0 to 100"),
                   ("passed", "1 if it was right")],
                  "A group of answers needs 30 or more before it is judged.", "trustlayer-evals calibrate calibrate.csv"),
    "gate": ("release.json",
             '[\n  {"item": "passes every time",         "run": ["passk", "passk.csv", "--k", "3"]},\n'
             '  {"item": "judge agrees with a human", "run": ["judge", "judge.csv"]}\n]\n',
             [("item", "a line on your release checklist, in your own words"),
              ("run", "the check and its file, as you would type them after trustlayer-evals")],
             "It runs passk.csv and judge.csv: make them with trustlayer-evals init passk and init judge.",
             "trustlayer-evals gate release.json"),
}


def cmd_init(args) -> int:
    name, text, columns, note, nxt = EXAMPLES[args.example]
    try:
        with open(name, "x", encoding="utf-8", newline="") as f:     # "x" never replaces a file
            f.write(text)
    except FileExistsError:
        print(f"trustlayer-evals: {name} already exists in this folder, so nothing was written. "
              "Rename it, or run init in another folder.", file=sys.stderr)
        return 2
    except OSError as err:
        raise BadInput(f"cannot write {name}: {err.strerror}") from None
    print(f"made {name} with example rows. Replace them with your own.")
    print()
    print("what goes in it:")
    width = max(len(c) for c, _ in columns) + 3
    for column, meaning in columns:
        print(f"  {column:<{width}}{meaning}")
    if note:
        print()
        print(note)
    print()
    print("next:")
    print(f"  {nxt}")
    return 0


# Saving the result as one HTML page -----------------------------------------------------------------
GOOD = {"SHIP", "TRUST THE JUDGE", "TRUST THE NUMBER", "NO SLICE GOT WORSE", "CLEAR TO SHIP"}


def limit_used(args) -> str:
    return {"passk": lambda: f"pass^{args.k} at least {args.bar:.0%}",
            "judge": lambda: f"kappa at least {args.bar:.2f}",
            "effects": lambda: "no task says it is done when it is not",
            "team": lambda: f"right for the customer at least {args.bar:.0%}",
            "drift": lambda: f"control rules 1-3s, 2-2s and 4-1s against each topic's first {BASELINE_WEEKS} weeks",
            "calibrate": lambda: f"no group oversure by more than {args.bar:.0f} points",
            "gate": lambda: "every item on the list runs and passes"}[args.check]()


def verdict_of(check: str, output: str) -> tuple[str, bool | None]:
    """The verdict the check printed, and whether it met the bar. Checks with no verdict line give their last line."""
    found = re.findall(r"verdict: (.+?)\s*$", output, flags=re.M)
    if found:
        return found[-1], found[-1] in GOOD
    last = next((line.strip() for line in reversed(output.splitlines()) if line.strip()), "no output")
    if check == "effects":
        return last, bool(re.search(r"did not do it: 0\b", last))
    return last, None


def report_html(args, output: str, when: datetime) -> str:
    e = html.escape
    source = Path(args.list if args.check == "gate" else args.csv).name
    verdict, ok = verdict_of(args.check, output)
    state = {True: "ok", False: "bad", None: "plain"}[ok]
    facts = (("File", source), ("Date", when.strftime("%d %B %Y, %H:%M")), ("Tool", f"trustlayer-evals {__version__}"),
             ("Limit", limit_used(args)))
    rows = "".join(f"<div><dt>{e(k)}</dt><dd>{e(v)}</dd></div>" for k, v in facts)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(args.check)} check: {e(source)}</title>
<style>
  :root {{ --ink: #14213d; --soft: #5b6475; --line: #e3e6ec; --ok: #1b7f3b; --bad: #b42318; --mark: #fca311; }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; background: #f6f7f9; color: var(--ink); font: 16px/1.5 -apple-system, "Segoe UI", Roboto, Helvetica,
         Arial, sans-serif; }}
  main {{ max-width: 860px; margin: 0 auto; padding: 24px 16px 40px; }}
  .card {{ background: #fff; border: 1px solid var(--line); border-radius: 12px; padding: 22px 20px; }}
  .brand {{ margin: 0 0 4px; font-size: 13px; font-weight: 700; letter-spacing: .08em; text-transform: uppercase;
           color: var(--soft); border-left: 4px solid var(--mark); padding-left: 8px; }}
  h1 {{ margin: 0 0 16px; font-size: 26px; line-height: 1.2; }}
  dl {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 10px 20px; margin: 0 0 18px; }}
  dt {{ font-size: 12px; font-weight: 700; letter-spacing: .06em; text-transform: uppercase; color: var(--soft); }}
  dd {{ margin: 2px 0 0; overflow-wrap: anywhere; }}
  .verdict {{ margin: 0 0 18px; padding: 14px 16px; border-radius: 10px; font-weight: 700; font-size: 20px;
             border: 2px solid var(--ink); }}
  .verdict small {{ display: block; font-size: 12px; letter-spacing: .06em; text-transform: uppercase; }}
  .ok {{ border-color: var(--ok); color: var(--ok); }}
  .bad {{ border-color: var(--bad); color: var(--bad); }}
  pre {{ margin: 0; padding: 14px; background: #0f172a; color: #e8ecf3; border-radius: 10px; overflow-x: auto;
        font: 13px/1.5 ui-monospace, Menlo, Consolas, monospace; white-space: pre; }}
  footer {{ margin-top: 14px; font-size: 13px; color: var(--soft); }}
  @media (max-width: 480px) {{ h1 {{ font-size: 22px; }} pre {{ font-size: 11.5px; padding: 12px; }} }}
  @media print {{
    @page {{ margin: 12mm; }}
    body {{ background: #fff; font-size: 11pt; }}
    main {{ padding: 0; max-width: none; }}
    .card {{ border: 0; padding: 0; }}
    pre {{ background: #fff; color: #000; border: 1px solid #999; font-size: 8.5pt; white-space: pre-wrap; }}
  }}
</style>
</head>
<body>
<main>
<div class="card">
<p class="brand">The Trust Layer</p>
<h1>The {e(args.check)} check</h1>
<dl>{rows}</dl>
<p class="verdict {state}"><small>Verdict</small>{e(verdict)}</p>
<pre>{e(output.rstrip())}</pre>
<footer>Counted only from the file above, on the machine that ran it. Nothing was sent anywhere.</footer>
</div>
</main>
</body>
</html>
"""


class Tee(io.TextIOBase):
    """Writes to the screen as usual and keeps a copy for the report."""
    def __init__(self, *streams):
        self.streams = streams

    def write(self, text: str) -> int:
        for s in self.streams:
            s.write(text)
        return len(text)

    def flush(self) -> None:
        for s in self.streams:
            s.flush()


def run_with_report(args) -> int:
    copy = io.StringIO()
    with contextlib.redirect_stdout(Tee(sys.stdout, copy)):
        code = args.run(args)
    try:
        Path(args.report).write_text(report_html(args, copy.getvalue(), datetime.now()), encoding="utf-8")
    except OSError as err:
        raise BadInput(f"cannot write the report {args.report}: {err.strerror}") from None
    print(f"trustlayer-evals: report saved to {args.report}", file=sys.stderr)
    return code


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    if not argv:
        print(welcome())
        return 0
    parser = argparse.ArgumentParser(prog="trustlayer-evals", description="Run The Trust Layer checks on your own agent's logs.")
    parser.add_argument("--version", action="version", version=f"trustlayer-evals {__version__}")
    sub = parser.add_subparsers(dest="check", required=True)

    p = sub.add_parser("passk", help="pass@1, pass@k and pass^k. CSV columns: task, passed (one row per run), optional group")
    p.add_argument("csv")
    p.add_argument("--k", type=int, default=3, help="runs that must all pass (default 3)")
    p.add_argument("--bar", type=float, default=0.70, help="pass^k a release must reach (default 0.70)")
    p.set_defaults(run=cmd_passk)

    p = sub.add_parser("judge", help="agreement and Cohen's kappa. CSV columns: human, judge")
    p.add_argument("csv")
    p.add_argument("--bar", type=float, default=0.70, help="kappa the judge must reach (default 0.70)")
    p.set_defaults(run=cmd_judge)

    p = sub.add_parser("effects", help="said it against did it. CSV columns: task, text_pass, effect_pass")
    p.add_argument("csv")
    p.set_defaults(run=cmd_effects)

    p = sub.add_parser("team", help="agents passed against customer right. CSV columns: task, outcome_pass, "
                                    "agent_evals_pass, handoff_complete, actions, optional baseline_pass")
    p.add_argument("csv")
    p.add_argument("--bar", type=float, default=0.90, help="share right for the customer (default 0.90)")
    p.set_defaults(run=cmd_team)

    p = sub.add_parser("drift", help="lab control rules per topic. CSV columns: week, slice, passed")
    p.add_argument("csv")
    p.set_defaults(run=cmd_drift)

    p = sub.add_parser("calibrate", help="how sure it said against how often it was right. CSV columns: confidence (0 to 100), passed")
    p.add_argument("csv")
    p.add_argument("--bar", type=float, default=10, help="points a group may be oversure (default 10)")
    p.set_defaults(run=cmd_calibrate)

    p = sub.add_parser("gate", help="run every check on a JSON list. Always exits 1 when one fails or cannot run")
    p.add_argument("list")
    p.set_defaults(run=cmd_gate)

    for s in sub.choices.values():
        s.add_argument("--gate", action="store_true", help="exit with code 1 when the bar is missed")
        s.add_argument("--report", metavar="FILE.html", help="also save the result as one HTML page")

    p = sub.add_parser("demo", help="the team check on a sample built into the tool. Needs no files")
    p.set_defaults(run=cmd_demo)

    p = sub.add_parser("init", help="write an example file for a check, to fill in with your own log")
    p.add_argument("example", metavar="check", choices=list(EXAMPLES), help=", ".join(EXAMPLES))
    p.set_defaults(run=cmd_init)

    args = parser.parse_args(argv)
    if args.check == "passk" and args.k < 1:
        parser.error("--k must be 1 or more")
    try:
        return run_with_report(args) if getattr(args, "report", None) else args.run(args)
    except MissingColumns as err:
        print(f"trustlayer-evals: {err}", file=sys.stderr)
        print(f"trustlayer-evals: to see a file with the right columns, run: trustlayer-evals init {args.check}",
              file=sys.stderr)
        return 2
    except BadInput as err:
        print(f"trustlayer-evals: {err}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
