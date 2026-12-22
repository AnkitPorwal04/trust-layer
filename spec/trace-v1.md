# Trust Layer trace, version 1

A trace is a text file with one JSON object per line (JSONL). Each line is one thing that happened while an agent, or a team of agents, worked on a task. The checks count these lines. They never run your agent.

```json
{"type": "outcome", "task": "T001", "run": 1, "passed": false}
```

Save it with the extension `.jsonl` or `.ndjson` and the checks read it in place of a CSV:

```bash
trustlayer-evals trace validate trace.jsonl
trustlayer-evals team trace.jsonl
```

## Fields every line has

| Field | Type | Meaning |
| --- | --- | --- |
| `type` | string | What happened. One of the types below. |
| `task` | string | The task this belongs to, for example a ticket id. |
| `run` | whole number, 1 or more | Which attempt at the task. Optional, 1 when missing. |

Any other field is kept by your own tools and ignored by the checks. A line whose `type` is not listed here is counted and skipped, so a newer trace still reads in an older version.

Pass and fail are JSON `true` or `false`. `1` and `0` are accepted too.

## The types

| Type | Extra fields | What it records |
| --- | --- | --- |
| `outcome` | `passed`, optional `group` | Whether the customer got the right result, from the system of record. One per task and run. |
| `reply` | `passed` | Whether the agent's reply said the right thing. |
| `eval` | `agent`, `passed` | One agent's own test on its own step. |
| `handoff` | `from`, `to`, `fields` (object), `required` (list of names) | A note passed between agents. It is complete when every name in `required` is a key of `fields`, even when the value is zero or empty. |
| `action` | `name`, optional `final` | Something the agent did in the world. Mark the customer-facing action, such as the payment, with `"final": true`. |
| `baseline` | `passed` | The same task done by one agent alone, or by the old system. |
| `meta` | `format`, `version` | Optional first line: `{"type": "meta", "format": "trustlayer-trace", "version": 1}` |

## What each check reads

| Check | Lines it needs | How a row is made |
| --- | --- | --- |
| `passk` | `outcome` | One row per task and run. `group` comes from the outcome. |
| `effects` | `reply` and `outcome` | One row per task and run that has both. Said it is the reply, did it is the outcome. |
| `team` | `outcome` and at least one `eval` | One row per task and run. Every agent eval passed when all its `eval` lines passed. The handoff was complete when every `handoff` line was. Actions counts the `action` lines marked final. Baseline comes from `baseline` when the trace has any. |

`judge`, `drift` and `calibrate` read a CSV file, or flat JSON Lines with the CSV's columns as keys, not a trace. A `.jsonl` file whose first line has no `type` field is read as flat rows.

When a trace has more than one run of a task, rows for `effects` and `team` are named `task#run`, for example `T001#2`.

## Rules

- One `outcome` per task and run. Two is an error, because one of them would be silently ignored.
- A task and run with no `outcome` is left out of every check, and `trace validate` says how many.
- `trace validate` lists every broken line by number and exits with code 2. A valid trace exits with 0.

## A complete example

```json
{"type": "meta", "format": "trustlayer-trace", "version": 1}
{"type": "handoff", "task": "T001", "from": "intake", "to": "policy", "fields": {"id": "T001", "amount": 40, "pay_to": "card"}, "required": ["id", "amount", "refunded", "pay_to"]}
{"type": "eval", "task": "T001", "agent": "intake", "passed": true}
{"type": "eval", "task": "T001", "agent": "policy", "passed": true}
{"type": "action", "task": "T001", "name": "refund.pay", "final": true}
{"type": "action", "task": "T001", "name": "refund.pay", "final": true}
{"type": "eval", "task": "T001", "agent": "payout", "passed": true}
{"type": "outcome", "task": "T001", "passed": false}
```

Every agent passed its own test. The note left out `refunded`, and the refund was paid twice. The customer got the wrong result.
