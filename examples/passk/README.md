# Check repeatability before a release

Copy [release-gate.yml](release-gate.yml) to `.github/workflows/` in a repository
with [check.py](../../check.py) at its root. The workflow checks a committed
`runs.csv` on pull requests or manual runs. To block merges, make the
`pass-three` check required on the release branch.

Run the same agent version at least three times per task, starting each attempt
from a clean state. Use a stable task ID and the same success criterion each
time. Record every attempt, including failures, in `runs.csv` at the repo root:

```csv
task,run,passed
lookup,1,1
lookup,2,1
lookup,3,1
summary,1,1
summary,2,0
summary,3,1
```

Run the check locally before committing:

```sh
python3 check.py passk runs.csv --k 3 --bar 0.70 --gate
```

Here only lookup passes all three runs, so pass^3 is 50% and the gate fails.
Change the failed run to a pass to try the passing case (100%). Replace the
example with fresh measurements for each release candidate. The workflow
checks the CSV and does not run the agent itself.
