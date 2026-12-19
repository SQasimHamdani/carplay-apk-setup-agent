"""Weekly check that the real releases still look the way fetch expects. Needs the network, so it is off unless CANARY=1.

It reads release metadata and the small SHA256SUMS file only. It never downloads an APK.
"""
import json
import os

import pytest

from panelctl.apps import APPS
from panelctl.fetch import API, http_open, parse_hashes

pytestmark = pytest.mark.skipif(os.environ.get("CANARY") != "1", reason="network check; set CANARY=1")


@pytest.mark.parametrize("name", list(APPS))
def test_latest_release_has_one_apk_and_a_matching_hash_entry(name):
    listing = json.loads(http_open(API.format(repo=APPS[name]["repo"]), limit=2_000_000).decode("utf-8"))
    release = next(r for r in listing if not r.get("draft"))
    assets = {a["name"]: a["browser_download_url"] for a in release["assets"]}
    apks = [n for n in assets if n.lower().endswith(".apk")]
    assert len(apks) == 1, f"{name}: expected one APK, found {apks}"
    sums = next(url for n, url in assets.items() if n.upper().startswith("SHA256SUMS"))
    assert apks[0] in parse_hashes(http_open(sums, limit=1_000_000).decode("utf-8"))
