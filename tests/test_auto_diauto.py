"""`auto --app diauto` on a pretend Honda panel (made-up data). DiAuto is an Android Auto receiver: its flow
differs from DiPlay's (an Android phone, pairing in the car's Bluetooth settings), so the guidance must differ too."""
import json

import pytest

from panelctl import cli
from panelctl.adb import AdbError
from panelctl.fetch import sha256

from test_cli import CIVIC, car, fake_adb_and_dirs, make_runner  # noqa: F401  (fixtures are reused)

APK = b"PK-fake-diauto-apk"
ZIP = b"PK-fake-source-zip"
PKG = "com.andrerinas.headunitrevived"
BASE = "https://github.com/x/y/releases/download/v0.3.13/"


def opener(url):
    if "api.github.com" in url:
        names = ["DiAuto-v0.3.13-source.zip", "DiAuto-v0.3.13.apk", "SHA256SUMS.txt"]
        return json.dumps([{"tag_name": "v0.3.13", "prerelease": False,
                            "assets": [{"name": n, "browser_download_url": BASE + n} for n in names]}]).encode()
    if url.endswith("SHA256SUMS.txt"):
        return (f"{sha256(APK)}  DiAuto-v0.3.13.apk\n{sha256(ZIP)}  DiAuto-v0.3.13-source.zip\n").encode()
    return ZIP if url.endswith(".zip") else APK


def test_plan_names_diauto_and_changes_nothing(capsys, tmp_path):
    log = []
    assert cli.main(["auto", "--app", "diauto"], make_runner(log=log), opener) == 0
    out = capsys.readouterr().out
    assert "DiAuto" in out and "DiPlay" not in out and "--yes" in out
    assert "BYD" in out  # its author's tested scope is stated before anything is installed
    assert not list((tmp_path / "downloads").glob("*")) and not log


def test_auto_installs_only_the_diauto_apk_and_grants_only_to_its_package(capsys, tmp_path):
    log = []
    assert cli.main(["auto", "--app", "diauto", "--yes"], make_runner(log=log), opener) == 0
    assert (tmp_path / "downloads" / "DiAuto-v0.3.13.apk").read_bytes() == APK
    assert not (tmp_path / "downloads" / "DiAuto-v0.3.13-source.zip").exists()
    grants = [a for a in log if "grant" in a]
    assert grants and all(a[-2] == PKG for a in grants)
    assert "android.permission.RECORD_AUDIO" in [a[-1] for a in grants]
    assert any("monkey" in a and PKG in a for a in log)


def test_the_finishing_steps_are_diauto_s_not_diplay_s(capsys):
    assert cli.main(["auto", "--app", "diauto", "--yes"], make_runner(), opener) == 0
    out = capsys.readouterr().out
    assert "iPhone" not in out and "Trust" not in out
    assert "Android Auto" in out and "Bluetooth settings" in out and "overlay" in out.lower()


def test_diplay_keeps_its_own_finishing_steps(capsys):
    def diplay_opener(url):
        if "api.github.com" in url:
            return json.dumps([{"tag_name": "v1", "assets": [
                {"name": "DiPlay-1.0.apk", "browser_download_url": BASE + "DiPlay-1.0.apk"},
                {"name": "SHA256SUMS.txt", "browser_download_url": BASE + "SHA256SUMS.txt"}]}]).encode()
        if url.endswith("SHA256SUMS.txt"):
            return f"{sha256(APK)}  DiPlay-1.0.apk\n".encode()
        return APK
    assert cli.main(["auto", "--yes"], make_runner(), diplay_opener) == 0
    out = capsys.readouterr().out
    assert "iPhone" in out and "Bluetooth settings" not in out


def test_a_key_mismatch_on_diauto_names_the_known_causes(capsys):
    def factory(path):
        base = make_runner()(path)

        def run(args):
            if "install" in list(args):
                raise AdbError("Failure [INSTALL_FAILED_UPDATE_INCOMPATIBLE]")
            return base(args)
        return run
    assert cli.main(["auto", "--app", "diauto", "--yes"], factory, opener) == 1
    err = capsys.readouterr().err
    assert "different key" in err and "private preview" in err and "Open Headunit" in err
    assert "BYD phone app" in err  # DiAuto's guide: do not remove the official BYD phone app


def test_the_old_android_message_does_not_name_the_wrong_app(capsys, monkeypatch):
    def factory(path):
        base = make_runner()(path)

        def run(args):
            if "install" in list(args):
                raise AdbError("Failure [INSTALL_FAILED_OLDER_SDK]")
            return base(args)
        return run
    assert cli.main(["auto", "--app", "diauto", "--yes"], factory, opener) == 1
    assert "DiPlay" not in capsys.readouterr().err
