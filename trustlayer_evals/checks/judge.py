"""Check 2: the judge against a human (edition 17)."""
from __future__ import annotations

import random
from collections import Counter

from ..common import BadInput, numbered, read_rows


def agreement_stats(pairs: list[tuple[str, str]]) -> dict:
    n = len(pairs)
    human, judge = Counter(h for h, _ in pairs), Counter(j for _, j in pairs)
    p_o = sum(h == j for h, j in pairs) / n                                  # observed agreement
    p_e = sum(human[label] * judge[label] for label in human) / (n * n)      # agreement by luck alone
    return {"n": n, "agreement": p_o, "luck": p_e,
            "kappa": None if p_e == 1 else (p_o - p_e) / (1 - p_e),
            "table": Counter(pairs), "human": human, "judge": judge}


def judge_pairs(path: str) -> list[tuple[str, str]]:
    """(human, judge) for each row, in file order."""
    rows = read_rows(path, ("human", "judge"))
    pairs = [(r["human"].lower(), r["judge"].lower()) for r in rows]
    for (line, _), (h, j) in zip(numbered(rows), pairs):
        if not h or not j:
            raise BadInput(f"{path}, row {line}: human and judge both need a label")
    return pairs


def judge_numbers(path: str) -> dict:
    return agreement_stats(judge_pairs(path))


def kappa_interval(pairs: list[tuple[str, str]], n_boot: int = 2000, seed: int = 17) -> tuple[float, float] | None:
    """Edition 17 percentile bootstrap: draw whole labelled items with replacement, 95% interval.
    Draws where kappa is undefined are skipped. None when there are no items or no draw has a kappa."""
    if not pairs:
        return None
    rng = random.Random(seed)
    values = []
    for _ in range(n_boot):
        kappa = agreement_stats([rng.choice(pairs) for _ in pairs])["kappa"]
        if kappa is not None:
            values.append(kappa)
    if not values:
        return None
    values.sort()
    return values[int(0.025 * len(values))], values[max(0, int(0.975 * len(values)) - 1)]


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
    bounds = ""
    if getattr(args, "interval", False):
        ci = kappa_interval(judge_pairs(args.csv), seed=args.seed)
        bounds = "   95% interval unavailable" if ci is None else f"   95% interval {ci[0]:.2f} to {ci[1]:.2f}"
    print(f"agreement {r['agreement']:.1%}   luck alone {r['luck']:.1%}   kappa {r['kappa']:.2f}{bounds}")
    if len(r["judge"]) == 1:
        print(f"the judge gave one answer to everything: {next(iter(r['judge']))!r}")
    ok = r["kappa"] >= args.bar
    print(f"bar: kappa at least {args.bar:.2f}   verdict: {'TRUST THE JUDGE' if ok else 'DO NOT TRUST THE JUDGE YET'}")
    return 1 if args.gate and not ok else 0
