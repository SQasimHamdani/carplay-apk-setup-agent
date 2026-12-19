# Contributing

The most useful contribution is a **real result from a real car**: open a *Panel report* issue, or add a file to `panels/` based on `panels/_template.json`.
Mark `verified: true` only if you tested it yourself; say `untested` for what you did not try. Never include serial numbers, passwords or locations.

Code: stdlib-only Python 3.9+. Run `python -m pytest -q`. Any new command that changes the panel must show a plan first and need `--yes`,
and any new `adb` command must be added to the allowed list in `src/panelctl/adb.py` with tests for what it must refuse. Do not add APKs, keys or certificates to the repo.
Be respectful: see the [Code of Conduct](CODE_OF_CONDUCT.md).
