"""Check 5: a team of agents (edition 20)."""
from __future__ import annotations

from ..common import BadInput, as_bool, read_rows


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
