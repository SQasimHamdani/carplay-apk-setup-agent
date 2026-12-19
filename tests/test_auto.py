"""The one-command flow, run against a fake adb and fake downloads for a pretend Honda Civic panel (made-up data)."""
import io
import json
import zipfile

import pytest

from panelctl import cli
from panelctl.adb import PolicyError, check_policy
from panelctl.fetch import FetchError, sha256
from panelctl.tools import install_platform_tools, platform_tools_url

from test_cli import CIVIC, car, fake_adb_and_dirs, make_runner  # noqa: F401  (fixtures are reused)

APK = b"PK-fake-apk"
PKG = ("com.shihab.diplay",)


def opener(url):
    if "api.github.com" in url:
        return json.dumps([{"tag_name": "v1", "prerelease": True, "assets": [
            {"name": "DiPlay-1.0.apk", "browser_download_url": "https://github.com/x/y/releases/download/v1/DiPlay-1.0.apk"},
            {"name": "SHA256SUMS.txt", "browser_download_url": "https://github.com/x/y/releases/download/v1/SHA256SUMS.txt"},
        ]}]).encode()
    if url.endswith("SHA256SUMS.txt"):
        return f"{sha256(APK)}  DiPlay-1.0.apk\n".encode()
    return APK


def test_auto_without_yes_changes_nothing(capsys, tmp_path):
    log = []
    assert cli.main(["auto"], make_runner(log=log), opener) == 0
    out = capsys.readouterr().out
    assert "Plan" in out and "--yes" in out
    assert not list((tmp_path / "downloads").glob("*")) and not log


def test_auto_yes_does_the_whole_job(capsys, tmp_path):
    log = []
    assert cli.main(["auto", "--yes"], make_runner(log=log), opener) == 0
    out = capsys.readouterr().out
    assert "pre-release" in out and "Installed." in out and "USB DATA port" in out and "checksum verified" in out
    assert (tmp_path / "downloads" / "DiPlay-1.0.apk").read_bytes() == APK
    assert list((tmp_path / "backups").glob("packages-*.txt"))
    assert any(a[-3:-1] == ["install", "-r"] or ("install" in a and "-r" in a) for a in log)
    granted = [a[-1] for a in log if "grant" in a]
    assert "android.permission.RECORD_AUDIO" in granted and "android.permission.ACCESS_FINE_LOCATION" in granted
    assert "android.permission.NEARBY_WIFI_DEVICES" not in granted  # Android 9 does not know it
    assert any("monkey" in a for a in log)


def test_auto_stops_on_an_old_android(monkeypatch, capsys, tmp_path):
    monkeypatch.setitem(CIVIC, "ro.build.version.sdk", "22")
    assert cli.main(["auto", "--yes"], make_runner(), opener) == 1
    assert "too old" in capsys.readouterr().err
    assert not list((tmp_path / "downloads").glob("*"))


def test_a_bad_download_stops_before_installing(capsys):
    def bad(url):
        return b"tampered" if url.endswith(".apk") else opener(url)
    log = []
    assert cli.main(["auto", "--yes"], make_runner(log=log), bad) == 1
    assert "does not match" in capsys.readouterr().err
    assert not any("install" in a for a in log)


def test_waiting_for_the_panel(monkeypatch):
    states = iter(["List of devices attached\n", "List of devices attached\nCIVIC001 unauthorized\n",
                   "List of devices attached\nCIVIC001 device\n"])
    last = ["List of devices attached\nCIVIC001 device\n"]

    def factory(path):
        def run(args):
            if list(args)[:1] == ["devices"]:
                return next(states, last[0])
            return ""
        return run
    args = cli._parser().parse_args(["doctor", "--wait", "10"])
    assert not isinstance(cli._connect(args, factory, sleep=lambda s: None), int)


def test_status_reads_version_and_permissions(capsys):
    def factory(path):
        def run(args):
            args = list(args)
            if args[:1] == ["-s"]:
                args = args[2:]
            if args[:1] == ["devices"]:
                return "List of devices attached\nCIVIC001 device\n"
            if args[:3] == ["shell", "pm", "list"]:
                return "package:com.shihab.diplay\n"
            if args[:2] == ["shell", "dumpsys"]:
                return "versionName=0.2.22\n  android.permission.RECORD_AUDIO: granted=true\n  android.permission.CAMERA: granted=false\n"
            return ""
        return run
    assert cli.main(["status"], factory) == 0
    out = capsys.readouterr().out
    assert "0.2.22" in out and "RECORD_AUDIO" in out and "CAMERA" not in out


def test_stick_copies_the_verified_apk(tmp_path, capsys):
    drive = tmp_path / "usb"
    drive.mkdir()
    assert cli.main(["stick", str(drive)], opener=opener) == 0
    assert (drive / "CarPlay-setup" / "DiPlay-1.0.apk").read_bytes() == APK
    assert "DATA port" in (drive / "CarPlay-setup" / "README.txt").read_text()
    assert cli.main(["stick", str(tmp_path / "missing")], opener=opener) == 1


def test_install_skill_writes_the_repo_path(tmp_path, capsys):
    assert cli.main(["install-skill", "--dest", str(tmp_path / "skills")]) == 0
    assert not (tmp_path / "skills").exists()
    assert cli.main(["install-skill", "--dest", str(tmp_path / "skills"), "--yes"]) == 0
    text = (tmp_path / "skills" / "carplay-apk-setup" / "SKILL.md").read_text(encoding="utf-8")
    assert text.startswith("---\nname: carplay-apk-setup") and "{{REPO_PATH}}" not in text and "AGENTS.md" in text


def test_only_documented_permissions_can_be_granted():
    check_policy(["shell", "pm", "grant", "com.shihab.diplay", "android.permission.RECORD_AUDIO"], PKG)
    for bad in (["android.permission.WRITE_SECURE_SETTINGS"], ["android.permission.READ_SMS"]):
        with pytest.raises(PolicyError):
            check_policy(["shell", "pm", "grant", "com.shihab.diplay", *bad], PKG)
    with pytest.raises(PolicyError):
        check_policy(["shell", "pm", "grant", "com.other.app", "android.permission.RECORD_AUDIO"], PKG)


def make_zip(names):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        for name in names:
            z.writestr(name, b"adb")
    return buffer.getvalue()


def test_platform_tools_are_unpacked(tmp_path):
    exe = install_platform_tools(tmp_path, lambda url: make_zip(["platform-tools/adb", "platform-tools/x.so"]), "Linux")
    assert exe == (tmp_path / "platform-tools" / "adb").resolve()
    assert platform_tools_url("Windows").endswith("windows.zip")


@pytest.mark.parametrize("names", [["platform-tools/adb", "../evil.txt"], ["/abs/evil"], ["other/adb"]])
def test_unsafe_or_wrong_zips_are_refused(tmp_path, names):
    with pytest.raises(FetchError):
        install_platform_tools(tmp_path, lambda url: make_zip(names), "Linux")
    assert not (tmp_path.parent / "evil.txt").exists()


def test_adb_download_host_is_checked():
    from panelctl.tools import download
    for url in ("http://dl.google.com/x.zip", "https://evil.example/x.zip"):
        with pytest.raises(FetchError):
            download(url)
