"""The Trust Layer: run the checks on your own agent's logs.

Six checks and a gate, one package, standard library only.

  python3 check.py passk   runs.csv      pass@1, pass@k and pass^k from repeat runs
  python3 check.py judge   labels.csv    does the judge agree with a human, beyond luck
  python3 check.py effects effects.csv   said it against did it
  python3 check.py team    team.csv      every agent passed, was the customer right
  python3 check.py drift   scores.csv    did one topic get worse while the average held
  python3 check.py calibrate answers.csv how sure it said against how often it was right
  python3 check.py gate    release.json  every check on your list, stop if one fails

  trustlayer-evals demo                  the team check on a built-in sample, no files needed
  trustlayer-evals init team             an example team.csv to fill in, for any check

Add --gate to exit with code 1 when the bar is missed, so CI can block a release.
Add --report result.html to also save the result as one page to share or print.
Add --json to print the numbers as one JSON object instead of text, for CI or a dashboard.
The CSV formats are in the README and in samples/.
"""
from __future__ import annotations

from ._version import __version__
from .checks.calibrate import MIN_BUCKET, calibrate_numbers, cmd_calibrate
from .checks.drift import BASELINE_WEEKS, cmd_drift, drift_flags, drift_numbers
from .checks.effects import cmd_effects, effects_numbers
from .checks.judge import agreement_stats, cmd_judge, judge_numbers, judge_pairs, kappa_interval
from .checks.passk import cmd_passk, interval, pass_at_k, pass_hat_k, passk_numbers, passk_summary
from .checks.team import cmd_team, team_numbers
from .cli import main
from .common import NO, YES, BadInput, MissingColumns, as_bool, read_rows
from .gate import cmd_gate
from .report import GOOD, Tee, limit_used, report_html, run_with_report, verdict_of
from .start import DEMO_TEAM, EXAMPLES, QUESTIONS, cmd_demo, cmd_init, welcome
