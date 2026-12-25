# carplay-apk-setup-agent

[![CI](https://github.com/SQasimHamdani/carplay-apk-setup-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/SQasimHamdani/carplay-apk-setup-agent/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue)

**Get Apple CarPlay running on your car's Android screen with almost no effort: clone this repo, hand it to an AI assistant, plug in your laptop, and it does the setup.**
It is a guided installer for the community apps [DiPlay](https://github.com/shihabal3amri/DiPlay) (CarPlay) and [DiAuto](https://github.com/shihabal3amri/DiAuto) (Android Auto),
with a safe command-line tool (`panelctl`), a step-by-step playbook that an assistant follows, and a growing record of which car panels work.

> **Status: first release (v0.1.0).** Tested so far against a simulated panel and the real DiPlay and DiAuto releases. Real-car results are welcome (see [Contributing](#contributing)).
> Not affiliated with or endorsed by Apple, BYD, Google or the DiPlay/DiAuto authors. "CarPlay" and "iPhone" are trademarks of Apple Inc.

## Vision

Many cars and aftermarket head units have an Android screen but no CarPlay, wired or wireless. A community app, DiPlay, can add it, but setting it up on an unfamiliar panel
means unlocking developer options, finding the right cable, installing the right file, and fixing odd problems such as a pink picture. Most owners give up.

This project aims to make that a single guided conversation. An AI assistant reads [`AGENTS.md`](AGENTS.md), asks a few plain questions, and drives a safe tool that downloads the
official app, checks it, installs it, grants its permissions and opens it. The person only does what a person must: plug in the phone and tap "Trust".

Good looks like: one command, no unexpected changes to the panel, honest messages when a panel cannot be helped, and each real result added to a shared record.

What it will **not** do: root or flash a panel, bypass a seller's locks, run any command outside a short allowed list, bundle any app or Apple key, or encourage use while driving.

## Quick start (with an AI assistant)

1. Install [Python](https://www.python.org/downloads/) 3.9 or newer and clone this repo: `git clone https://github.com/SQasimHamdani/carplay-apk-setup-agent.git`
2. Open the folder in an AI coding assistant such as **Claude Code** (from Anthropic), **Antigravity** (from Google) or any assistant that can read files and run commands, and say:
   **"Read AGENTS.md and set up CarPlay on my car's Android panel."** (`CLAUDE.md` and `GEMINI.md` already point those assistants at the playbook.)
3. Park the car, connect the laptop to the panel's USB data port with a data cable, and follow the assistant. That is all.

Prefer it as an installable skill? `python panelctl.py install-skill --dest YOUR_ASSISTANT_SKILLS_FOLDER` (add `--yes` to write it); the skill points the assistant at this playbook.
For Claude Code the folder is `~/.claude/skills`. On Windows, use `py` instead of `python` if `python` is not found.

## Quick start (by yourself)

```bash
python panelctl.py auto
python panelctl.py auto --yes
```

The first command only shows the plan. The second downloads adb if needed, waits up to 60 seconds for the panel (tap **Always allow** on its screen), reads the panel,
saves a list of its apps, downloads and verifies DiPlay, installs it, grants the permissions it documents and opens it. Then plug in the iPhone with a USB data cable.

For Android Auto on a BYD DiLink panel use `auto --app diauto` instead (it needs an Android phone, not an iPhone, and prints DiAuto's own finishing steps).

No cable to the laptop? Put the verified file on a USB drive for the panel's own file manager:

```bash
python panelctl.py stick E:\
```

## Commands

| Command | What it does |
|---|---|
| `auto [--app diplay\|diauto] [--yes]` | The whole job in one go. Shows a plan until `--yes`. |
| `connect ADDRESS`, `pair ADDRESS:PORT CODE`, `disconnect ADDRESS` | Reach the panel over Wi-Fi when its USB ports cannot be used. Local-network addresses only. |
| `doctor [--wait N]` | Checks adb and that one panel is connected and authorised. |
| `detect` | Android version, screen, processor, installed projection apps, and what to expect. |
| `report` | A summary with no serial number or personal data, for a panel report. |
| `fetch diplay` | Downloads the newest official release and checks its SHA-256. |
| `install [--yes]` | Installs the verified file (an update keeps settings). |
| `status` | Is it installed, which version, which permissions. |
| `diagnose [REPORT.txt] [--from-panel]` | Reads a DiPlay diagnostic report (or fetches the newest from the panel) and explains the cause, citing the DiPlay issue where its author diagnosed it. |
| `launch`, `uninstall [--yes]` | Open or remove an approved app. |
| `backup` | Saves the list of installed apps. |
| `stick DRIVE` | Puts the verified APK and instructions on a USB drive. |
| `get-adb [--yes]` | Downloads Google's platform-tools. |
| `profiles`, `apps` | Known panel results; the apps this tool may handle. |
| `install-skill --dest FOLDER` | Installs this project as an assistant skill. |

## How it works, and how it stays safe

- `panelctl` talks to the panel only through a short **allowed list** of adb commands (read a few properties, list packages, install or remove an approved app, grant a documented permission, open the app, connect to a local-network address). Anything else is refused before adb starts. There is no root, flashing, reset or arbitrary shell.
- Apps come only from the **official GitHub releases** of the approved projects, over HTTPS from allowed hosts, and the file must match the SHA-256 list published in that release. That detects damage or swapping in transit; it does not prove the app is safe.
- Every change shows a plan first and needs `--yes`. Installs are updates in place, so settings survive.
- It collects only brand, model, Android version, screen size, processor and installed projection apps. Never serial numbers, accounts, location or Wi-Fi details. Nothing is uploaded.
- Read [docs/SAFETY.md](docs/SAFETY.md). DiPlay's own README says it is not Apple-certified and bundles an experimental accessory identity recovered from public firmware; its legal and future status are its author's, and this project ships none of it.

## Guides

[No-cable path](docs/GUIDE.md) · [Connecting a laptop](docs/CONNECTING.md) · [Troubleshooting (pink screen, stutter, wireless)](docs/TROUBLESHOOTING.md) · [Safety and legal notes](docs/SAFETY.md) · [Known panels](panels/)

## Honest limits

- A panel's firmware decides whether apps can be installed. Some panels block it, hide developer options or lock them with a password; this project does not bypass that.
- DiPlay targets BYD cars. Other cars are unsupported by its author; some work (a Suzuki Swift over USB has been reported). Android Auto via DiAuto is untested outside BYD.
- Wireless often fails where the car keeps Bluetooth for itself. Wired is the realistic first goal.
- A future iPhone or app update can break it. Use at your own risk; not legal or safety advice.

## Roadmap and future vision

Done so far: safe adb wrapper, verified downloads (checked end to end against the real DiPlay release), one-command setup, plain-language install-failure messages, playbook, skill, profiles,
a weekly check that DiPlay's and DiAuto's release layout still works with `fetch`, connecting over Wi-Fi (checked against a real adb program and a pretend panel, not yet on a real one), and `diagnose`, which turns DiPlay's own published diagnoses (slow hardware decoder behind green or pink pictures, a panel that refuses the iPhone's Bluetooth service, wireless music speed swings) into a plain answer from a saved report.

Where this is going, in order of value:
1. **Real results.** The project is only as good as its panel record. A tester programme and an easy way to turn a `report` into a verified profile, so a beginner can see "my car, my panel: worked, here is how".
2. **No-cable setups.** Confirm Wi-Fi connecting on real panels, and a clear, tested path for panels that block installs.
3. **Smarter fixes.** Turn confirmed fixes (pink screen, stutter, wireless blockers) into steps the assistant applies by panel profile, each noted as confirmed or reported.
4. **More people can use it.** Guides in Urdu, Arabic and other languages checked by native speakers, starting where these panels are common.
5. **More apps, same rules.** Other approved projection apps, only when they have official releases with published hashes.
6. **More assistants.** Skill and playbook packaging for other agent tools.

Always: no bypassing locks, no bundled apps or keys, honest "unverified" labels, and a plan before every change.

## Contributing

The best contribution is a real result: open a **Panel report** issue or add a file to [`panels/`](panels/). See [CONTRIBUTING.md](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md).

## Licence

[MIT](LICENSE). DiPlay (GPL-3.0) and DiAuto (AGPL-3.0) are separate projects by their authors; no part of them is included here.
