"""Download an approved app from its official GitHub release and check its SHA-256."""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import urlparse

from .apps import ALLOWED_HOSTS, APPS

# The list, not /releases/latest: that endpoint hides pre-releases, and DiPlay publishes only pre-releases.
API = "https://api.github.com/repos/{repo}/releases?per_page=10"
MAX_APK_BYTES = 300 * 1024 * 1024
HASH_LINE = re.compile(r"^([0-9a-fA-F]{64})\s+\*?(.+)$")

Opener = Callable[[str], bytes]


class FetchError(Exception):
    pass


def _check_url(url: str) -> None:
    parts = urlparse(url)
    if parts.scheme != "https" or parts.hostname not in ALLOWED_HOSTS:
        raise FetchError(f"refusing to download from {parts.hostname or url}")


def accept_for(url: str) -> str:
    """The API wants a JSON Accept header (anything else is a 415 error); file downloads want binary."""
    return "application/vnd.github+json" if urlparse(url).hostname == "api.github.com" else "application/octet-stream"


def _guarded_opener():
    import urllib.request

    class Guard(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            _check_url(newurl)  # every hop must stay on an allowed host, before it is contacted
            return super().redirect_request(req, fp, code, msg, headers, newurl)

    return urllib.request.build_opener(Guard)


def _github_token() -> Optional[str]:
    return os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or None


def _request(url: str, token: Optional[str]):
    import urllib.request

    request = urllib.request.Request(url, headers={"User-Agent": "panelctl", "Accept": accept_for(url)})
    if token and urlparse(url).hostname == "api.github.com":
        # "Unredirected": urllib does not copy this header to wherever a redirect points.
        request.add_unredirected_header("Authorization", f"Bearer {token}")
    return request


def _rate_limit_message(problem) -> Optional[str]:
    """A plain explanation when GitHub refused because of its request limit, otherwise None."""
    headers = problem.headers or {}
    limited = problem.code in (403, 429) and (
        headers.get("x-ratelimit-remaining") == "0" or headers.get("retry-after") or "rate limit" in str(problem.reason).lower())
    if not limited:
        return None
    wait = "a while (up to an hour)"
    reset = headers.get("x-ratelimit-reset", "")
    if reset.isdigit():
        wait = f"about {max(1, round((int(reset) - time.time()) / 60))} minutes"
    return (f"GitHub's hourly limit for requests from this network has been reached (without a token, everyone sharing your "
            f"internet address counts together). Wait {wait} and run it again, or set GITHUB_TOKEN to a token of your own.")


def http_open(url: str, limit: int = MAX_APK_BYTES) -> bytes:
    import urllib.error

    _check_url(url)
    token = _github_token()
    try:
        try:
            response = _guarded_opener().open(_request(url, token), timeout=60)
        except urllib.error.HTTPError as problem:
            if not (problem.code == 401 and token):
                raise
            response = _guarded_opener().open(_request(url, None), timeout=60)  # a stale token: try without it
        with response:
            data = response.read(limit + 1)
    except FetchError:
        raise
    except urllib.error.HTTPError as problem:
        raise FetchError(_rate_limit_message(problem) or f"download failed: {problem}") from None
    except OSError as problem:
        raise FetchError(f"download failed: {problem}") from None
    if len(data) > limit:
        raise FetchError("download is larger than expected; refusing it")
    return data


def parse_hashes(text: str) -> dict[str, str]:
    """Map file name to lower-case SHA-256 from a SHA256SUMS-style file."""
    hashes = {}
    for line in text.splitlines():
        match = HASH_LINE.match(line.strip())
        if match:
            hashes[Path(match.group(2)).name] = match.group(1).lower()
    return hashes


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def fetch_app(name: str, out_dir: Path, opener: Opener = http_open) -> dict:
    """Download the newest release APK of an approved app and verify it. Returns a record of what was saved."""
    if name not in APPS:
        raise FetchError(f"unknown app {name!r}; choose from {', '.join(APPS)}")
    repo = APPS[name]["repo"]
    try:
        listing = json.loads(opener(API.format(repo=repo)).decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise FetchError("the release information was not understood") from None
    if not isinstance(listing, list):
        raise FetchError("the release information was not understood")
    release = next((r for r in listing if isinstance(r, dict) and not r.get("draft")), None)  # newest first
    if release is None:
        raise FetchError("no published release was found")
    assets = {asset.get("name"): asset.get("browser_download_url") for asset in release.get("assets", [])}
    apks = sorted(n for n in assets if isinstance(n, str) and n.lower().endswith(".apk"))
    if len(apks) != 1:
        raise FetchError(f"expected exactly one APK in the latest release, found {len(apks)}")
    apk_name = apks[0]
    if Path(apk_name).name != apk_name:
        raise FetchError("unexpected file name in the release")
    sums_url = next((assets[n] for n in assets if isinstance(n, str) and n.upper().startswith("SHA256SUMS")), None)
    if not sums_url:
        raise FetchError("the release has no SHA256SUMS file, so the download cannot be checked")
    expected = parse_hashes(opener(sums_url).decode("utf-8", "replace")).get(apk_name)
    if not expected:
        raise FetchError(f"SHA256SUMS does not list {apk_name}")
    data = opener(assets[apk_name])
    actual = sha256(data)
    if actual != expected:
        raise FetchError("the downloaded file does not match its published SHA-256; it was not saved")
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / apk_name
    target.write_bytes(data)
    record = {"app": name, "file": apk_name, "version": release.get("tag_name"), "sha256": actual,
              "prerelease": bool(release.get("prerelease")),
              "source": f"https://github.com/{repo}/releases/tag/{release.get('tag_name')}"}
    (out_dir / (apk_name + ".verified.json")).write_text(json.dumps(record, indent=2) + "\n", encoding="ascii")
    return record


def verified_record(apk: Path) -> Optional[dict]:
    """The record written by fetch_app, if the APK on disk still matches it."""
    sidecar = apk.with_name(apk.name + ".verified.json")
    if not (apk.is_file() and sidecar.is_file()):
        return None
    try:
        record = json.loads(sidecar.read_text(encoding="ascii"))
    except (OSError, ValueError):
        return None
    return record if record.get("sha256") == sha256(apk.read_bytes()) else None
