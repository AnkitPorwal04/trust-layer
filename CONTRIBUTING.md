# Contributing

Thank you for looking. Three kinds of help are welcome.

## A number does not reproduce

Open an issue with the command you ran, the output, your operating system and `python3 --version`. Every number in an edition is meant to come out the same on every machine, so this is always a bug.

## A new check or a fix to `trustlayer_evals/`

1. Standard library only. No install step, no API key.
2. Python 3.10 or newer, on Windows, Mac and Linux.
3. Add a test in `tests/`, next to the tests for the part you changed (for example `tests/test_trace.py`).
   `python3 -m unittest discover -s tests` must pass.
4. Open a pull request that says what the check answers in one sentence.

## A change to an edition

Edition folders are frozen once the article is published. `python3 <script>.py --check` compares the output with `published.json`, and CI fails if they differ. If you find a mistake in the method, open an issue first so the article can be corrected too.

## Run everything locally

```bash
python3 -m unittest discover -s tests
for d in editions/tl-*/; do (cd "$d" && python3 *.py --check) || echo "FAILED $d"; done
```

## What a pull request has to pass

Nothing reaches `main` without all of these. The gate reads your pull request as files and never runs it.

| Checkpoint | What it looks for |
| --- | --- |
| linked-issue | The description says `Closes #N` for an open issue |
| size | At most 400 added lines and 12 files |
| file-types | Text files of known types, under 200 KB, no binaries, no links |
| protected-paths | Workflows, tooling, packaging and the license are changed by the maintainer only |
| frozen-editions | Edition folders are not touched |
| tests-with-code | A change to `trustlayer_evals/` comes with a change to its tests |
| no-new-dependencies | No requirements file, no setup script, no lock file |
| stdlib-only | Every import is in the Python standard library |
| no-network-no-exec | No sockets, HTTP, subprocess, `eval`, `exec` or file deletion |
| python-3.10 | Every Python file parses as Python 3.10 |
| style | No tabs, no trailing spaces, lines up to 130 characters |
| no-secrets | No added line looks like a key or a token |
| commit-messages | One author per commit, a first line of 1 to 100 characters |
| dco-signoff | Every commit carries a `Signed-off-by` line matching its author (`git commit -s`) |
| docs-for-flags | A new command line flag is in the README |
| CI, 9 runs | Every edition, its published numbers, the samples and the tests, on Windows, Mac and Linux with Python 3.10, 3.12 and 3.13 |
| The action, 3 runs | The GitHub Action on the same three systems |
| Review | Approval from the maintainer, after the last push, with every comment resolved |
| Branch | Up to date with `main`, merged as one squashed commit |

Workflows on a first pull request wait until the maintainer starts them.

Dependabot's pull requests that only move a GitHub Action to a new version skip linked-issue, protected-paths and
dco-signoff. Every other check still runs, and the review is still needed.

## Sign your commits (the DCO)

Commit with `git commit -s`. That adds one line:

```
Signed-off-by: Your Name <your@email.com>
```

Forgot it? `git rebase --signoff main` adds it to every commit on your branch; then `git push --force-with-lease`.

It means you wrote the change, or have the right to contribute it, under this project's license. The full text is in [.github/dco.txt](.github/dco.txt). This keeps the project's licensing clean so it can grow without anyone's ownership being unclear later.

## What your contribution covers

Your pull request changes the **code**. The written editions, the article text and the images are Anup Sahoo's, all rights reserved (see [NOTICE](NOTICE)), and are not changed through pull requests. "The Trust Layer" is a name, not part of the open-source license.
