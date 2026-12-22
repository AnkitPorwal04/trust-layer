"""Check 4: said it was sure against was right (edition 22)."""
from __future__ import annotations

from ..common import BadInput, as_bool, numbered, read_rows


def calibrate_numbers(path: str) -> dict:
    rows = read_rows(path, ("confidence", "passed"))
    items = []
    for line, row in numbered(rows):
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
        print(f"said {b['lo']:>2} to {b['hi']:<3} {b['n']:>5} answers   right {b['right']:>3.0f}%   "
              f"gap {b['said'] - b['right']:+.0f} points{note}")
    if not judged:
        print(f"no group has {MIN_BUCKET} answers yet. Collect more before trusting the number it says.")
        return 1 if args.gate else 0
    ok = max(judged) <= args.bar
    print(f"bar: no group oversure by more than {args.bar:.0f} points   "
          f"verdict: {'TRUST THE NUMBER' if ok else 'DO NOT TRUST THE NUMBER YET'}")
    return 1 if args.gate and not ok else 0
