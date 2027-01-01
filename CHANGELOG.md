# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/); versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.5.1] - 2027-01-02
Found in a review with a fake adb (not tried on a real panel).
### Fixed
- When adb had to start its own server, its `* daemon ...` lines were read as devices, so the first command after `get-adb` could say "several devices are connected". Device rows are now read after the `List of devices attached` header only.
- The Linux `no permissions (...)` device state was read as the state `no`; it is now reported whole, with what to do (udev rule or plugdev group on Linux, USB driver on Windows).
- `install` with an APK outside the downloads folder printed a plan and "add --yes", then refused with a bare policy message. It now refuses first and says to copy the file into the downloads folder, naming it.
- If opening the app failed at the end of `auto`, the error hid the steps only a person can do. It now says to open the app by hand and still prints them.

## [0.5.0] - 2026-12-27
### Added
- `auto` and `install` look inside the APK before installing and compare its native-code folders with the panel's processor list (`ro.product.cpu.abilist`, read with the existing property allow-list). If the app has code only for processors the panel does not list, for example a 64-bit-only release on a 32-bit panel, they stop before changing anything and say so in plain words, instead of failing with an adb code. Nothing is guessed: an unreadable APK, no native code, or no processor list means adb decides as before, and a 64-bit panel without a list is never blocked.
- `detect` and `report` include the processor list.

## [0.4.0] - 2026-12-24
### Added
- `auto --app diauto`: the one-command setup now also installs DiAuto (Android Auto). It uses only DiAuto's published APK (not the source zip), grants the runtime permissions it documents to DiAuto's package only, and ends with DiAuto's own steps: an Android phone, pairing in the car's Bluetooth settings, the overlay permission, Connect phone or Connect with USB. It states that DiAuto's author tested only BYD DiLink 5.1 on Android 13. Not tried on a real panel.
- An install key mismatch on DiAuto now names its known causes (a private preview or the upstream Open Headunit app), says to export settings first, and not to remove the official BYD phone app.

### Changed
- CI runs macOS on Python 3.12 only (Ubuntu and Windows still run 3.9, 3.12 and 3.13). GitHub often had no macOS runner for hours, which stalled merges without any test running.

### Fixed
- The "Android too old" explanation no longer names DiPlay when the app is DiAuto.
- AGENTS.md said DiAuto could not be launched or removed; it has been able to since 0.2.0.

## [0.3.0] - 2026-12-22
### Added
- Connect over Wi-Fi: `connect ADDRESS`, `pair ADDRESS:PORT CODE` (Android 11 and newer) and `disconnect ADDRESS`, for panels whose USB ports cannot reach a laptop.
  Local-network addresses only, and `disconnect` always names one panel. A failed connection is reported as an error even when adb exits successfully, and pairing codes are never repeated back.
- A CI job that runs these commands with a real adb program against a pretend panel. Pairing success is not covered by it, and none of this has been tried on a real panel yet.

## [0.2.1] - 2026-12-22
### Fixed
- The weekly release layout check failed with `HTTP Error 403: rate limit exceeded`: it called GitHub without a token, so it shared the 60-requests-an-hour limit of its runner's address. The workflow now passes its own read-only token.
- `fetch` showed the same bare 403 to anyone on a shared internet connection. It now says that the request limit was reached and how long to wait, and uses `GH_TOKEN` or `GITHUB_TOKEN` if set (sent to the GitHub API only). A rejected token falls back to no token.

## [0.2.0] - 2026-12-19
### Added
- `panelctl diagnose`: reads a DiPlay diagnostic report (a file, or the newest one pulled from the panel) and explains the cause using diagnoses DiPlay's author has published:
  a slow hardware video decoder (flat green, pink or grey picture), a panel that refuses the iPhone's Bluetooth service (wireless cannot start), and wireless music speed swings from lost Wi-Fi packets.
  Each finding quotes scrubbed evidence lines and links the DiPlay issue it comes from. Checked against a real public report; a rule that wrongly fired on it was tightened and is now a must-not-fire test.
- Two new, strictly limited adb commands: list DiPlay's own report folder, and pull a `DiPlay*.txt` report from it into `reports/`.

## [0.1.0] - 2026-12-19
### Added
- `panelctl`: one-command setup (`auto`), safe adb wrapper with an allowed-command list, verified downloads, panel profiles, `status`, `stick`, `get-adb`, `install-skill`.
- An assistant playbook (`AGENTS.md`), an installable skill, and plain-language guides.
- DiAuto (Android Auto) can be fetched, launched, checked and removed; `auto` currently does DiPlay only.
- Plain-language explanations for common install failures (signature mismatch, blocked installs, old Android, no space).
- A weekly check that the real DiPlay and DiAuto releases still match what `fetch` expects.
- Tests against a fake adb and fake downloads, for a pretend Honda Civic and a pretend Honda City panel (made-up values). Tested so far on a simulated panel.
- A real download of DiPlay v0.2.22 was checked against its published SHA-256 (not an install).

### Fixed (found while building)
- DiPlay publishes only pre-releases, which GitHub's "latest release" address hides; `fetch` reads the release list instead and says when a release is a pre-release.
- The GitHub API rejected the download-style Accept header; the right header is now sent per address.
- Every redirect hop of a download is checked against the allowed hosts before it is contacted.
