# The Trust Layer

[![CI](https://github.com/anupsahoo/trust-layer/actions/workflows/ci.yml/badge.svg)](https://github.com/anupsahoo/trust-layer/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/trustlayer-evals.svg?color=14213d)](https://pypi.org/project/trustlayer-evals/)
[![License: Apache 2.0](https://img.shields.io/badge/license-Apache%202.0-14213d.svg)](https://github.com/anupsahoo/trust-layer/blob/main/LICENSE)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-fca311.svg)
![Dependencies: none](https://img.shields.io/badge/dependencies-none-14213d.svg)

**Your agent passed once. Would it pass five times in a row?**

Runnable checks for agent reliability. Every number in every edition of [The Trust Layer](https://www.linkedin.com/newsletters/the-trust-layer-7470785250013388800/) comes out of a script in this repo, and the same checks run on your own agent's logs.

## Try it in one minute

```bash
pip install trustlayer-evals

# 1. the team check on sample data built into the tool, no files needed
trustlayer-evals demo

# 2. an example team.csv to fill in, with every column explained
trustlayer-evals init team

# 3. your result, plus one page to share
trustlayer-evals team team.csv --report team.html
```

![trustlayer-evals demo](https://raw.githubusercontent.com/anupsahoo/trust-layer/main/assets/check_demo.svg)

The demo is sample data, not your agent. It shows the trap the `team` check catches: every agent's own test passed, and the customer still got the wrong result. Type `trustlayer-evals` on its own to see every check, and `trustlayer-evals --version` to see which version you have.

## Check your own agent

`trustlayer-evals init <check>` writes an example file for any check below, explains each column in plain words, and prints the command to run next. It never overwrites a file you already have.

Or clone it and try the samples first:

```bash
git clone https://github.com/anupsahoo/trust-layer
cd trust-layer
python3 check.py passk samples/runs.csv   # on Windows: python check.py ...
```

`python3 check.py` and `trustlayer-evals` are the same tool. It reads logs you already have, from any framework or language. Python 3.10 or newer, no dependencies, no API key, and the checks open no network connection. (A separate, opt-in [usage sharing](https://github.com/anupsahoo/trust-layer/blob/main/TELEMETRY.md) exists; it is off by default and the checks never use it.)

| Check | The question | Columns your CSV needs | From edition |
| --- | --- | --- | --- |
| `passk` | Does the agent pass every time, or only once? | `task`, `passed`, one row per run. Optional `group` | 19 |
| `judge` | Does the judge agree with a human, beyond luck? | `human`, `judge`, one row per graded item | 17 |
| `effects` | Did the agent do it, or only say it? | `task`, `text_pass`, `effect_pass` | 18 |
| `team` | Every agent passed. Was the customer right? | `task`, `outcome_pass`, `agent_evals_pass`, `handoff_complete`, `actions`. Optional `baseline_pass` | 20 |
| `drift` | Did one topic get worse while the average held? | `week`, `slice`, `passed`, one row per question per week | 21 |
| `calibrate` | When it says it is sure, is it right? | `confidence` (0 to 100), `passed` | 22 |
| `gate` | Can we ship? Runs every check on your list | A JSON list, see [`samples/release.json`](https://github.com/anupsahoo/trust-layer/blob/main/samples/release.json) | 23 |

Extra columns are ignored. Pass columns take 1 or 0, true or false, pass or fail. Each check has a working sample in [`samples/`](https://github.com/anupsahoo/trust-layer/tree/main/samples).

### What each one prints

![python3 check.py passk samples/runs.csv](https://raw.githubusercontent.com/anupsahoo/trust-layer/main/assets/check_passk.svg)

**passk** counts the same runs three ways. pass@1 is the chance one run works. pass@k is the chance at least one of k runs works. pass^k is the chance all k runs work, which is what a customer who comes back feels. `--k 5` changes k, `--bar 0.80` changes the release bar. Add a `group` column, for example the number of tools a task needs, and it prints one line per group before the total.

**judge** prints the table of human against judge, the agreement, the agreement luck alone would give, and Cohen's kappa. A judge that says "good" to everything can agree with the human 80% of the time and still have a kappa of 0.00:

![python3 check.py judge samples/labels_tone_judge.csv](https://raw.githubusercontent.com/anupsahoo/trust-layer/main/assets/check_judge.svg)

Add `--interval` to also see how much kappa could move if the labelled items were drawn again: a 95% percentile bootstrap interval from 2,000 resamples of whole items, as in edition 17. Resamples where kappa is undefined are skipped. It is seeded, so it prints the same on every machine; `--seed 17` is the default. The bar and `--gate` still use kappa itself. On the rubric sample the line reads `kappa 0.93   95% interval 0.72 to 1.00`.

**effects** counts the tasks where the reply looked right and the system of record says nothing happened.

**team** shows how many wrong results passed every agent's own test, and whether they had a repeated action or a gap in a handoff.

**drift** compares each topic with its own first three weeks, using the control rules hospital labs use. It flags a pattern, not one bad week.

**calibrate** groups answers by how sure the agent said it was. A group under 30 answers is shown but not judged.

**gate** runs your whole list. A check that cannot run counts as a fail, because a missing log is never a pass.

### Share the result

Add `--report result.html` to any check, or to `gate`, and it also saves one page: the check, the file, the date, the version, the bar it used, the verdict and the full output. It works offline, reads well on a phone, prints on one page, and loads nothing from outside. What the check prints and its exit code stay the same.

![The page --report saves for the team check](https://raw.githubusercontent.com/anupsahoo/trust-layer/main/assets/report_team.png)

### Machine-readable output

Add `--json` to any check, or to `gate`, and it prints one JSON object instead of the text, for a CI step or a dashboard: `trustlayer-evals passk runs.csv --json`

The object holds the numbers the check already computes, plus `check`, the `bar` it used, `ok` (the bar was met) and `verdict` (the verdict line, or `null` when the check prints none). Rates are fractions from 0 to 1; calibrate's are points from 0 to 100, as it prints them. An undefined kappa is `null`. The judge table has human labels as outer keys and judge labels as inner keys. `gate` lists every item with its `result` and exit `code`. Keys are sorted, so the output is stable.

The exit code is the same as without `--json`, with or without `--gate`. A file that cannot be read still prints the error on stderr and exits with code 2. With `--report`, the page still shows the text.

### Read a trace instead of a CSV

`passk`, `effects` and `team` also read a trace: a `.jsonl` file with one event per line (an outcome, a reply, an agent's eval, a handoff, an action). The format is open and written down in [spec/trace-v1.md](spec/trace-v1.md). A trace gives a check exactly the rows the matching CSV would, so the numbers are the same.

```bash
trustlayer-evals trace validate run.jsonl   # broken lines by number, and which checks it can feed
trustlayer-evals team run.jsonl
```

To start with a small trace rather than a real log, print the built-in example to a file.
It has two tasks with three runs each, actions and outcomes, so it is ready for `passk`:

```bash
trustlayer-evals init trace > example.jsonl  # use a new filename; the shell writes the file
trustlayer-evals trace validate example.jsonl
trustlayer-evals passk example.jsonl
```

Already have logs? `adapt` writes a trace from them and never overwrites a file.

```bash
# OpenTelemetry spans from a collector's file exporter. Tool calls become actions;
# --final-tool marks the ones a customer would feel twice. Spans can also carry trustlayer.* attributes.
trustlayer-evals adapt otel export.json --out run.jsonl --final-tool issue_refund

# any JSON-lines log: --map renames keys, --type sets the event type
trustlayer-evals adapt jsonl log.jsonl --out run.jsonl --map case_id=task --map ok=passed --type outcome
```

### Or JSON Lines

Every check also reads flat JSON Lines: a `.jsonl` or `.ndjson` file with one JSON object per line and the CSV's columns as keys. Keys match without case, extra keys are ignored, and pass or fail can be `true` or `false`. A file whose first line has a `type` key is read as a trace.

```bash
python3 check.py passk samples/runs.jsonl
```

```json
{"human": "good", "judge": "bad"}
```

A line that is not a JSON object stops the check with its line number.

### Block a release in CI

`--gate` makes the check exit with code 1 when the bar is missed.

```yaml
- name: Release gate, the agent must pass three runs in a row on 70% of tasks
  run: python3 check.py passk runs.csv --k 3 --bar 0.70 --gate
```

Or use it as a GitHub Action, with nothing to copy into your repo. The result is also written to the job summary.

```yaml
- uses: actions/checkout@v4
- uses: anupsahoo/trust-layer@v0.5.0
  with:
    check: passk        # or any check above, or gate with a JSON list
    file: runs.csv
    k: 3
    bar: "0.70"
```

## The editions

Each folder is one script, its data and a README. Run it, read it, change a number and run it again.

| # | Edition | Folder | What came out |
| --- | --- | --- | --- |
| 16 | [One Paragraph. That Is All It Took to Hack My Agent.](https://anupsahoo.github.io/trust-layer/16) | [`tl-16-tool-attack`](https://github.com/anupsahoo/trust-layer/tree/main/editions/tl-16-tool-attack) | Instructions hidden in tool output changed something in 5 of 5 tuning attacks and 10 of 10 held out attacks. With a guard on every write, 0 of 15. The guard also blocked 4 of 50 clean tickets. |
| 17 | [I Trusted My Agent Judge. It Was Guessing the Whole Time.](https://anupsahoo.github.io/trust-layer/17) | [`tl-17-judge`](https://github.com/anupsahoo/trust-layer/tree/main/editions/tl-17-judge) | A tone judge agreed with the human on 80% of 40 replies with a kappa of 0.00. A rubric judge reached 97.5% and 0.93, then 0.67 on replies it had never seen. |
| 18 | [My Agent Did Nothing and Scored 100%.](https://anupsahoo.github.io/trust-layer/18) | [`tl-18-effects`](https://github.com/anupsahoo/trust-layer/tree/main/editions/tl-18-effects) | An agent that changed nothing scored 12 of 12 on its replies and 3 of 12 on effects. 550 in refunds was owed. One agent paid 0 and another paid 1,100. |
| 19 | [Passed Once. Failed Forever.](https://anupsahoo.github.io/trust-layer/19) | [`tl-19-pass-k`](https://github.com/anupsahoo/trust-layer/tree/main/editions/tl-19-pass-k) | 200 tasks, 20 runs each. pass@1 80%, pass^3 54%, pass^5 39%. With five tools in a chain, pass^5 is 14%. |
| 20 | Every Agent Passed. The Team Failed. | [`tl-20-team`](https://github.com/anupsahoo/trust-layer/tree/main/editions/tl-20-team) | Three agents scored 99.5%, 94.5% and 99.1%. The customer got the right refund 150 times in 200. 38 of the 50 wrong ones passed every agent's test. |
| 21 | My Agent Got Worse. My Score Did Not. | [`tl-21-drift`](https://github.com/anupsahoo/trust-layer/tree/main/editions/tl-21-drift) | The score was 92.8% in week 1 and week 10. Refund answers fell from 94% to 52%. |
| 22 | My Agent Was Sure. It Was Wrong. | [`tl-22-sure`](https://github.com/anupsahoo/trust-layer/tree/main/editions/tl-22-sure) | The agent said 85 to 89% sure 100 times and was right 49 times. |
| 23 | The Checklist That Stopped 3 Launches. | [`tl-23-checklist`](https://github.com/anupsahoo/trust-layer/tree/main/editions/tl-23-checklist) | The same five items let 3 of 3 bad releases out when ticked by hand, and none when each item ran. |

```bash
cd editions/tl-19-pass-k
python3 pass_k.py
```

## How the numbers stay honest

- Every edition script has a `--check` that fails when the numbers printed in the article stop coming out of the code.
- CI runs every edition and every test on Windows, Mac and Linux, on Python 3.10, 3.12 and 3.13, from a fresh checkout.
- The samples in `samples/` are rebuilt from the editions' own results in CI, so `check.py` on a sample prints the edition's number.
- The agents and judges inside the editions are stand ins written in plain Python and seeded, so every machine gets the same result. `check.py` has no stand in. It only counts what is in your log.
- The output images on this page are made by [`tools/terminal_svg.py`](https://github.com/anupsahoo/trust-layer/blob/main/tools/terminal_svg.py), which runs the command and saves what the terminal showed.

## Found a number that does not reproduce?

[Open an issue](https://github.com/anupsahoo/trust-layer/issues/new/choose) with the command and the output. I read every one. Ideas for a new check are welcome too, see [CONTRIBUTING.md](https://github.com/anupsahoo/trust-layer/blob/main/CONTRIBUTING.md).

If one of these checks saved you a bad release, a star helps the next person find it.

## Read the editions

- Blog, where every step runs live in the browser: [anupsahoo.github.io](https://anupsahoo.github.io)
- Newsletter: [The Trust Layer on LinkedIn](https://www.linkedin.com/newsletters/the-trust-layer-7470785250013388800/)
- All 19 editions, with links: [github.com/anupsahoo](https://github.com/anupsahoo#everything-i-have-written)
- Author: [Anup Sahoo](https://www.linkedin.com/in/sahooanup/)

## License

The code is [Apache 2.0](https://github.com/anupsahoo/trust-layer/blob/main/LICENSE). The written editions, images and the name "The Trust Layer" are the author's, all rights reserved (see [NOTICE](https://github.com/anupsahoo/trust-layer/blob/main/NOTICE)).
