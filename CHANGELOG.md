# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/); versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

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
