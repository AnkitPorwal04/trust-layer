# Usage sharing and privacy

## The short version

- The checks never send anything. `check.py` and the edition scripts open no network connection, on any setting. You can read that in the code and confirm it with a firewall.
- Usage sharing is a **separate, opt-in** feature in `telemetry.py`. It is **off by default**. It sends nothing unless you turn it on and run it yourself.
- It carries **no personal data**: no file paths, no results, no numbers, no user name, no account, no IP collected on purpose. Only a random install id, the tool version, the Python version, the operating system family, which check ran, and the time.

## Why it is built this way, and the law

Running code on other people's machines that reports back is only lawful when it is honest and has a lawful basis. Different places word this differently (the GDPR in Europe, the ePrivacy rules, the CCPA and CPRA in California, the DPDP Act in India), but they share the same spine:

1. **Transparency.** People are told it exists, what it collects, and where it goes. That is this document, and the `status` command prints the exact event before anything is sent.
2. **A lawful basis.** The cleanest basis for a developer tool is **consent**, so sharing is opt-in. It stays off until a person turns it on, and turning it on asks them to confirm.
3. **Data minimization.** Only what a usage count needs, and no more. An IP address can be personal data, so the design does not collect or store one; if a server records one in a log, that log must be covered by the privacy notice and kept to a minimum.
4. **Honoring choice.** The `DO_NOT_TRACK=1` environment variable turns sharing off even when it was enabled. `disable` turns it off and deletes the install id.
5. **Not required.** The tool works in full with sharing off. Nothing is withheld.

This is the honest way to learn how many people use the tool. Hidden tracking, or tracking a person cannot see or refuse, is not lawful under these rules and is not built here.

## What is actually collected

```json
{
 "event": "check",
 "check": "passk",
 "version": "0.2.0",
 "python": "3.12",
 "os": "Linux",
 "install_id": "a random hex string made on your machine",
 "ts": "2026-12-16T18:00:00+00:00"
}
```

The install id is a random value with no link to you, your machine's identifiers, or your network. It lets a count tell a returning user from a new one without knowing who either is.

## If you run the collector

If you set `TRUSTLAYER_ANALYTICS_URL` to a server you control, read these before you turn it on for real users:

- Publish a privacy notice on that server that matches this document, with who you are and how to contact you.
- Keep request logs short, and either do not store IP addresses or say in the notice that you do and why, with a short retention.
- Offer a way to ask for deletion. The install id is the handle for that.
- Prefer a privacy-respecting, cookie-free analytics service over building your own, and keep it off any page or tool until the person has agreed.

None of this is legal advice. For a product you sell, have a professional review the notice for the places your users live.

## The simplest lawful stats, with no sending at all

Most of "how many people use it" needs no telemetry and no consent, because the platforms already count it for you:

- **Clones and unique cloners, visitors and referrers** from the repository's traffic (kept forever in the companion stats repository).
- **Stars and forks** over time.
- **Download counts** once the tool is published on PyPI.
- A voluntary **"share your pass^k"** thread in Discussions, where people post their own numbers because they want to.

These are the numbers to showcase first. Sharing adds the one thing they cannot: how often the tool is actually run.
