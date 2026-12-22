"""Getting started: the welcome, the demo and the example files."""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

from ._version import __version__
from .checks.team import cmd_team
from .common import BadInput


QUESTIONS = (
    ("passk", "Does the agent pass every time, or only once?"),
    ("judge", "Does the judge agree with a human, beyond luck?"),
    ("effects", "Did the agent do it, or only say it?"),
    ("team", "Every agent passed. Was the customer right?"),
    ("drift", "Did one topic get worse while the average held?"),
    ("calibrate", "When it says it is sure, is it right?"),
    ("gate", "Can we ship? Runs every check on your list."),
)


def welcome() -> str:
    lines = [f"trustlayer-evals {__version__}: checks for agent reliability, run on the logs you already have.", ""]
    lines += [f"  {name:<11}{question}" for name, question in QUESTIONS]
    lines += ["", "trustlayer-evals init <check> makes an example file. trustlayer-evals <check> --help shows the options.",
              "Start here: trustlayer-evals demo"]
    return "\n".join(lines)


# 40 made-up tasks for a team of agents, as (how many, outcome_pass, agent_evals_pass, handoff_complete, actions,
# baseline_pass). 11 are wrong for the customer and 8 of those passed every agent's own test.
DEMO_TEAM = ((25, 1, 1, 1, 1, 1), (2, 1, 1, 1, 1, 0), (2, 1, 0, 1, 1, 1), (3, 0, 1, 1, 2, 0), (3, 0, 1, 0, 1, 1),
             (2, 0, 1, 0, 2, 0), (1, 0, 0, 1, 1, 1), (2, 0, 0, 1, 1, 0))


def cmd_demo(args) -> int:
    rows = [r for count, *r in DEMO_TEAM for _ in range(count)]
    text = "task,outcome_pass,agent_evals_pass,handoff_complete,actions,baseline_pass\n" + \
        "".join(f"D{i:02d}," + ",".join(map(str, r)) + "\n" for i, r in enumerate(rows, start=1))
    print("Sample data built into the tool, not your agent: 40 made-up tasks handled by a team of agents.")
    print("This is the real team check, the same one that runs on your own log:")
    print()
    try:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "team.csv"
            path.write_text(text, encoding="utf-8")
            cmd_team(argparse.Namespace(csv=str(path), bar=0.90, gate=False))
    except (OSError, BadInput) as err:
        print(f"trustlayer-evals: the demo could not run here: {err}", file=sys.stderr)
    print()
    print("Every agent's own test can pass while the customer still gets the wrong result.")
    print("Next, make an example file in this folder and put your own log in it:")
    print("  trustlayer-evals init team")
    return 0


# check: (file, contents, [(column, what it means)], a note, the command to run next)
EXAMPLES = {
    "passk": ("passk.csv",
              "task,group,run,passed\nrefund-01,1 tool,1,1\nrefund-01,1 tool,2,1\nrefund-01,1 tool,3,1\n"
              "refund-02,2 tools,1,1\nrefund-02,2 tools,2,0\nrefund-02,2 tools,3,1\n"
              "refund-03,2 tools,1,0\nrefund-03,2 tools,2,1\nrefund-03,2 tools,3,0\n",
              [("task", "the name of the task. The same task has one row for every run"),
               ("group", "optional. A label to split the results by, for example how many tools the task needs"),
               ("run", "which run the row is. The check ignores it; it helps you read the file"),
               ("passed", "1 if that run worked, 0 if it did not")],
              "Every task needs at least 3 runs, or set a smaller --k.", "trustlayer-evals passk passk.csv"),
    "judge": ("judge.csv",
              "id,human,judge\nR01,good,good\nR02,good,good\nR03,bad,good\nR04,bad,bad\nR05,good,bad\nR06,bad,bad\n",
              [("id", "the item that was graded. The check ignores it; it helps you read the file"),
               ("human", "the label a person gave, for example good or bad"),
               ("judge", "the label your judge gave, using the same words as the human")],
              "Use at least 30 items before you trust the result.", "trustlayer-evals judge judge.csv"),
    "effects": ("effects.csv",
                "task,text_pass,effect_pass\nT01,1,1\nT02,1,0\nT03,0,0\nT04,1,1\n",
                [("task", "the name of the task"),
                 ("text_pass", "1 if the reply said the right thing"),
                 ("effect_pass", "1 if the system of record shows it happened, for example the refund was paid")],
                "", "trustlayer-evals effects effects.csv"),
    "team": ("team.csv",
             "task,outcome_pass,agent_evals_pass,handoff_complete,actions,baseline_pass\n"
             "T01,1,1,1,1,1\nT02,0,1,1,2,0\nT03,0,1,0,1,1\nT04,1,1,1,1,1\nT05,1,0,1,1,0\n",
             [("task", "the name of the task"),
              ("outcome_pass", "1 if the customer got the right result in the end"),
              ("agent_evals_pass", "1 if every agent's own test passed"),
              ("handoff_complete", "1 if every note passed between the agents had all its fields"),
              ("actions", "how many times the final action ran, for example how many refunds were sent"),
              ("baseline_pass", "optional. 1 if one agent alone, or your old system, got the same task right")],
             "", "trustlayer-evals team team.csv"),
    "drift": ("drift.csv",
              "week,slice,passed\n" + "".join(f"{w},{s},{p}\n" for w in (1, 2, 3, 4) for s, results in
                                             (("billing", (1, 1)), ("refunds", (1, 0) if w == 4 else (1, 1)))
                                             for p in results),
              [("week", "the week number: 1, 2, 3 and so on"),
               ("slice", "the topic the question belongs to, for example billing or refunds"),
               ("passed", "1 if the answer was right")],
              "The first 3 weeks set the normal range, so every topic needs at least 4 weeks.",
              "trustlayer-evals drift drift.csv"),
    "calibrate": ("calibrate.csv",
                  "confidence,passed\n99,1\n95,1\n90,0\n85,1\n70,0\n60,1\n",
                  [("confidence", "how sure the agent said it was, from 0 to 100"),
                   ("passed", "1 if it was right")],
                  "A group of answers needs 30 or more before it is judged.", "trustlayer-evals calibrate calibrate.csv"),
    "gate": ("release.json",
             '[\n  {"item": "passes every time",         "run": ["passk", "passk.csv", "--k", "3"]},\n'
             '  {"item": "judge agrees with a human", "run": ["judge", "judge.csv"]}\n]\n',
             [("item", "a line on your release checklist, in your own words"),
              ("run", "the check and its file, as you would type them after trustlayer-evals")],
             "It runs passk.csv and judge.csv: make them with trustlayer-evals init passk and init judge.",
             "trustlayer-evals gate release.json"),
}


def print_trace_example() -> None:
    """Print only trace JSONL, ready to redirect to a file."""
    print(json.dumps({"type": "meta", "format": "trustlayer-trace", "version": 1}))
    for task, results in (("T001", (True, True, True)), ("T002", (True, False, True))):
        for run, passed in enumerate(results, start=1):
            attempt = {"task": task, "run": run}
            print(json.dumps({"type": "action", **attempt, "name": "check_order", "final": True}))
            print(json.dumps({"type": "outcome", **attempt, "passed": passed}))


def cmd_init(args) -> int:
    if args.example == "trace":
        print_trace_example()
        return 0
    name, text, columns, note, nxt = EXAMPLES[args.example]
    try:
        with open(name, "x", encoding="utf-8", newline="") as f:     # "x" never replaces a file
            f.write(text)
    except FileExistsError:
        print(f"trustlayer-evals: {name} already exists in this folder, so nothing was written. "
              "Rename it, or run init in another folder.", file=sys.stderr)
        return 2
    except OSError as err:
        raise BadInput(f"cannot write {name}: {err.strerror}") from None
    print(f"made {name} with example rows. Replace them with your own.")
    print()
    print("what goes in it:")
    width = max(len(c) for c, _ in columns) + 3
    for column, meaning in columns:
        print(f"  {column:<{width}}{meaning}")
    if note:
        print()
        print(note)
    print()
    print("next:")
    print(f"  {nxt}")
    return 0
