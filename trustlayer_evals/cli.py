"""The trustlayer-evals command: one subcommand per check, plus gate, demo and init."""
from __future__ import annotations

import argparse
import sys

from ._version import __version__
from .adapters import cmd_adapt
from .checks.calibrate import cmd_calibrate
from .checks.drift import cmd_drift
from .checks.effects import cmd_effects
from .checks.judge import cmd_judge
from .checks.passk import cmd_passk
from .checks.team import cmd_team
from .common import BadInput, MissingColumns
from .gate import cmd_gate
from .report import run_with_json, run_with_report
from .start import EXAMPLES, cmd_demo, cmd_init, welcome
from .trace import cmd_trace


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    if not argv:
        print(welcome())
        return 0
    parser = argparse.ArgumentParser(prog="trustlayer-evals", description="Run The Trust Layer checks on your own agent's logs.")
    parser.add_argument("--version", action="version", version=f"trustlayer-evals {__version__}")
    sub = parser.add_subparsers(dest="check", required=True)

    p = sub.add_parser("passk", help="pass@1, pass@k and pass^k. CSV columns: task, passed (one row per run), optional group")
    p.add_argument("csv")
    p.add_argument("--k", type=int, default=3, help="runs that must all pass (default 3)")
    p.add_argument("--bar", type=float, default=0.70, help="pass^k a release must reach (default 0.70)")
    p.set_defaults(run=cmd_passk)

    p = sub.add_parser("judge", help="agreement and Cohen's kappa. CSV columns: human, judge")
    p.add_argument("csv")
    p.add_argument("--bar", type=float, default=0.70, help="kappa the judge must reach (default 0.70)")
    p.add_argument("--interval", action="store_true", help="also print a seeded 95%% bootstrap interval for kappa")
    p.add_argument("--seed", type=int, default=17, help="seed for --interval (default 17, as in edition 17)")
    p.set_defaults(run=cmd_judge)

    p = sub.add_parser("effects", help="said it against did it. CSV columns: task, text_pass, effect_pass")
    p.add_argument("csv")
    p.set_defaults(run=cmd_effects)

    p = sub.add_parser("team", help="agents passed against customer right. CSV columns: task, outcome_pass, "
                                    "agent_evals_pass, handoff_complete, actions, optional baseline_pass")
    p.add_argument("csv")
    p.add_argument("--bar", type=float, default=0.90, help="share right for the customer (default 0.90)")
    p.set_defaults(run=cmd_team)

    p = sub.add_parser("drift", help="lab control rules per topic. CSV columns: week, slice, passed")
    p.add_argument("csv")
    p.set_defaults(run=cmd_drift)

    p = sub.add_parser("calibrate", help="how sure it said against how often it was right. "
                                         "CSV columns: confidence (0 to 100), passed")
    p.add_argument("csv")
    p.add_argument("--bar", type=float, default=10, help="points a group may be oversure (default 10)")
    p.set_defaults(run=cmd_calibrate)

    p = sub.add_parser("gate", help="run every check on a JSON list. Always exits 1 when one fails or cannot run")
    p.add_argument("list")
    p.set_defaults(run=cmd_gate)

    for s in sub.choices.values():
        s.add_argument("--gate", action="store_true", help="exit with code 1 when the bar is missed")
        s.add_argument("--report", metavar="FILE.html", help="also save the result as one HTML page")
        s.add_argument("--json", action="store_true", help="print the numbers as one JSON object instead of text")

    p = sub.add_parser("demo", help="the team check on a sample built into the tool. Needs no files")
    p.set_defaults(run=cmd_demo)

    p = sub.add_parser("init", help="write an example file for a check, or print example trace JSONL")
    examples = [*EXAMPLES, "trace"]
    p.add_argument("example", metavar="check", choices=examples, help=", ".join(examples))
    p.set_defaults(run=cmd_init)

    p = sub.add_parser("trace", help="check a trace file (.jsonl) and show which checks it can feed")
    p.add_argument("action", choices=["validate"])
    p.add_argument("file")
    p.set_defaults(run=cmd_trace)

    p = sub.add_parser("adapt", help="turn an OpenTelemetry export or any JSON-lines log into a trace")
    p.add_argument("source", choices=["otel", "jsonl"])
    p.add_argument("file")
    p.add_argument("-o", "--out", required=True, help="the trace to write. An existing file is never overwritten")
    p.add_argument("--final-tool", action="append", metavar="NAME", help="otel: a tool whose call is final (repeat it)")
    p.add_argument("--map", action="append", metavar="OLD=NEW", help="jsonl: rename a key on every line (repeat it)")
    p.add_argument("--type", help="jsonl: the type for lines that have none, such as outcome")
    p.set_defaults(run=cmd_adapt)

    args = parser.parse_args(argv)
    if args.check == "passk" and args.k < 1:
        parser.error("--k must be 1 or more")
    try:
        if getattr(args, "json", False):
            return run_with_json(args)
        return run_with_report(args) if getattr(args, "report", None) else args.run(args)
    except MissingColumns as err:
        print(f"trustlayer-evals: {err}", file=sys.stderr)
        print(f"trustlayer-evals: to see a file with the right columns, run: trustlayer-evals init {args.check}",
              file=sys.stderr)
        return 2
    except BadInput as err:
        print(f"trustlayer-evals: {err}", file=sys.stderr)
        return 2
