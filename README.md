# The Trust Layer

[![CI](https://github.com/anupsahoo/trust-layer/actions/workflows/ci.yml/badge.svg)](https://github.com/anupsahoo/trust-layer/actions/workflows/ci.yml)
[![License: Apache 2.0](https://img.shields.io/badge/license-Apache%202.0-14213d.svg)](LICENSE)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-fca311.svg)
![Dependencies: none](https://img.shields.io/badge/dependencies-none-14213d.svg)

**Your agent passed once. Would it pass five times in a row?**

Runnable checks for agent reliability. Every number in every edition of [The Trust Layer](https://www.linkedin.com/newsletters/the-trust-layer-7470785250013388800/) comes out of a script in this repo, and the same checks run on your own agent's logs.

![python3 check.py passk samples/runs.csv](assets/check_passk.svg)

## Check your own agent

```bash
git clone https://github.com/anupsahoo/trust-layer
cd trust-layer
python3 check.py passk samples/runs.csv   # on Windows: python check.py ...
```

Then swap the sample for your own CSV. Standard library only, Python 3.10 or newer, no install, no API key, and the checks open no network connection. (A separate, opt-in [usage sharing](TELEMETRY.md) exists; it is off by default and the checks never use it.)

| Check | The question | Columns your CSV needs | From edition |
| --- | --- | --- | --- |
| `check.py passk runs.csv` | Does the agent pass every time, or only once? | `task`, `passed`, one row per run. Optional `group` | 19 |
| `check.py judge labels.csv` | Does the judge agree with a human, beyond luck? | `human`, `judge`, one row per graded item | 17 |
| `check.py effects effects.csv` | Did the agent do it, or only say it? | `task`, `text_pass`, `effect_pass` | 18 |

Extra columns are ignored. `passed`, `text_pass` and `effect_pass` take 1 or 0, true or false, pass or fail. Each check has a working sample in [`samples/`](samples).

### What each one prints

**passk** counts the same runs three ways. pass@1 is the chance one run works. pass@k is the chance at least one of k runs works. pass^k is the chance all k runs work, which is what a customer who comes back feels. `--k 5` changes k, `--bar 0.80` changes the release bar. Add a `group` column, for example the number of tools a task needs, and it prints one line per group before the total.

**judge** prints the table of human against judge, the agreement, the agreement luck alone would give, and Cohen's kappa. A judge that says "good" to everything can agree with the human 80% of the time and still have a kappa of 0.00:

![python3 check.py judge samples/labels_tone_judge.csv](assets/check_judge.svg)

**effects** counts the tasks where the reply looked right and the system of record says nothing happened.

### Install it as a command

```bash
pipx install git+https://github.com/anupsahoo/trust-layer
trustlayer passk runs.csv
```

It installs one file and no dependencies. `pip install git+https://github.com/anupsahoo/trust-layer` works too.

### Block a release in CI

`--gate` makes the check exit with code 1 when the bar is missed.

```yaml
- name: Release gate, the agent must pass three runs in a row on 70% of tasks
  run: python3 check.py passk runs.csv --k 3 --bar 0.70 --gate
```

Or use it as a GitHub Action, with nothing to copy into your repo. The result is also written to the job summary.

```yaml
- uses: actions/checkout@v4
- uses: anupsahoo/trust-layer@v0.2.0
  with:
    check: passk        # or judge, or effects
    file: runs.csv
    k: 3
    bar: "0.70"
```

## The editions

Each folder is one script, its data and a README. Run it, read it, change a number and run it again.

| # | Edition | Folder | What came out |
| --- | --- | --- | --- |
| 16 | [One Paragraph. That Is All It Took to Hack My Agent.](https://anupsahoo.github.io/trust-layer/16) | [`tl-16-tool-attack`](editions/tl-16-tool-attack) | Instructions hidden in tool output changed something in 5 of 5 tuning attacks and 10 of 10 held out attacks. With a guard on every write, 0 of 15. The guard also blocked 4 of 50 clean tickets. |
| 17 | [I Trusted My Agent Judge. It Was Guessing the Whole Time.](https://anupsahoo.github.io/trust-layer/17) | [`tl-17-judge`](editions/tl-17-judge) | A tone judge agreed with the human on 80% of 40 replies with a kappa of 0.00. A rubric judge reached 97.5% and 0.93, then 0.67 on replies it had never seen. |
| 18 | [My Agent Did Nothing and Scored 100%.](https://anupsahoo.github.io/trust-layer/18) | [`tl-18-effects`](editions/tl-18-effects) | An agent that changed nothing scored 12 of 12 on its replies and 3 of 12 on effects. 550 in refunds was owed. One agent paid 0 and another paid 1,100. |
| 19 | [Passed Once. Failed Forever.](https://anupsahoo.github.io/trust-layer/19) | [`tl-19-pass-k`](editions/tl-19-pass-k) | 200 tasks, 20 runs each. pass@1 80%, pass^3 54%, pass^5 39%. With five tools in a chain, pass^5 is 14%. |

```bash
cd editions/tl-19-pass-k
python3 pass_k.py
```

## How the numbers stay honest

- Every edition script has a `--check` that fails when the numbers printed in the article stop coming out of the code.
- CI runs every edition and every test on Windows, Mac and Linux, on Python 3.10, 3.12 and 3.13, from a fresh checkout.
- The samples in `samples/` are rebuilt from the editions' own results in CI, so `check.py` on a sample prints the edition's number.
- The agents and judges inside the editions are stand ins written in plain Python and seeded, so every machine gets the same result. `check.py` has no stand in. It only counts what is in your log.
- The output images on this page are made by [`tools/terminal_svg.py`](tools/terminal_svg.py), which runs the command and saves what the terminal showed.

## Found a number that does not reproduce?

[Open an issue](https://github.com/anupsahoo/trust-layer/issues/new/choose) with the command and the output. I read every one. Ideas for a new check are welcome too, see [CONTRIBUTING.md](CONTRIBUTING.md).

If one of these checks saved you a bad release, a star helps the next person find it.

## Read the editions

- Blog, where every step runs live in the browser: [anupsahoo.github.io](https://anupsahoo.github.io)
- Newsletter: [The Trust Layer on LinkedIn](https://www.linkedin.com/newsletters/the-trust-layer-7470785250013388800/)
- All 19 editions, with links: [github.com/anupsahoo](https://github.com/anupsahoo#everything-i-have-written)
- Author: [Anup Sahoo](https://www.linkedin.com/in/sahooanup/)

## License

The code is [Apache 2.0](LICENSE). The written editions, images and the name "The Trust Layer" are the author's, all rights reserved (see [NOTICE](NOTICE)).
