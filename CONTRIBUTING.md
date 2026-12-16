# Contributing

Thank you for looking. Three kinds of help are welcome.

## A number does not reproduce

Open an issue with the command you ran, the output, your operating system and `python3 --version`. Every number in an edition is meant to come out the same on every machine, so this is always a bug.

## A new check or a fix to `check.py`

1. Standard library only. No install step, no API key.
2. Python 3.10 or newer, on Windows, Mac and Linux.
3. Add a test in `tests/test_check.py`. `python3 -m unittest discover -s tests` must pass.
4. Open a pull request that says what the check answers in one sentence.

## A change to an edition

Edition folders are frozen once the article is published. `python3 <script>.py --check` compares the output with `published.json`, and CI fails if they differ. If you find a mistake in the method, open an issue first so the article can be corrected too.

## Run everything locally

```bash
python3 -m unittest discover -s tests
for d in editions/tl-*/; do (cd "$d" && python3 *.py --check) || echo "FAILED $d"; done
```
