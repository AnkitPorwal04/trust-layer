# Governance

## In one line

Anyone may propose a change. The maintainer reviews and merges. Automated checks decide most of what is acceptable, so the rules are visible and the same for everyone.

## Roles

- **Users** run the checks. They file issues and ask questions in Discussions.
- **Contributors** send pull requests. Anyone becomes one by opening a pull request that passes the gate and the review.
- **Maintainer** is Anup Sahoo, listed in [CODEOWNERS](.github/CODEOWNERS). The maintainer reviews every change, decides what is in scope, cuts releases, and holds the final say.

## How a change is decided

1. Open an issue first for anything new, so the idea can be discussed before code is written. Small fixes can go straight to a pull request.
2. Open a pull request that closes that issue. It must pass every check in [CONTRIBUTING.md](CONTRIBUTING.md).
3. The maintainer reviews it. Review looks at whether the change fits the project's scope, keeps the standard-library-only rule, and comes with a test.
4. When the checks pass and the maintainer approves, the change is squashed into `main`.

## What stays true

- Standard library only. No dependencies, no install step, no network.
- One check answers one question. Every number is locked by a test.
- Edition folders are frozen once their article is published.
- Breaking changes to `check.py`'s output or flags wait for a new minor version and are noted in the release.

## Releases

The maintainer tags a release when a batch of changes is ready. Release tags cannot be moved or deleted. Each release says what changed and credits the people whose pull requests are in it.

## Changing this document

Governance changes the same way the code does: a pull request, reviewed by the maintainer.
