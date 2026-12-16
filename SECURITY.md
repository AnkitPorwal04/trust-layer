# Security policy

## What this project is

The checks in this repository read a file of your own results and print numbers. They use the Python standard library only, run nothing, open no network connection, and write only where you tell them. There is no server and no account. That is a deliberate part of the design.

## Supported versions

Fixes land on `main` and in the next tagged release. The latest release is the supported one.

| Version | Supported |
| --- | --- |
| Latest release and `main` | Yes |
| Older tags | No, please upgrade |

## Reporting a vulnerability

Please do **not** open a public issue for a security problem.

Report it privately through GitHub: open the **Security** tab of this repository and choose **Report a vulnerability**. That sends a private advisory only the maintainer can see.

Include the version or commit, what an attacker could do, and the smallest steps that show it. You will get a first reply within five working days. If a fix is needed, you will be credited in the advisory and the release notes unless you ask not to be.

## What counts

In scope: anything in `check.py`, the edition scripts, the pull request gate, or the GitHub Action that lets a crafted input file run code, reach the network, read or write a file outside the one given, or leak a secret from a run.

Out of scope: a vulnerability only in one of this project's build or development dependencies that never affects someone running the published checks. Those are tracked as ordinary dependency updates.

## Dependencies

The published checks have no third-party dependencies. They use the Python standard library only, which is the smallest possible attack surface and the reason there is no `requirements.txt` or lock file.

The only outside code this repository uses is the set of GitHub Actions in its workflows. [Dependabot](.github/dependabot.yml) proposes an update when one of those actions releases a fix, grouped into a weekly pull request, and those updates follow the same gate and review as any other change.
