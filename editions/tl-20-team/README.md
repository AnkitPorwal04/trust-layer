# The Trust Layer, edition 20
## Every Agent Passed. The Team Failed.

A seeded simulation of a three agent refund team. Intake reads the ticket and writes a handoff note, policy works out the refund from the note, payout pays it. Each agent is graded by its own eval, against what it was handed. The team is graded on the one thing the customer sees: the right amount, to the right place, exactly once.

The same 200 tickets, with the same agent mistakes, run five ways: the plain team, with a handoff contract, with a contract and an idempotency key, one agent doing all three jobs, and one agent with the key. Then all five again on 100 other seeds.

```bash
git clone https://github.com/anupsahoo/trust-layer
cd trust-layer/editions/tl-20-team
python3 team.py                       # on Windows: python team.py
python3 team.py --show seam           # or key, or baseline
```

Standard library only, same numbers everywhere. The agents are plain Python with error rates chosen by the author, named at the top of `team.py`. They decide who wins, so change them and rerun.

A payment sent again after a timeout is another agent call. A payment attempt that failed moves no money, so it is not counted as a payment. The double payments are a retry problem: the one agent pays the same 22 twice until it gets the key too.

On your own team, from the repo root: `python3 check.py team samples/team.csv`, then swap in your log. `tickets.csv` here has that shape.

The key is a set in memory, to keep the example to one file. In a real system it lives with the payment provider or in your database. The contract checks that every field is present, not that it is true.

`python3 team.py --check` fails if the published numbers stop coming out of the code.
