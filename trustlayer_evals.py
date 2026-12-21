"""The Trust Layer: run the checks on your own agent's logs.

Six checks and a gate, one file, standard library only.

  python3 check.py passk   runs.csv      pass@1, pass@k and pass^k from repeat runs
  python3 check.py judge   labels.csv    does the judge agree with a human, beyond luck
  python3 check.py effects effects.csv   said it against did it
  python3 check.py team    team.csv      every agent passed, was the customer right
  python3 check.py drift   scores.csv    did one topic get worse while the average held
  python3 check.py calibrate answers.csv how sure it said against how often it was right
  python3 check.py gate    release.json  every check on your list, stop if one fails

Add --gate to exit with code 1 when the bar is missed, so CI can block a release.
The CSV formats are in the README and in samples/.
"""
from __future__ import annotations

import argparse
import contextlib
import csv
import io
import json
import random
import sys
from collections import Counter
from math import comb, sqrt
from pathlib import Path

YES = {"1", "true", "t", "yes", "y", "pass", "passed", "ok", "success"}
NO = {"0", "false", "f", "no", "n", "fail", "failed", "error", "failure"}


class BadInput(Exception):
    pass


# Reading the CSV ----------------------------------------------------------------
def read_rows(path: str, needed: tuple[str, ...], optional: tuple[str, ...] = ()) -> list[dict]:
    """Rows of the CSV with the needed columns, header matched without case.
    Optional columns are included when the file has them."""
    try:
        f = open(path, newline="", encoding="utf-8-sig")
    except OSError as err:
        raise BadInput(f"cannot open {path}: {err.strerror}") from None
    with f:
        reader = csv.DictReader(f)
        names = {(n or "").strip().lower(): n for n in (reader.fieldnames or [])}
        missing = [c for c in needed if c not in names]
        if missing:
            raise BadInput(f"{path} needs the columns {', '.join(needed)}. Missing: {', '.join(missing)}")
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="trustlayer-evals", description="Run The Trust Layer checks on your own agent's logs.")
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

    args = parser.parse_args(argv)
    if args.check == "passk" and args.k < 1:
        parser.error("--k must be 1 or more")
    try:
        return args.run(args)
    except BadInput as err:
        print(f"check.py: {err}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
