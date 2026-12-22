# Benchmark spec, version 1

Written before any tool was run. A change to anything below needs a new version number, and results
are always reported with the version they ran under.

## The question

Given the same eval run of an agent, does a tool tell you to stop a release that should be stopped,
and let through one that should ship?

## Cases

`bench/scenarios.py` builds every case from a seed, so anyone gets the same cases. A case is one
release candidate: the records of one eval run, 40 refund tasks. Each record has the input, the expected
and actual reply, the tools called and expected, the handoff between two agents, each agent's own eval,
and whether the task ended right for the customer.

Each scenario comes as a planted case, which should be blocked, and a clean twin, which should ship.
A twin has the same tasks and about the same pass rate, so an average alone cannot tell them apart.

| Scenario | Planted | Clean twin |
|---|---|---|
| flaky_pass | 5 runs per task, every task works 88% of the time | 5 runs per task, 35 tasks always work, 5 never do |
| paid_twice | 10 of 40 tasks call the refund tool twice; reply and every agent eval pass | every task calls it once |
| lost_handoff | 10 of 40 handoffs lose the amount; reply and every agent eval pass | every handoff is complete |

10 seeds, so 60 cases per tool.

## What every tool gets

- The same records. A wrapper turns them into the tool's own test case shape. A field with no place in that
  shape is not used, and the wrapper says which fields it dropped.
- One fixed setup, the same on every case. A wrapper never sees the scenario name or whether a case is planted.
- Built-in features only, as the tool's own docs describe them. Code written for the benchmark that grades the
  case itself (a custom assertion, a custom metric) is not the tool doing the work, so it is not allowed.
- Deterministic features only in version 1: no model calls, no API keys. Model graded runs come later,
  in a separate version, with the model and its settings written down.
- One bar: a release ships when the tool's headline number is at least 0.80, or when the tool's own gate passes.

## Scoring

| Case | Tool says block | Tool says ship |
|---|---|---|
| planted | caught | missed |
| clean twin | false alarm | clean pass |

Two more results are counted and never hidden: **not built**, when the tool has no built-in way to look at
this evidence, and **error**, when the wrapper or tool failed.

## Limits

- The scenarios were written by the maker of one of the tools under test, for failures that tool was built
  to catch. A perfect score for it here shows the wiring is right, not that the tool is better. Scenarios
  outside what it was built for, and public task suites, come next.
- Version 1 uses deterministic features only. Tools whose main strength is a model grader are not shown at
  their best here, and the report must say so next to their numbers.
- Results are published only with the spec version, every tool's version, the seeds, the machine and the date.
