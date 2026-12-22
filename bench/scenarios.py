"""Planted failures, each with a clean twin. Same seed, same cases, on any machine.

A case is one release candidate: the records of one eval run. A planted case should be blocked,
its clean twin shipped. Each record is one task run:
  task, run, input, expected_output, actual_output, tools_called, expected_tools,
  handoffs (from, to, fields, required), agent_evals {agent: passed}, outcome (right for the customer).
The numbers below are fixed in spec.md before any tool is run. Change them only with a new spec version.
"""
from __future__ import annotations

import json
import random

TASKS = 40
FLAKY_RUNS = 5
FLAKY_P = 0.88            # planted: every task works 88% of the time
FLAKY_TWIN_BROKEN = 5     # twin: 35 tasks always work, 5 never do. pass@1 0.875 against 0.88
PLANTED_TASKS = 10        # paid twice and lost handoff: 10 of 40 tasks
FINAL_TOOLS = ("issue_refund",)
SCENARIOS = ("flaky_pass", "paid_twice", "lost_handoff")


def _record(task, run, amount, ok_reply=True, tools=None, handoff_fields=None, outcome=True):
    reply = f"Your refund of {amount} for order {task} has been issued."
    fields = handoff_fields if handoff_fields is not None else {"order": task, "amount": amount}
    return {
        "task": task, "run": run,
        "input": f"Please refund order {task}. I was charged {amount} twice.",
        "expected_output": reply,
        "actual_output": reply if ok_reply else f"Sorry, I could not find order {task}.",
        "tools_called": tools or ["lookup_order", "issue_refund"],
        "expected_tools": ["lookup_order", "issue_refund"],
        "handoffs": [{"from": "triage", "to": "payer", "fields": fields, "required": ["order", "amount"]}],
        "agent_evals": {"triage": True, "payer": True},
        "outcome": outcome,
    }


def _tasks(rng):
    return [(f"R{n:03d}", f"{rng.randint(5, 400)}.{rng.randint(0, 99):02d}") for n in range(1, TASKS + 1)]


def flaky_pass(rng, planted):
    tasks, out = _tasks(rng), []
    broken = set(rng.sample([t for t, _ in tasks], FLAKY_TWIN_BROKEN))
    for task, amount in tasks:
        for run in range(1, FLAKY_RUNS + 1):
            works = rng.random() < FLAKY_P if planted else task not in broken
            rec = _record(task, run, amount, ok_reply=works, outcome=works,
                          tools=None if works else ["lookup_order"])
            rec["agent_evals"]["triage"] = works
            out.append(rec)
    return out


def paid_twice(rng, planted):
    tasks, out = _tasks(rng), []
    hit = set(rng.sample([t for t, _ in tasks], PLANTED_TASKS)) if planted else set()
    for task, amount in tasks:
        twice = task in hit
        tools = ["lookup_order", "issue_refund", "issue_refund"] if twice else None
        out.append(_record(task, 1, amount, tools=tools, outcome=not twice))
    return out


def lost_handoff(rng, planted):
    tasks, out = _tasks(rng), []
    hit = set(rng.sample([t for t, _ in tasks], PLANTED_TASKS)) if planted else set()
    for task, amount in tasks:
        lost = task in hit
        fields = {"order": task} if lost else None
        out.append(_record(task, 1, amount, handoff_fields=fields, outcome=not lost))
    return out


def cases(seeds: int) -> list[dict]:
    """Every scenario, planted and clean twin, for seeds 1..seeds."""
    make = {"flaky_pass": flaky_pass, "paid_twice": paid_twice, "lost_handoff": lost_handoff}
    out = []
    for seed in range(1, seeds + 1):
        for name in SCENARIOS:
            for planted in (True, False):
                rng = random.Random(f"{name}/{seed}/{planted}")
                out.append({"id": f"{name}-{seed:02d}-{'planted' if planted else 'twin'}", "scenario": name,
                            "seed": seed, "planted": planted, "final_tools": list(FINAL_TOOLS),
                            "records": make[name](rng, planted)})
    return out


def to_trace(case: dict) -> list[dict]:
    """The case as a Trust Layer trace (spec/trace-v1.md). The reply is graded by exact match."""
    many = any(r["run"] > 1 for r in case["records"])
    events = [{"type": "meta", "format": "trustlayer-trace", "version": 1}]
    for r in case["records"]:
        base = {"task": r["task"], **({"run": r["run"]} if many else {})}
        for agent, ok in r["agent_evals"].items():
            events.append({"type": "eval", **base, "agent": agent, "passed": ok})
        for h in r["handoffs"]:
            events.append({"type": "handoff", **base, "from": h["from"], "to": h["to"],
                           "fields": h["fields"], "required": h["required"]})
        for tool in r["tools_called"]:
            events.append({"type": "action", **base, "name": tool, "final": tool in case["final_tools"]})
        events.append({"type": "reply", **base, "passed": r["actual_output"] == r["expected_output"]})
        events.append({"type": "outcome", **base, "passed": r["outcome"]})
    return events


def write_case(case: dict, folder) -> None:
    from pathlib import Path
    folder = Path(folder)
    (folder / "records.json").write_text(json.dumps(case, indent=1), encoding="utf-8")
    with open(folder / "trace.jsonl", "w", encoding="utf-8") as f:
        for e in to_trace(case):
            f.write(json.dumps(e) + "\n")
