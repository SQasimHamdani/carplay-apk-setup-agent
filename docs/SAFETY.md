# Safety, privacy and legal notes

- **Park first.** Set everything up while stopped. Projection screens can distract; this project adds nothing for use while driving.
- **Third-party apps.** DiPlay and DiAuto are made by someone else. This project downloads them from their official GitHub releases and checks the file against the hash the release publishes.
  That detects damage or swapping in transit; it does not audit the app. You decide whether to trust it.
- **DiPlay's own warning.** Its README says it is not Apple-certified and bundles an experimental accessory identity recovered from public firmware, which is extractable,
  and that acceptance after future iOS updates is unresolved. Those matters belong to its author. Read them yourself before installing.
- **What panelctl can touch.** Only a short list of read-only commands, installing or removing the approved apps, launching DiPlay, and connecting or pairing over Wi-Fi to an address on your local network. It cannot root, flash, reset or disable anything. Every change shows a plan first and needs `--yes`.
- **What it reads and shares.** Brand, model, Android version, screen size, processor type and which projection apps are installed. Never your serial number, accounts, location, Wi-Fi or contacts. Nothing is uploaded automatically.
- **GitHub token (optional).** If `GH_TOKEN` or `GITHUB_TOKEN` is set, `fetch` sends it to `api.github.com` only, never to a download host, and never saves or prints it.
  It is not needed; it only raises GitHub's hourly request limit.
- **Warranty.** Installing apps can void a panel or car warranty or cause odd behaviour. Use at your own risk. Uninstall with `python panelctl.py uninstall diplay`.
- **Not affiliated.** Not affiliated with or endorsed by Apple, BYD, Google, or the authors of DiPlay and DiAuto. "CarPlay" and "iPhone" are trademarks of Apple Inc.; "Android" and "Android Auto" belong to Google.
- Not legal, safety or professional advice.
