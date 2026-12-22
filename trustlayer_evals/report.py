"""Saving the result as one HTML page."""
from __future__ import annotations

import argparse
import contextlib
import html
import io
import json
import re
import sys
from datetime import datetime
from pathlib import Path

from ._version import __version__
from .checks.calibrate import MIN_BUCKET, calibrate_numbers
from .checks.drift import BASELINE_WEEKS, drift_numbers
from .checks.effects import effects_numbers
from .checks.judge import judge_numbers
from .checks.passk import passk_numbers
from .checks.team import team_numbers
from .common import BadInput
from .gate import cmd_gate, gate_numbers


GOOD = {"SHIP", "TRUST THE JUDGE", "TRUST THE NUMBER", "NO SLICE GOT WORSE", "CLEAR TO SHIP"}


def limit_used(args) -> str:
    return {"passk": lambda: f"pass^{args.k} at least {args.bar:.0%}",
            "judge": lambda: f"kappa at least {args.bar:.2f}",
            "effects": lambda: "no task says it is done when it is not",
            "team": lambda: f"right for the customer at least {args.bar:.0%}",
            "drift": lambda: f"control rules 1-3s, 2-2s and 4-1s against each topic's first {BASELINE_WEEKS} weeks",
            "calibrate": lambda: f"no group oversure by more than {args.bar:.0f} points",
            "gate": lambda: "every item on the list runs and passes"}[args.check]()


def verdict_of(check: str, output: str) -> tuple[str, bool | None]:
    """The verdict the check printed, and whether it met the bar. Checks with no verdict line give their last line."""
    found = re.findall(r"verdict: (.+?)\s*$", output, flags=re.M)
    if found:
        return found[-1], found[-1] in GOOD
    last = next((line.strip() for line in reversed(output.splitlines()) if line.strip()), "no output")
    if check == "effects":
        return last, bool(re.search(r"did not do it: 0\b", last))
    return last, None


def report_html(args, output: str, when: datetime) -> str:
    e = html.escape
    source = Path(args.list if args.check == "gate" else args.csv).name
    verdict, ok = verdict_of(args.check, output)
    state = {True: "ok", False: "bad", None: "plain"}[ok]
    facts = (("File", source), ("Date", when.strftime("%d %B %Y, %H:%M")), ("Tool", f"trustlayer-evals {__version__}"),
             ("Limit", limit_used(args)))
    rows = "".join(f"<div><dt>{e(k)}</dt><dd>{e(v)}</dd></div>" for k, v in facts)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(args.check)} check: {e(source)}</title>
<style>
  :root {{ --ink: #14213d; --soft: #5b6475; --line: #e3e6ec; --ok: #1b7f3b; --bad: #b42318; --mark: #fca311; }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; background: #f6f7f9; color: var(--ink); font: 16px/1.5 -apple-system, "Segoe UI", Roboto, Helvetica,
         Arial, sans-serif; }}
  main {{ max-width: 860px; margin: 0 auto; padding: 24px 16px 40px; }}
  .card {{ background: #fff; border: 1px solid var(--line); border-radius: 12px; padding: 22px 20px; }}
  .brand {{ margin: 0 0 4px; font-size: 13px; font-weight: 700; letter-spacing: .08em; text-transform: uppercase;
           color: var(--soft); border-left: 4px solid var(--mark); padding-left: 8px; }}
  h1 {{ margin: 0 0 16px; font-size: 26px; line-height: 1.2; }}
  dl {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 10px 20px; margin: 0 0 18px; }}
  dt {{ font-size: 12px; font-weight: 700; letter-spacing: .06em; text-transform: uppercase; color: var(--soft); }}
  dd {{ margin: 2px 0 0; overflow-wrap: anywhere; }}
  .verdict {{ margin: 0 0 18px; padding: 14px 16px; border-radius: 10px; font-weight: 700; font-size: 20px;
             border: 2px solid var(--ink); }}
  .verdict small {{ display: block; font-size: 12px; letter-spacing: .06em; text-transform: uppercase; }}
  .ok {{ border-color: var(--ok); color: var(--ok); }}
  .bad {{ border-color: var(--bad); color: var(--bad); }}
  pre {{ margin: 0; padding: 14px; background: #0f172a; color: #e8ecf3; border-radius: 10px; overflow-x: auto;
        font: 13px/1.5 ui-monospace, Menlo, Consolas, monospace; white-space: pre; }}
  footer {{ margin-top: 14px; font-size: 13px; color: var(--soft); }}
  @media (max-width: 480px) {{ h1 {{ font-size: 22px; }} pre {{ font-size: 11.5px; padding: 12px; }} }}
  @media print {{
    @page {{ margin: 12mm; }}
    body {{ background: #fff; font-size: 11pt; }}
    main {{ padding: 0; max-width: none; }}
    .card {{ border: 0; padding: 0; }}
    pre {{ background: #fff; color: #000; border: 1px solid #999; font-size: 8.5pt; white-space: pre-wrap; }}
  }}
</style>
</head>
<body>
<main>
<div class="card">
<p class="brand">The Trust Layer</p>
<h1>The {e(args.check)} check</h1>
<dl>{rows}</dl>
<p class="verdict {state}"><small>Verdict</small>{e(verdict)}</p>
<pre>{e(output.rstrip())}</pre>
<footer>Counted only from the file above, on the machine that ran it. Nothing was sent anywhere.</footer>
</div>
</main>
</body>
</html>
"""


class Tee(io.TextIOBase):
    """Writes to the screen as usual and keeps a copy for the report."""
    def __init__(self, *streams):
        self.streams = streams

    def write(self, text: str) -> int:
        for s in self.streams:
            s.write(text)
        return len(text)

    def flush(self) -> None:
        for s in self.streams:
            s.flush()


def save_report(args, output: str) -> None:
    try:
        Path(args.report).write_text(report_html(args, output, datetime.now()), encoding="utf-8")
    except OSError as err:
        raise BadInput(f"cannot write the report {args.report}: {err.strerror}") from None
    print(f"trustlayer-evals: report saved to {args.report}", file=sys.stderr)


def run_with_report(args) -> int:
    copy = io.StringIO()
    with contextlib.redirect_stdout(Tee(sys.stdout, copy)):
        code = args.run(args)
    save_report(args, copy.getvalue())
    return code


# --json: the numbers the check already computes, as one JSON object -----------------
def numbers_for(args) -> dict:
    """What each check computes, made JSON-ready. Rates are fractions from 0 to 1."""
    if args.check == "passk":
        r = passk_numbers(args.csv, args.k)
        return {**r, "interval": list(r["interval"]), "k": args.k, "bar": args.bar}
    if args.check == "judge":
        r = judge_numbers(args.csv)
        labels = sorted(set(r["human"]) | set(r["judge"]))
        return {**r, "table": {h: {j: r["table"][(h, j)] for j in labels} for h in labels},
                "human": dict(r["human"]), "judge": dict(r["judge"]), "bar": args.bar}
    if args.check == "effects":
        r = effects_numbers(args.csv)
        return {**r, "text_rate": r["text"] / r["n"], "effect_rate": r["effect"] / r["n"],
                "said_not_done_count": len(r["said_not_done"])}
    if args.check == "team":
        r = team_numbers(args.csv)
        return {**r, "right_rate": r["right"] / r["n"], "evals_rate": r["evals"] / r["n"], "bar": args.bar}
    if args.check == "drift":
        return {"baseline_weeks": BASELINE_WEEKS, "slices": {
            name: {"weeks": [{"week": w, "passed": p, "total": t} for w, p, t in s["weeks"]],
                   "flag": {"week": s["flag"][0], "direction": s["flag"][1]} if s["flag"] else None}
            for name, s in drift_numbers(args.csv).items()}}
    if args.check == "calibrate":
        return {**calibrate_numbers(args.csv), "bar": args.bar, "min_bucket": MIN_BUCKET}
    raise ValueError(args.check)


def run_with_json(args) -> int:
    """Runs the check as usual with its text kept aside, so the verdict and exit code are the check's own,
    then prints one JSON object instead of the text. With --report the page still shows the text."""
    text = io.StringIO()
    if args.check == "gate":
        items = list(gate_numbers(args.list))
        result = {"items": items, "passed": sum(not i["code"] for i in items), "total": len(items)}
        with contextlib.redirect_stdout(text):
            code = cmd_gate(args, items)
    else:
        with contextlib.redirect_stdout(text):
            code = args.run(argparse.Namespace(**{**vars(args), "gate": True}))
        result = numbers_for(args)
    output = text.getvalue()
    result.update({"check": args.check, "ok": code == 0,
                   "verdict": verdict_of(args.check, output)[0] if "verdict: " in output else None})
    if args.report:
        save_report(args, output)
    print(json.dumps(result, sort_keys=True))
    return code if args.gate or args.check == "gate" else 0
