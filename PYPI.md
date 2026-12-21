# trustlayer-evals

**Is your agent safe to release? Point this at the logs you already have and get a clear ship or stop.**

Your agent can pass every test and still fail the customer. These checks find out how, before your customers do.

## Try it in one minute

```bash
pip install trustlayer-evals
trustlayer-evals demo
```

The demo needs no files, no account and no API key.

## Check your own agent

```bash
# 1. make team.csv, then fill it in with your own results
trustlayer-evals init team

# 2. run the check
trustlayer-evals team team.csv

# 3. save one page you can share
trustlayer-evals team team.csv --report report.html
```

![The team check on 200 refund tasks. Every agent eval passed on 93.5% of them. The customer got the right result on 75%.](https://raw.githubusercontent.com/anupsahoo/trust-layer/main/assets/check_team.png)

This is a real run on the sample in the repo. The agents passed their own tests 93.5% of the time. The customer got the right refund 75% of the time.

## Seven questions, seven commands

| Command | The question it answers |
| --- | --- |
| `team` | Every agent passed. Was the customer right? |
| `drift` | Did one topic get worse while the average held? |
| `calibrate` | When it says it is sure, is it right? |
| `passk` | Does it work every time, or only once? |
| `judge` | Does your judge agree with a human, beyond luck? |
| `effects` | Did the agent do it, or only say it? |
| `gate` | Can we ship? Runs every check on your list. |

`trustlayer-evals init <check>` makes the file each one needs. Every check except `gate` reads a simple CSV.

## Block a bad release

Add `--gate` and the command fails your build when the limit is missed.

```yaml
- run: pip install trustlayer-evals
- run: trustlayer-evals passk runs.csv --k 3 --bar 0.70 --gate
```

For a whole checklist, use `trustlayer-evals gate release.json`. A check that cannot run counts as a fail, because a missing log is never a pass.

## Why teams can use it at work

- **Your data stays with you.** The checks open no network connection.
- **Nothing else to install.** Python 3.10 or newer, no dependencies.
- **Any agent, any framework.** It reads results, so it never needs to run your agent.
- **Free to use at work.** Apache 2.0 license.

## What it does not do

It does not run your agent, grade answers for you or prove that an agent is safe. It counts what is in your logs. Good logs in, good answer out.

## The stories behind the checks

Each check comes from an edition of The Trust Layer, a newsletter about agents that fail quietly.

- [Read it on LinkedIn](https://www.linkedin.com/newsletters/the-trust-layer-7470785250013388800/)
- [Run the examples in your browser](https://anupsahoo.github.io/trust-layer)
- [Code, samples and full guide](https://github.com/anupsahoo/trust-layer)

## Tried it? Tell me where you got stuck

[Open an issue](https://github.com/anupsahoo/trust-layer/issues/new/choose). I read every one.

Made by [Anup Sahoo](https://www.linkedin.com/in/sahooanup/)
