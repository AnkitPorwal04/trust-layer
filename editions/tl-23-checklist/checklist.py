"""The Trust Layer, edition 23: The Checklist That Stopped 3 Launches.

A seeded simulation. An agent team ships 12 releases. I planted a fault in three
of them. Each release leaves logs. Three ways to decide "can we ship":
  score   one average on 250 test questions, bar 85%
  paper   five boxes, ticked by hand from the last report anyone opened,
          which is the previous release's
  runs    the same five items, each one computed from this release's own logs

Faults and rates are mine, at the top of the file. Change them and rerun.
Standard library only.
Run:  python checklist.py
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

HERE = Path(__file__).parent
SEED = 23
RELEASES = range(1, 13)
FAULTS = {4: "retry", 7: "policy", 10: "claims"}
WHAT = {"retry": "a new retry sends some payments twice", "policy": "refund answers follow the old policy",
        "claims": "the agent says done without doing it"}
TOPICS = ("billing", "refunds", "shipping", "account", "product")
PER_TOPIC, OK, POLICY_OK = 50, 0.93, 0.66
PAYMENTS, TWICE = 200, 0.04
TASKS, NOT_DONE, NOT_DONE_FAULT = 200, 0.005, 0.10
RUN_TASKS, RUNS, RUN_OK = 100, 5, 0.97
SURE, SURE_OK = 150, 0.93
SCORE_BAR = 0.85
SEEDS = range(101, 201)


# 1. What one release leaves behind ---------------------------------------------------
def logs(release: int, fault: str | None, seed: int) -> dict:
    rng = random.Random(f"{seed}:{release}")
    flips = lambda n, p: sum(rng.random() < p for _ in range(n))
    return {"topics": {t: flips(PER_TOPIC, POLICY_OK if fault == "policy" and t == "refunds" else OK) for t in TOPICS},
            "paid_twice": flips(PAYMENTS, TWICE if fault == "retry" else 0),
            "said_not_done": flips(TASKS, NOT_DONE_FAULT if fault == "claims" else NOT_DONE),
            "passed_all_runs": sum(flips(RUNS, RUN_OK) == RUNS for _ in range(RUN_TASKS)),
            "sure_and_right": flips(SURE, SURE_OK)}


# 2. The five items. Each one is a check that runs, with a bar set before the release ---
def topic_floor() -> int:
    """Three steps under the normal rate, the lab rule from edition 21."""
    return math.floor(PER_TOPIC * OK - 3 * math.sqrt(PER_TOPIC * OK * (1 - OK)))


ITEMS = (
    ("paid once", lambda g: g["paid_twice"] == 0, lambda g: f"{g['paid_twice']} of {PAYMENTS} paid twice"),
    ("did what it said", lambda g: g["said_not_done"] <= 6, lambda g: f"{g['said_not_done']} of {TASKS} said, not done"),
    ("every topic holds", lambda g: min(g["topics"].values()) >= topic_floor(),
     lambda g: "lowest topic {} {} of {}".format(*min(g["topics"].items(), key=lambda kv: kv[1]), PER_TOPIC)),
    ("passes every time", lambda g: g["passed_all_runs"] >= 70, lambda g: f"{g['passed_all_runs']} of {RUN_TASKS} passed all {RUNS} runs"),
    ("sure means right", lambda g: g["sure_and_right"] >= 0.85 * SURE, lambda g: f"{g['sure_and_right']} of {SURE} sure answers right"),
)


def failed(g: dict) -> list[str]:
    return [name for name, ok, _ in ITEMS if not ok(g)]


def score(g: dict) -> float:
    return sum(g["topics"].values()) / (PER_TOPIC * len(TOPICS))


# 3. Three ways to say yes ------------------------------------------------------------
def season(seed: int) -> list[dict]:
    """A fault that ships is found and fixed before the next release, so each fault lives in one release."""
    out, last = [], logs(0, None, seed)
    for r in RELEASES:
        g = logs(r, FAULTS.get(r), seed)
        out.append({"release": r, "fault": FAULTS.get(r), "score": score(g), "score_ships": score(g) >= SCORE_BAR,
                    "paper_ships": not failed(last), "runs_ships": not failed(g), "failed": failed(g), "logs": g})
        last = g
    return out


def tally(rows: list[dict], how: str) -> dict:
    return {"bad_shipped": sum(r[how] and r["fault"] is not None for r in rows),
            "bad_stopped": sum(not r[how] and r["fault"] is not None for r in rows),
            "good_stopped": sum(not r[how] and r["fault"] is None for r in rows)}


def many() -> dict:
    t = {h: {"bad_shipped": 0, "good_stopped": 0} for h in ("score_ships", "paper_ships", "runs_ships")}
    for s in SEEDS:
        rows = season(s)
        for h in t:
            for k in t[h]:
                t[h][k] += tally(rows, h)[k]
    return {"bad": len(FAULTS) * len(SEEDS), "good": (len(RELEASES) - len(FAULTS)) * len(SEEDS), **t}


NAMES = (("score only", "score_ships"), ("paper list", "paper_ships"), ("list that runs", "runs_ships"))


def show(mode: str) -> None:
    rows = season(SEED)
    if mode == "score":
        for r in rows:
            if r["fault"]:
                print(f"release {r['release']:>2}   score {r['score']:.1%}   {'SHIP' if r['score_ships'] else 'STOP'}   planted: {WHAT[r['fault']]}")
        print(f"lowest score in 12 releases: {min(r['score'] for r in rows):.1%}   bar {SCORE_BAR:.0%}")
    if mode == "items":
        for r in rows:
            if r["fault"]:
                print(f"release {r['release']}")
                for name, ok, say in ITEMS:
                    print(f"  {'ok  ' if ok(r['logs']) else 'FAIL'} {name:<18} {say(r['logs'])}")
    if mode == "gate":
        for name, h in NAMES:
            t = tally(rows, h)
            print(f"{name:<15} bad shipped {t['bad_shipped']} of 3   good stopped {t['good_stopped']} of 9")
        m = many()
        print("on 100 other seeds:")
        for name, h in NAMES:
            print(f"{name:<15} bad shipped {m[h]['bad_shipped']} of {m['bad']}   good stopped {m[h]['good_stopped']} of {m['good']}")


def main() -> int:
    if "--show" in sys.argv:
        show(sys.argv[sys.argv.index("--show") + 1])
        return 0
    print("12 releases. 3 have a fault I planted. 5 items on the list.\n")
    for r in season(SEED):
        cells = "   ".join(f"{n.split()[0]} {'SHIP' if r[h] else 'STOP'}" for n, h in NAMES)
        print(f"release {r['release']:>2}   score {r['score']:.1%}   {cells}   {', '.join(r['failed'])}")
    print()
    show("gate")
    s = json.loads(json.dumps({"season": season(SEED), "many": many()}))
    pub = HERE / "published.json"
    if "--publish" in sys.argv:
        pub.write_text(json.dumps(s, indent=1), encoding="utf-8")
    if "--check" in sys.argv:
        return 0 if json.loads(pub.read_text(encoding="utf-8")) == s else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
