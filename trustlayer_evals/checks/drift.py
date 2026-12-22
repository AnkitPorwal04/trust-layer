"""Check 6: is one topic getting worse (edition 21)."""
from __future__ import annotations

from math import sqrt

from ..common import BadInput, as_bool, numbered, read_rows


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
    for line, row in numbered(read_rows(path, ("week", "slice", "passed"))):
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
