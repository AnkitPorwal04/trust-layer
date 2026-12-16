"""The Trust Layer: run the checks on your own agent's logs.

Three checks, one file, standard library only.

  python3 check.py passk   runs.csv      pass@1, pass@k and pass^k from repeat runs
  python3 check.py judge   labels.csv    does the judge agree with a human, beyond luck
  python3 check.py effects effects.csv   said it against did it

Add --gate to exit with code 1 when the bar is missed, so CI can block a release.
The CSV formats are in the README and in samples/.
"""
from __future__ import annotations

import argparse
import csv
import random
import sys
from collections import Counter
from math import comb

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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="check.py", description="Run The Trust Layer checks on your own agent's logs.")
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
