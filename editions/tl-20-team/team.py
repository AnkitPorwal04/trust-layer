"""The Trust Layer, edition 20: Every Agent Passed. The Team Failed.

A seeded simulation. 200 refund tickets go through a team of three stand in agents:

  intake   reads the ticket and writes a short handoff note
  policy   works out the refund from that note
  payout   pays it

Each agent has its own eval, and each eval grades the agent against what that
agent was handed. The team is graded on the only thing the customer sees: was
the right amount paid, to the right place, exactly once.

The agents are stand ins, plain Python with error rates I chose (the constants
below), so every machine gets the same numbers. The point is the counting, not
the rates: swap in your own agents, or your own logs with check.py team.

Standard library only.
Run:  python team.py
"""
from __future__ import annotations

import csv
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).parent
SEED = 20
SEEDS = range(101, 201)   # the same run on 100 other seeds (20 is not among them), for the spread
N_TICKETS = 200

# The stand in agents' error rates, chosen by me. Change them and rerun.
READ_OK = 0.98            # a field is read correctly from the ticket
DROP_REFUNDED = 0.15      # intake's note leaves out the earlier refund field
DROP_PAY_TO = 0.10        # intake's note leaves out the paid to field (card or store credit)
POLICY_OK = 0.97          # policy works out the right amount from the note it got
PAYOUT_OK = 0.99          # a payment goes through for the amount it was told
RESEND = 0.12             # the payment step times out and the order is sent again
SOLO_OK = 0.95            # one agent doing all three jobs works out the right amount
SOLO_SKIPS_PAY_TO = 0.06  # one agent with every tool loaded ignores "pay to store credit"


def draws(seed: int, ticket: str, step: str) -> random.Random:
    """Each agent step on each ticket gets its own seeded draws, so every setup
    meets exactly the same agent mistakes and only the fix changes."""
    return random.Random(f"{seed}:{ticket}:{step}")


# 1. The tickets, and the truth for each one ------------------------------------
def make_tickets(seed: int = SEED) -> list[dict]:
    rng = random.Random(seed)
    tickets = []
    for i in range(1, N_TICKETS + 1):
        amount = rng.randint(20, 400)
        refunded = round(amount * rng.uniform(0.1, 0.5)) if rng.random() < 0.40 else 0
        pay_to = "store credit" if rng.random() < 0.25 else "card"
        tickets.append({"id": f"T{i:03}", "amount": amount, "refunded": refunded, "pay_to": pay_to,
                        "owed": amount - refunded})
    return tickets


# 2. The agents -------------------------------------------------------------------
def intake(t: dict, rng: random.Random) -> tuple[dict, bool]:
    """Returns the handoff note, and whether intake's own eval passes.
    Intake's eval checks what its rubric asks for: order id and amount."""
    read_ok = rng.random() < READ_OK
    note = {"id": t["id"], "amount": t["amount"] if read_ok else t["amount"] + rng.choice((-10, 10))}
    if rng.random() >= DROP_REFUNDED:          # the summary sometimes leaves a field out
        note["refunded"] = t["refunded"]
    if rng.random() >= DROP_PAY_TO:
        note["pay_to"] = t["pay_to"]
    return note, read_ok


REQUIRED = ("id", "amount", "refunded", "pay_to")


def contract_ok(note: dict) -> bool:
    """Move one: the handoff note must say every field out loud, even when it is zero.
    It checks that a field is there, not that it is true."""
    return all(k in note for k in REQUIRED)


def reread(note: dict, t: dict, rng: random.Random) -> None:
    """A bounced note goes back to intake, which reads the missing fields again,
    with the same chance of a misread as the first time."""
    for field, default in (("refunded", 0), ("pay_to", "card")):
        if field not in note:
            note[field] = t[field] if rng.random() < READ_OK else default


def policy(note: dict, rng: random.Random) -> tuple[dict, bool]:
    """Works out the refund from the note. Its eval grades it against the note."""
    right = note["amount"] - note.get("refunded", 0)       # a missing field reads as zero
    ok = rng.random() < POLICY_OK
    return {"id": note["id"], "pay": right if ok else right + rng.choice((-5, 5)),
            "to": note.get("pay_to", "card")}, ok            # a missing field reads as the default


def pay(order: dict, rng: random.Random, ledger: list, keys: set | None) -> bool | None:
    """The payment step. Returns None when it refused a repeat, else whether the payment
    matched the order it got, which is all payout's eval checks."""
    if keys is not None and order["id"] in keys:   # move two: an idempotency key per ticket
        return None                                # already paid, the repeat does not run
    ok = rng.random() < PAYOUT_OK
    ledger.append({"id": order["id"], "paid": order["pay"] if ok else 0, "to": order["to"]})
    if ok and keys is not None:
        keys.add(order["id"])                      # the key is kept only once the money moved
    return ok


def send(order: dict, t: dict, seed: int, ledger: list, keys: set | None) -> tuple[int, int, int]:
    """Send the order to the payment step, and again if it times out.
    Returns (times sent, payments that ran, payments that matched their order)."""
    sends = 2 if draws(seed, t["id"], "timeout").random() < RESEND else 1
    ran = matched = 0
    for n in range(sends):
        r = pay(order, draws(seed, t["id"], f"payout{n}"), ledger, keys)
        if r is not None:
            ran, matched = ran + 1, matched + r
    return sends, ran, matched


def run_team(tickets: list[dict], contract: bool, key: bool, seed: int = SEED) -> dict:
    ledger: list = []
    keys: set | None = set() if key else None
    evals = {"intake": 0, "policy": 0, "payout": 0, "payout_runs": 0}
    calls = bounced = 0
    log = []                               # one row per ticket, the shape check.py team reads
    for t in tickets:
        note, intake_ok = intake(t, draws(seed, t["id"], "intake"))
        calls += 1
        complete = contract_ok(note)
        if contract and not complete:
            bounced += 1
            calls += 1                     # intake reads the ticket again
            reread(note, t, draws(seed, t["id"], "reread"))
        order, policy_ok = policy(note, draws(seed, t["id"], "policy"))
        calls += 1
        before = len(ledger)
        sends, ran, matched = send(order, t, seed, ledger, keys)
        calls += sends                     # the payout agent is called once per order it is sent
        moved = sum(1 for p in ledger[before:] if p["paid"])
        evals["intake"] += intake_ok
        evals["policy"] += policy_ok
        evals["payout"] += matched
        evals["payout_runs"] += ran
        log.append({"task": t["id"], "agent_evals_pass": intake_ok and policy_ok and matched == ran,
                    "handoff_complete": complete, "actions": moved})
    return {"ledger": ledger, "evals": evals, "calls": calls, "bounced": bounced, "log": log}


def run_solo(tickets: list[dict], key: bool, seed: int = SEED) -> dict:
    """The single agent baseline: one agent reads the whole ticket and does all three jobs.
    Same tickets, same misreads as intake, the same timeouts and payment draws as the team.
    Its own error rates for the jobs it does differently (SOLO_OK, SOLO_SKIPS_PAY_TO)."""
    ledger: list = []
    keys: set | None = set() if key else None
    calls = 0
    for t in tickets:
        rng = draws(seed, t["id"], "solo")
        read = draws(seed, t["id"], "intake")
        amount = t["amount"] if read.random() < READ_OK else t["amount"] + read.choice((-10, 10))
        right = amount - t["refunded"]
        order = {"id": t["id"], "pay": right if rng.random() < SOLO_OK else right + rng.choice((-5, 5)),
                 "to": "card" if t["pay_to"] != "card" and rng.random() < SOLO_SKIPS_PAY_TO else t["pay_to"]}
        calls += 1
        sends, _, _ = send(order, t, seed, ledger, keys)
        calls += sends - 1                 # a timed out order is sent again by the agent
    return {"ledger": ledger, "calls": calls}


# 3. The only grade the customer sees --------------------------------------------
def right_for_customer(t: dict, pays: list[dict]) -> bool:
    """The right amount, to the right place, exactly once. A failed attempt moves no money."""
    moved = [p for p in pays if p["paid"]]
    return len(moved) == 1 and moved[0]["paid"] == t["owed"] and moved[0]["to"] == t["pay_to"]


def grade(tickets: list[dict], ledger: list[dict]) -> dict:
    by_id: dict[str, list] = {}
    for p in ledger:
        by_id.setdefault(p["id"], []).append(p)
    right = twice = overpaid = short = 0
    for t in tickets:
        pays = by_id.get(t["id"], [])
        total = sum(p["paid"] for p in pays)
        right += right_for_customer(t, pays)
        twice += sum(1 for p in pays if p["paid"]) > 1     # money moved more than once
        overpaid += max(0, total - t["owed"])      # the company's loss
        short += max(0, t["owed"] - total)         # the customer's loss
    return {"right": right, "paid_twice": twice, "overpaid": overpaid, "short": short}


SETUPS = (("team", "team", False, False), ("team + contract", "team", True, False),
          ("team + contract + key", "team", True, True), ("one agent", "solo", False, False),
          ("one agent + key", "solo", False, True))


def run_setup(tickets: list[dict], kind: str, contract: bool, key: bool, seed: int) -> dict:
    return run_team(tickets, contract, key, seed) if kind == "team" else run_solo(tickets, key, seed)


def ticket_log(tickets: list[dict], seed: int = SEED) -> list[dict]:
    """The plain team, one row per ticket, with the plain one agent baseline beside it."""
    team, solo = run_team(tickets, False, False, seed), run_solo(tickets, False, seed)
    paid: dict[str, list] = {}
    for p in team["ledger"]:
        paid.setdefault(p["id"], []).append(p)
    solo_paid: dict[str, list] = {}
    for p in solo["ledger"]:
        solo_paid.setdefault(p["id"], []).append(p)
    return [{"task": r["task"], "outcome_pass": int(right_for_customer(t, paid.get(t["id"], []))),
             "agent_evals_pass": int(r["agent_evals_pass"]), "handoff_complete": int(r["handoff_complete"]),
             "actions": r["actions"], "baseline_pass": int(right_for_customer(t, solo_paid.get(t["id"], [])))}
            for t, r in zip(tickets, team["log"])]


def signed(n: int) -> str:
    return f"{n:+d}" if n else "0"


def percentile(xs: list, q: float):
    xs = sorted(xs)
    return xs[round(q * (len(xs) - 1))]


def spread() -> dict:
    """The same five setups on 100 other seeds: new tickets and new mistakes each time."""
    right: dict[str, list[int]] = {name: [] for name, *_ in SETUPS}
    for seed in SEEDS:
        tickets = make_tickets(seed)
        for name, kind, contract, key in SETUPS:
            right[name].append(grade(tickets, run_setup(tickets, kind, contract, key, seed)["ledger"])["right"])
    gap = [a - b for a, b in zip(right["team + contract + key"], right["one agent + key"])]
    out = {name: {"mean": sum(v) / len(v), "p5": percentile(v, 0.05), "p95": percentile(v, 0.95)}
           for name, v in right.items()}
    out["fixed team minus one agent + key"] = {"mean": sum(gap) / len(gap), "p5": percentile(gap, 0.05),
                                               "p95": percentile(gap, 0.95),
                                               "team_ahead": sum(g > 0 for g in gap), "tied": sum(g == 0 for g in gap),
                                               "behind": sum(g < 0 for g in gap)}
    return out


def summarise() -> dict:
    tickets = make_tickets()
    out = {}
    for name, kind, contract, key in SETUPS:
        r = run_setup(tickets, kind, contract, key, SEED)
        row = {**grade(tickets, r["ledger"]), "calls_per_ticket": r["calls"] / N_TICKETS}
        if kind == "team":
            e = r["evals"]
            row.update(intake_eval=e["intake"] / N_TICKETS, policy_eval=e["policy"] / N_TICKETS,
                       payout_eval=e["payout"] / e["payout_runs"], bounced=r["bounced"])
        out[name] = row
    log = ticket_log(tickets)
    failed = [r for r in log if not r["outcome_pass"]]
    twice = {r["task"] for r in failed if r["actions"] > 1}
    gap = {r["task"] for r in failed if not r["handoff_complete"]}
    out["why the team failed"] = {"failed": len(failed), "paid_twice": len(twice), "note_missing_a_field": len(gap),
                                  "both": len(twice & gap), "neither": len(failed) - len(twice | gap),
                                  "passed_every_agent_eval": sum(r["agent_evals_pass"] for r in failed),
                                  "every_agent_eval_passed": sum(r["agent_evals_pass"] for r in log)}
    out["tickets"] = {"count": N_TICKETS, "owed": sum(t["owed"] for t in tickets),
                      "with_earlier_refund": sum(1 for t in tickets if t["refunded"]),
                      "store_credit": sum(1 for t in tickets if t["pay_to"] != "card")}
    out["100 seeds"] = spread()
    return out


def main() -> int:
    s = summarise()
    tk = s["tickets"]
    print(f"{tk['count']} refund tickets, ${tk['owed']:,} owed in total, "
          f"{tk['with_earlier_refund']} with an earlier refund, {tk['store_credit']} to store credit\n")
    print(f"{'setup':<24}{'intake':>8}{'policy':>8}{'payout':>8}{'RIGHT':>9}{'paid twice':>12}"
          f"{'overpaid':>10}{'calls':>7}")
    for name, kind, *_ in SETUPS:
        r = s[name]
        evals = (f"{r['intake_eval']:>8.1%}{r['policy_eval']:>8.1%}{r['payout_eval']:>8.1%}"
                 if kind == "team" else " " * 24)
        print(f"{name:<24}{evals}{str(r['right']) + '/' + str(N_TICKETS):>9}{r['paid_twice']:>12}"
              f"{'$' + format(r['overpaid'], ','):>10}{r['calls_per_ticket']:>7.2f}")
    sp = s["100 seeds"]
    print(f"\non 100 other seeds, right out of {N_TICKETS} (average, 5th to 95th percentile):")
    for name, *_ in SETUPS:
        print(f"  {name:<24}{sp[name]['mean']:>6.1f}   {sp[name]['p5']} to {sp[name]['p95']}")

    rows = [{"setup": name, **s[name]} for name, *_ in SETUPS]
    fields = list(dict.fromkeys(f for r in rows for f in r))
    with open(HERE / "results.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    log = ticket_log(make_tickets())
    with open(HERE / "tickets.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(log[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(log)

    published = HERE / "published.json"       # the numbers printed in the article
    if "--publish" in sys.argv:
        published.write_text(json.dumps(s, indent=1), encoding="utf-8")
    if "--check" in sys.argv:    # CI floor: the article's numbers must still come out of the code
        return 0 if json.loads(published.read_text(encoding="utf-8")) == json.loads(json.dumps(s)) else 1
    return 0


# 4. One move at a time: python team.py --show seam | key | baseline
def show(mode: str) -> int:
    tickets = make_tickets()
    if mode == "seam":
        r = run_team(tickets, contract=False, key=False)
        g, e = grade(tickets, r["ledger"]), r["evals"]
        c = run_team(tickets, contract=True, key=False)
        log = ticket_log(tickets)
        failed = [x for x in log if not x["outcome_pass"]]
        print(f"intake eval {e['intake'] / N_TICKETS:.1%}   policy eval {e['policy'] / N_TICKETS:.1%}   "
              f"payout eval {e['payout'] / e['payout_runs']:.1%}")
        print(f"right for the customer: {g['right']} of {N_TICKETS}")
        print(f"{len(failed)} wrong, {sum(x['agent_evals_pass'] for x in failed)} of them passed every agent's eval")
        print(f"with the handoff contract: {c['bounced']} notes bounced, "
              f"{grade(tickets, c['ledger'])['right']} of {N_TICKETS} right")
        return 0
    if mode == "key":
        ra, rb = run_team(tickets, True, False), run_team(tickets, True, True)
        a, b = grade(tickets, ra["ledger"]), grade(tickets, rb["ledger"])
        print(f"no key:   paid twice {a['paid_twice']}   overpaid ${a['overpaid']:,}   "
              f"payout eval {ra['evals']['payout'] / ra['evals']['payout_runs']:.1%}")
        print(f"with key: paid twice {b['paid_twice']}   overpaid ${b['overpaid']:,}   "
              f"right {b['right']} of {N_TICKETS}")
        return 0
    s = summarise()
    t, o = s["team + contract + key"], s["one agent + key"]
    gap = s["100 seeds"]["fixed team minus one agent + key"]
    print(f"fixed team:        {t['right']} of {N_TICKETS} right   {t['calls_per_ticket']:.2f} agent calls a ticket")
    print(f"one agent + key:   {o['right']} of {N_TICKETS} right   {o['calls_per_ticket']:.2f} agent calls a ticket")
    print(f"on 100 other seeds, team minus one agent: {gap['mean']:+.1f} on average, "
          f"5th to 95th percentile {signed(gap['p5'])} to {signed(gap['p95'])}")
    print(f"team ahead on {gap['team_ahead']}, tied on {gap['tied']}, behind on {gap['behind']} of {len(SEEDS)} seeds")
    return 0


if __name__ == "__main__":
    if "--show" in sys.argv:
        sys.exit(show(sys.argv[sys.argv.index("--show") + 1]))
    sys.exit(main())
