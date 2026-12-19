import json

import pytest

from panelctl.fetch import FetchError, _check_url, fetch_app, parse_hashes, sha256, verified_record

APK = b"PK-fake-apk"


def release(apks=("App-1.0.apk",), sums=True):
    assets = [{"name": n, "browser_download_url": f"https://github.com/x/y/releases/download/v1/{n}"} for n in apks]
    if sums:
        assets.append({"name": "SHA256SUMS.txt", "browser_download_url": "https://github.com/x/y/releases/download/v1/SHA256SUMS.txt"})
    return json.dumps([{"tag_name": "v1", "prerelease": True, "draft": False, "assets": assets}]).encode()


def opener(files):
    return lambda url: files[url.rsplit("/", 1)[-1] if "api.github" not in url else "api"]


def test_download_is_verified_and_recorded(tmp_path):
    files = {"api": release(), "SHA256SUMS.txt": f"{sha256(APK)}  App-1.0.apk\n".encode(), "App-1.0.apk": APK}
    record = fetch_app("diplay", tmp_path, opener(files))
    assert record["sha256"] == sha256(APK) and record["version"] == "v1"
    assert verified_record(tmp_path / "App-1.0.apk") == record


def test_a_changed_file_is_no_longer_verified(tmp_path):
    files = {"api": release(), "SHA256SUMS.txt": f"{sha256(APK)}  App-1.0.apk\n".encode(), "App-1.0.apk": APK}
    fetch_app("diplay", tmp_path, opener(files))
    (tmp_path / "App-1.0.apk").write_bytes(b"tampered")
    assert verified_record(tmp_path / "App-1.0.apk") is None


def test_wrong_hash_saves_nothing(tmp_path):
    files = {"api": release(), "SHA256SUMS.txt": f"{'0' * 64}  App-1.0.apk\n".encode(), "App-1.0.apk": APK}
    with pytest.raises(FetchError, match="does not match"):
        fetch_app("diplay", tmp_path, opener(files))
    assert not list(tmp_path.glob("*"))


@pytest.mark.parametrize("kwargs", [{"sums": False}, {"apks": ()}, {"apks": ("a.apk", "b.apk")}, {"apks": ("../evil.apk",)}])
def test_unclear_releases_are_refused(tmp_path, kwargs):
    files = {"api": release(**kwargs), "SHA256SUMS.txt": b"", "a.apk": APK}
    with pytest.raises(FetchError):
        fetch_app("diplay", tmp_path, opener(files))


def test_unknown_app_and_hosts_are_refused(tmp_path):
    with pytest.raises(FetchError):
        fetch_app("anything", tmp_path, opener({}))
    for url in ("http://github.com/x", "https://evil.example/x", "https://github.com.evil.example/x"):
        with pytest.raises(FetchError):
            _check_url(url)
    _check_url("https://objects.githubusercontent.com/x")


def test_hash_file_formats():
    h = "a" * 64
    assert parse_hashes(f"{h}  one.apk\n{h.upper()} *dir/two.apk\nnot a hash line\n") == {"one.apk": h, "two.apk": h}


def test_drafts_are_skipped_and_prereleases_are_flagged(tmp_path):
    draft = {"tag_name": "v2", "draft": True, "assets": []}
    listing = json.loads(release())
    files = {"api": json.dumps([draft, *listing]).encode(), "SHA256SUMS.txt": f"{sha256(APK)}  App-1.0.apk\n".encode(),
             "App-1.0.apk": APK}
    record = fetch_app("diplay", tmp_path, opener(files))
    assert record["version"] == "v1" and record["prerelease"] is True


def test_an_unexpected_api_answer_is_refused(tmp_path):
    for body in (b"{}", b"[]", b"not json", b'[{"draft": true}]'):
        with pytest.raises(FetchError):
            fetch_app("diplay", tmp_path, lambda url, b=body: b)


def test_a_redirect_to_another_host_is_refused_before_it_is_contacted():
    import urllib.request
    from panelctl.fetch import _guarded_opener

    guard = next(h for h in _guarded_opener().handlers if isinstance(h, urllib.request.HTTPRedirectHandler))
    request = urllib.request.Request("https://github.com/x/y/releases/download/v1/a.apk")
    with pytest.raises(FetchError):
        guard.redirect_request(request, None, 302, "Found", {}, "https://evil.example/a.apk")
    guard.redirect_request(request, None, 302, "Found", {}, "https://release-assets.githubusercontent.com/a")


def test_the_api_gets_a_json_accept_header_and_downloads_get_binary():
    from panelctl.fetch import accept_for

    assert accept_for("https://api.github.com/repos/x/y/releases?per_page=10") == "application/vnd.github+json"
    assert accept_for("https://github.com/x/y/releases/download/v1/a.apk") == "application/octet-stream"
