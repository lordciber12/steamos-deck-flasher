# Security policy

## Scope and status

SteamOS Deck Flasher 0.1.0 writes raw data to block devices, so safety bugs matter. It is a pre-release that has only been tested in simulation (see the README's [Verified vs NOT verified](README.md#verified-vs-not-verified)). Only the latest version on the default branch is supported.

Things we treat as security or safety bugs:

- A way to make the tool offer, or write to, the running system's disk or any disk the user did not confirm.
- Bypassing the typed confirmation, the EULA gate or the simulation default.
- A download that is not restricted to Valve's official image host over HTTPS (including through redirects).
- Command injection through device ids, partition paths, file names or URLs.
- Reporting a successful read-back verification when the data did not match.
- Any network traffic other than reading Valve's index and downloading the image.

Not vulnerabilities: the fact that Valve publishes no hash (the tool says so and cannot prove authenticity), or data loss after you confirmed the right device.

## Reporting

Please do **not** open a public issue for a vulnerability. Use GitHub's private vulnerability reporting for this repository ("Security" tab, "Report a vulnerability") if it is enabled. If it is not, open a public issue that says only that you have a security report and asks for a private contact, without details. TODO: the maintainer should add a contact address here and enable private reporting; none has been set up yet.

Please include the version, your OS, how you ran the tool (GUI or CLI, simulation or real) and the steps to reproduce. This is a volunteer project: there is no guaranteed response time.

## Design notes

The safety model is described in the README and in [docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md). The tool never elevates privileges, never asks for or stores passwords, and sends no telemetry.
