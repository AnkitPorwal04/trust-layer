"""The Trust Layer, edition 22: My Agent Was Sure. It Was Wrong.

A seeded simulation. A support agent answers 1,000 questions and says how sure it
is, from 0 to 100, before anyone marks the answer. It is overconfident: it
shrinks its own doubt. The first 500 questions are practice, used to draw the
handover line. The other 500 are the test, never used to draw it.

The rates are mine, at the top of the file. Change them and rerun.
Standard library only.
Run:  python sure.py
"""
from __future__ import annotations

import csv
import json
import math
import random
import sys
from pathlib import Path

HERE = Path(__file__).parent
SEED = 22
N = 1000
KINDS = (("easy", 0.60, 0.98), ("medium", 0.25, 0.80), ("hard", 0.15, 0.50))   # share, real chance of being right
DOUBT_KEPT = 0.30            # the agent admits only 30% of its real doubt
WOBBLE = 0.02                # noise on what it says
BUCKETS = ((0, 85), (85, 90), (90, 95), (95, 101))
TARGET = 0.95                # answers sent without a person should be right this often
LINES = (0, 80, 85, 90, 95, 97)
SEEDS = range(101, 201)


def make(seed: int) -> list[dict]:
    rng = random.Random(seed)
    rows = []
    for i in range(1, N + 1):
        kind, _, p = rng.choices(KINDS, weights=[k[1] for k in KINDS])[0]
        said = 1 - (1 - p) * DOUBT_KEPT + rng.gauss(0, WOBBLE)
        rows.append({"id": f"Q{i:03}", "kind": kind, "said": round(100 * min(0.99, max(0.05, said))),
                     "right": rng.random() < p})
    return rows


def rate(rows: list[dict]) -> float:
    return sum(r["right"] for r in rows) / len(rows) if rows else 0.0


def chart(rows: list[dict]) -> list[dict]:
    """What it said against how often it was right, one row per bucket."""
    out = []
    for lo, hi in BUCKETS:
        b = [r for r in rows if lo <= r["said"] < hi]
        if b:
            out.append({"bucket": f"{lo} to {hi - 1}", "n": len(b), "said": sum(r["said"] for r in b) / len(b) / 100,
                        "right": rate(b)})
    return out


def pick_line(practice: list[dict]) -> int | None:
    """The lowest line where the answers above it reach the target, on practice only."""
    for line in LINES:
        above = [r for r in practice if r["said"] >= line]
        if above and rate(above) >= TARGET:
            return line
    return None


def at_line(rows: list[dict], line: int) -> dict:
    sent = [r for r in rows if r["said"] >= line]
    return {"line": line, "sent": len(sent), "wrong_sent": sum(not r["right"] for r in sent),
            "right": rate(sent), "handed_over": len(rows) - len(sent),
            "handed_over_but_right": sum(r["right"] for r in rows if r["said"] < line)}


def summarise(seed: int = SEED) -> dict:
    rows = make(seed)
    practice, test = rows[:N // 2], rows[N // 2:]
    line = pick_line(practice)
    return {"n": N, "said": sum(r["said"] for r in rows) / N / 100, "right": rate(rows),
            "wrong": sum(not r["right"] for r in rows),
            "wrong_and_sure": sum(not r["right"] and r["said"] >= 90 for r in rows),
            "chart": chart(rows), "line": line,
            "none": at_line(test, 0), "guess": at_line(test, 90), "drawn": at_line(test, line) if line is not None else None}


def many() -> dict:
    hit, sent, none, drawn, no_line = 0, 0, [], [], 0
    for s in SEEDS:
        r = summarise(s)
        if r["drawn"] is None:
            no_line += 1
            continue
        none.append(r["none"]["right"])
        drawn.append(r["drawn"]["right"])
        sent += r["drawn"]["sent"]
        hit += r["drawn"]["right"] >= TARGET
    return {"runs": len(SEEDS), "no_line": no_line, "hit_target": hit, "avg_none": math.fsum(none) / len(none),
            "avg_drawn": math.fsum(drawn) / len(drawn), "worst_drawn": min(drawn), "avg_sent": sent / len(drawn)}


def show(mode: str, s: dict) -> None:
    if mode == "ask":
        print(f"{s['n']} questions   it said {s['said']:.0%} sure on average   it was right {s['right']:.0%}")
        print(f"wrong answers: {s['wrong']}   of those, said 90 or more: {s['wrong_and_sure']}")
    if mode == "chart":
        for b in s["chart"]:
            print(f"said {b['bucket']:<9} {b['n']:>3} answers   said {b['said']:.0%}   right {b['right']:.0%}   "
                  f"gap {100 * (b['said'] - b['right']):+.0f} points")
    if mode == "line":
        print(f"line drawn on 500 practice questions: hand over below {s['line']}")
        for name, k in (("no line", "none"), ("guessed line", "guess"), ("drawn line", "drawn")):
            a = s[k]
            print(f"{name:<13} ({a['line']:>2})  sent {a['sent']:>3}   right {a['right']:.1%}   wrong sent {a['wrong_sent']:>2}   "
                  f"handed over {a['handed_over']:>3}, {a['handed_over_but_right']} of them were right")
        m = s["many"]
        print(f"on {m['runs']} other seeds: right {m['avg_none']:.1%} with no line, {m['avg_drawn']:.1%} with a drawn line "
              f"(worst {m['worst_drawn']:.1%})")
        print(f"reached {TARGET:.0%} on {m['hit_target']} of {m['runs']}   no line good enough on {m['no_line']}   "
              f"sent {m['avg_sent']:.0f} of 500 on average")


def main() -> int:
    s = {**summarise(), "many": many()}
    if "--show" in sys.argv:
        show(sys.argv[sys.argv.index("--show") + 1], s)
        return 0
    for mode in ("ask", "chart", "line"):
        show(mode, s)
        print()
    with open(HERE / "answers.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["id", "confidence", "passed"])
        w.writerows([r["id"], r["said"], int(r["right"])] for r in make(SEED))
    pub = HERE / "published.json"
    if "--publish" in sys.argv:
        pub.write_text(json.dumps(s, indent=1), encoding="utf-8")
    if "--check" in sys.argv:
        return 0 if json.loads(pub.read_text(encoding="utf-8")) == json.loads(json.dumps(s)) else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
