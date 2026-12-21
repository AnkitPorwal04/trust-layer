"""The Trust Layer, edition 21: My Agent Got Worse. My Score Did Not.

A seeded simulation. A support agent answers 250 test questions, 50 in each of
five topics, once a week for 10 weeks. In week 4 a refund policy changes
upstream and the agent keeps giving the old answer: three more refund questions
break every week. In the same week a prompt tweak makes product answers better.

Two ways to watch it:
  the living eval set   the team deletes any question that failed two weeks
                        in a row ("must be a bad label") and reports one average
  the control set       the same 250 questions every week, never edited,
                        scored per topic, with lab style control rules

The error rates are mine, at the top of the file. Change them and rerun.
Standard library only.
Run:  python drift.py
"""
from __future__ import annotations

import csv
import json
import math
import random
import sys
from pathlib import Path

HERE = Path(__file__).parent
SEED = 21
WEEKS = range(1, 11)
TOPICS = ("billing", "refunds", "shipping", "account", "product")
PER_TOPIC = 50
BASE = {"billing": 0.92, "refunds": 0.94, "shipping": 0.90, "account": 0.91, "product": 0.86}
CHANGE_WEEK = 4              # the refund policy changes upstream, and the prompt tweak ships
BREAK_PER_WEEK = 3           # refund questions that start getting the old policy each week
BROKEN_OK = 0.10             # a broken question still passes now and then, by luck
PRODUCT_AFTER = 0.95         # product accuracy after the prompt tweak
BASELINE_WEEKS = 3           # weeks used to set the normal range, like a lab's first runs
DASHBOARD_ALERT = 0.85       # the alert line on the team's dashboard


def draws(*parts) -> random.Random:
    """Each question in each week gets its own seeded draw, so both ways of
    watching see exactly the same answers."""
    return random.Random(":".join(str(p) for p in (SEED, *parts)))


# 1. The questions, and when each refund question breaks -----------------------------
def make_questions() -> list[dict]:
    qs = [{"id": f"{t[:3].upper()}{i:02}", "topic": t, "breaks": None} for t in TOPICS for i in range(1, PER_TOPIC + 1)]
    refunds = [q for q in qs if q["topic"] == "refunds"]
    order = draws("order").sample(refunds, len(refunds))
    for n, q in enumerate(order):
        week = CHANGE_WEEK + n // BREAK_PER_WEEK
        q["breaks"] = week if week in WEEKS else None
    return qs


def chance(q: dict, week: int) -> float:
    if q["breaks"] is not None and week >= q["breaks"]:
        return BROKEN_OK
    if q["topic"] == "product" and week >= CHANGE_WEEK:
        return PRODUCT_AFTER
    return BASE[q["topic"]]


def run_weeks(qs: list[dict]) -> dict[int, dict[str, bool]]:
    """Every question, every week: did the agent's answer pass."""
    return {w: {q["id"]: draws(q["id"], w).random() < chance(q, w) for q in qs} for w in WEEKS}


# 2. The living eval set: delete what failed two weeks in a row ------------------------
def living(qs: list[dict], results: dict) -> list[dict]:
    kept = {q["id"] for q in qs}
    out = []
    topic = {q["id"]: q["topic"] for q in qs}
    for w in WEEKS:
        score = sum(results[w][i] for i in kept) / len(kept)
        gone = [topic[q["id"]] for q in qs if q["id"] not in kept]
        out.append({"week": w, "questions": len(kept), "score": score,
                    "deleted_refunds": gone.count("refunds"), "deleted_other": len(gone) - gone.count("refunds")})
        if w > 1:
            kept = {i for i in kept if results[w][i] or results[w - 1][i]}
    return out


# 3. The control set: same questions, per topic, with control rules ---------------------
def per_topic(qs: list[dict], results: dict) -> dict[str, list[float]]:
    return {t: [sum(results[w][q["id"]] for q in qs if q["topic"] == t) / PER_TOPIC for w in WEEKS] for t in TOPICS}


def rules(scores: list[float]) -> dict:
    """Lab quality control rules on one topic's weekly score. The normal range comes from
    the first BASELINE_WEEKS weeks: their mean, and the spread you would expect from
    PER_TOPIC questions at that rate. Returns the first week each rule fires, or None."""
    passed = sum(round(s * PER_TOPIC) for s in scores[:BASELINE_WEEKS])   # whole counts, same on every Python
    mean = passed / (BASELINE_WEEKS * PER_TOPIC)
    sd = math.sqrt(mean * (1 - mean) / PER_TOPIC)
    z = [(s - mean) / sd for s in scores]
    fired: dict[str, int | None] = {"1-3s": None, "2-2s": None, "4-1s": None}
    for i in range(BASELINE_WEEKS, len(z)):
        week = i + 1
        if fired["1-3s"] is None and abs(z[i]) > 3:
            fired["1-3s"] = week
        if fired["2-2s"] is None and all(v > 2 for v in z[i - 1:i + 1]) or \
                fired["2-2s"] is None and all(v < -2 for v in z[i - 1:i + 1]):
            fired["2-2s"] = week
        if fired["4-1s"] is None and i >= 3 and (all(v > 1 for v in z[i - 3:i + 1]) or all(v < -1 for v in z[i - 3:i + 1])):
            fired["4-1s"] = week
    first = [w for w in fired.values() if w is not None]
    return {"mean": mean, "sd": sd, "z": z, "fired": fired, "first": min(first) if first else None,
            "direction": ("down" if z[min(first) - 1] < 0 else "up") if first else None}


def summarise() -> dict:
    qs = make_questions()
    res = run_weeks(qs)
    live = living(qs, res)
    topics = per_topic(qs, res)
    frozen = [sum(res[w].values()) / len(qs) for w in WEEKS]
    flags = {t: rules(topics[t]) for t in TOPICS}
    dash = next((r["week"] for r in live if r["score"] < DASHBOARD_ALERT), None)
    return {"living": live, "frozen_average": frozen, "topics": topics,
            "flags": {t: {"first": f["first"], "direction": f["direction"], "fired": f["fired"]} for t, f in flags.items()},
            "dashboard_alert_week": dash,
            "refunds_broken_by_week_10": sum(1 for q in qs if q["breaks"] is not None)}


def main() -> int:
    s = summarise()
    print(f"250 questions, 50 a topic, 10 weeks. The refund policy changes in week {CHANGE_WEEK}.\n")
    print(f"{'week':<6}{'living set':>12}{'questions':>11}{'frozen avg':>12}" + "".join(f"{t:>10}" for t in TOPICS))
    for i, w in enumerate(WEEKS):
        r = s["living"][i]
        print(f"{w:<6}{r['score']:>12.1%}{r['questions']:>11}{s['frozen_average'][i]:>12.1%}"
              + "".join(f"{s['topics'][t][i]:>10.0%}" for t in TOPICS))
    print(f"\ndashboard alert below {DASHBOARD_ALERT:.0%} on the living set: "
          f"{'week ' + str(s['dashboard_alert_week']) if s['dashboard_alert_week'] else 'never'}")
    for t in TOPICS:
        f = s["flags"][t]
        print(f"control rules, {t:<9}" + (f"first flag week {f['first']} ({f['direction']})" if f["first"] else "no flag"))

    rows = [{"week": w, "living_score": s["living"][i]["score"], "living_questions": s["living"][i]["questions"],
             "frozen_average": s["frozen_average"][i], **{t: s["topics"][t][i] for t in TOPICS}} for i, w in enumerate(WEEKS)]
    with open(HERE / "results.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    qs = make_questions()
    res = run_weeks(qs)
    with open(HERE / "scores.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["week", "slice", "item", "passed"])
        for wk in WEEKS:
            for q in qs:
                w.writerow([wk, q["topic"], q["id"], int(res[wk][q["id"]])])

    published = HERE / "published.json"
    if "--publish" in sys.argv:
        published.write_text(json.dumps(s, indent=1), encoding="utf-8")
    if "--check" in sys.argv:    # CI floor: the article's numbers must still come out of the code
        return 0 if json.loads(published.read_text(encoding="utf-8")) == json.loads(json.dumps(s)) else 1
    return 0


# 4. One move at a time: python drift.py --show freeze | slice | rules
def show(mode: str) -> int:
    s = summarise()
    if mode == "freeze":
        for i in (0, 3, 6, 9):
            r = s["living"][i]
            print(f"week {r['week']:>2}   living set {r['score']:.0%} on {r['questions']} questions   "
                  f"frozen set {s['frozen_average'][i]:.0%} on 250")
        return 0
    if mode == "slice":
        for t in TOPICS:
            v = s["topics"][t]
            move = "down" if v[-1] < v[0] else "up"
            print(f"{t:<9} week 1 {v[0]:.0%}   week 10 {v[-1]:.0%}   {move} {abs(v[-1] - v[0]) * 100:.0f} points")
        return 0
    for t in TOPICS:
        f = s["flags"][t]
        fired = ", ".join(f"{k} week {v}" for k, v in f["fired"].items() if v) or "none"
        print(f"{t:<9} {fired}")
    last = s["living"][-1]
    print(f"living set by week 10: {last['deleted_refunds']} refund questions deleted, {last['deleted_other']} others")
    d = s["dashboard_alert_week"]
    print(f"dashboard alert at {DASHBOARD_ALERT:.0%}: {'week ' + str(d) if d else 'never fired'}")
    return 0


if __name__ == "__main__":
    if "--show" in sys.argv:
        sys.exit(show(sys.argv[sys.argv.index("--show") + 1]))
    sys.exit(main())
