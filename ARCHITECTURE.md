# Architecture

How the code is laid out, and the rules that keep its numbers the same on every machine.

## The rules

- Python standard library only. No dependencies, no network, nothing run as a subprocess. The PR gate in
  `.github/gate/gate.py` enforces this on every pull request.
- A check prints the same thing twice on the same file, on Linux, macOS and Windows. CI runs each one twice.
- Exit codes: 0 ran, 1 the bar was missed (only with `--gate`), 2 the input could not be read.
- An existing file is never overwritten (`init`, `adapt`, `--report` write new files only).

## The flow

```
CSV ──────────────┐
                  ├─> common.read_rows ─> rows ─> checks/<check>.py ─> printed result, exit code
trace (.jsonl) ───┘        │                                  │
  ^                        └─ trace.rows_for                  └─> report.py (--report: one HTML page; --json: one JSON object)
  │
adapters/ (otel, jsonl) ── writes a trace from logs a team already has
```

Every check reads rows. A trace becomes exactly the rows the matching CSV would give, so a check never
knows which one it read, and the numbers cannot differ.

## The package

| Path | What it holds |
|---|---|
| `trustlayer_evals/cli.py` | the `trustlayer-evals` command: one subcommand per check, plus gate, demo, init, trace, adapt |
| `trustlayer_evals/common.py` | reading rows, pass and fail values, the input errors |
| `trustlayer_evals/checks/` | one module per check: passk, judge, effects, team, drift, calibrate |
| `trustlayer_evals/gate.py` | every check on one JSON list, one verdict |
| `trustlayer_evals/trace.py` | the trace format: reading, `trace validate`, rows for each check |
| `trustlayer_evals/adapters/` | OpenTelemetry spans and any JSON-lines log to a trace |
| `trustlayer_evals/report.py` | the HTML page `--report` saves, and the JSON object `--json` prints |
| `trustlayer_evals/start.py` | the welcome text, `demo` and `init` |
| `check.py` | the single file the editions use; it loads the package |

## Around the package

| Path | What it holds |
|---|---|
| `spec/trace-v1.md` | the open trace format, version 1 |
| `editions/` | one folder per published edition, frozen once published |
| `samples/` | the sample files, rebuilt from the editions by `samples/build_samples.py` |
| `bench/` | the benchmark: spec, seeded cases with clean twins, the harness |
| `journal/` | the journal: chapter template, contents, build script |
| `tests/` | unittest, standard library only |

## Adding a check

1. A module in `trustlayer_evals/checks/` with `<name>_numbers(path)` and `cmd_<name>(args)`.
2. A subparser in `cli.py`, an example in `start.EXAMPLES`, a line in the README.
3. Tests with the published numbers from its edition.
4. If a trace can feed it, its rows in `trace.rows_for` and a line in `spec/trace-v1.md`.
