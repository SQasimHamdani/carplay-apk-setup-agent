"""CLI tests against a fake adb that pretends to be a Honda Civic's or Honda City's Android panel (made-up values)."""
import json

import pytest

from panelctl import cli
from panelctl.fetch import sha256

APK = b"PK-fake-apk"

CIVIC = {
    "ro.product.model": "Civic", "ro.product.brand": "Honda", "ro.product.manufacturer": "Honda",
    "ro.build.version.sdk": "28", "ro.build.version.release": "9", "ro.product.cpu.abi": "arm64-v8a",
}


def make_runner(devices="List of devices attached\nCIVIC001 device usb:1\n", log=None):
    def factory(adb_path):
        def run(args):
            args = list(args)
            if log is not None:
                log.append(args)
            if args[:2] == ["-s", "CIVIC001"]:
                args = args[2:]
            if args[:1] == ["devices"]:
                return devices
            if args[:2] == ["shell", "getprop"]:
                return CIVIC.get(args[2], "") + "\n"
            if args[:3] == ["shell", "wm", "size"]:
                return "Physical size: 1024x600\n"
            if args[:3] == ["shell", "wm", "density"]:
                return "Physical density: 160\n"
            if args[:3] == ["shell", "pm", "list"]:
                return "package:com.example.maps\n"
            return ""
        return run
    return factory


@pytest.fixture(params=["Civic", "City"], autouse=True)
def car(request, monkeypatch):
    """Every CLI test runs once per pretend car. These are test values, not reports from real panels."""
    monkeypatch.setitem(CIVIC, "ro.product.model", request.param)
    return request.param


@pytest.fixture(autouse=True)
def fake_adb_and_dirs(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "find_adb", lambda explicit, base: "fake-adb")
    monkeypatch.setattr(cli, "DOWNLOADS", tmp_path / "downloads")
    monkeypatch.setattr(cli, "BACKUPS", tmp_path / "backups")
    (tmp_path / "downloads").mkdir()


def test_doctor_ok(capsys):
    assert cli.main(["doctor"], make_runner()) == 0
    assert "CIVIC001" in capsys.readouterr().out


def test_detect_describes_the_panel(capsys, car):
    assert cli.main(["detect"], make_runner()) == 0
    out = capsys.readouterr().out
    assert f"model: {car}" in out and "screen: 1024x600" in out and "Android 7.0 to 9" in out


def test_report_has_no_serial(capsys, car):
    assert cli.main(["report"], make_runner()) == 0
    out = capsys.readouterr().out
    assert f'"model": "{car}"' in out and "CIVIC001" not in out


@pytest.mark.parametrize("devices,words", [
    ("List of devices attached\n", "no device found"),
    ("List of devices attached\nCIVIC001 unauthorized usb:1\n", "tap Allow"),
    ("List of devices attached\nCIVIC001 offline\n", "replug"),
    ("List of devices attached\nCIVIC001 device\nOTHER device\n", "several devices"),
])
def test_connection_problems_are_explained(devices, words, capsys):
    assert cli.main(["doctor"], make_runner(devices)) == 1
    assert words in capsys.readouterr().err


def test_missing_adb_is_explained(monkeypatch, capsys):
    monkeypatch.setattr(cli, "find_adb", lambda explicit, base: None)
    assert cli.main(["doctor"], make_runner()) == 1
    assert "get-adb" in capsys.readouterr().err


def put_verified_apk(tmp_path):
    apk = tmp_path / "downloads" / "DiPlay-1.0.apk"
    apk.write_bytes(APK)
    (tmp_path / "downloads" / "DiPlay-1.0.apk.verified.json").write_text(
        json.dumps({"app": "diplay", "file": apk.name, "version": "v1", "sha256": sha256(APK)}), encoding="ascii")
    return apk


def test_install_shows_a_plan_until_yes(tmp_path, capsys):
    put_verified_apk(tmp_path)
    log = []
    assert cli.main(["install"], make_runner(log=log)) == 0
    assert "Nothing changed" in capsys.readouterr().out
    assert not any(a[:1] == ["install"] or a[2:3] == ["install"] for a in log)
    assert cli.main(["install", "--yes"], make_runner(log=log)) == 0
    assert any("install" in a and "-r" in a for a in log)


def test_unverified_apk_is_refused_unless_trusted(tmp_path, capsys):
    (tmp_path / "downloads" / "mine.apk").write_bytes(APK)
    assert cli.main(["install", str(tmp_path / "downloads" / "mine.apk"), "--yes"], make_runner()) == 1
    assert "no matching verification record" in capsys.readouterr().err
    assert cli.main(["install", str(tmp_path / "downloads" / "mine.apk"), "--trust-unverified", "--yes"], make_runner()) == 0


def test_apk_outside_downloads_is_refused(tmp_path, capsys):
    outside = tmp_path / "evil.apk"
    outside.write_bytes(APK)
    assert cli.main(["install", str(outside), "--trust-unverified", "--yes"], make_runner()) == 1
    assert "refused" in capsys.readouterr().err


def test_uninstall_needs_yes_and_launch_runs(capsys):
    log = []
    assert cli.main(["uninstall", "diplay"], make_runner(log=log)) == 0
    assert not any("uninstall" in a for a in log)
    assert cli.main(["uninstall", "diplay", "--yes"], make_runner(log=log)) == 0
    assert any(a[-2:] == ["uninstall", "com.shihab.diplay"] for a in log)
    assert cli.main(["launch", "diplay"], make_runner(log=log)) == 0


def test_diauto_can_be_launched_and_removed_by_its_documented_package():
    log = []
    assert cli.main(["launch", "diauto"], make_runner(log=log)) == 0
    assert cli.main(["uninstall", "diauto", "--yes"], make_runner(log=log)) == 0
    assert any("com.andrerinas.headunitrevived" in a for a in log)


@pytest.mark.parametrize("code,words", [
    ("INSTALL_FAILED_UPDATE_INCOMPATIBLE", "different key"),
    ("INSTALL_FAILED_USER_RESTRICTED", "blocks installing"),
    ("INSTALL_FAILED_OLDER_SDK", "too old"),
    ("INSTALL_FAILED_INSUFFICIENT_STORAGE", "out of storage"),
])
def test_install_failures_are_explained(code, words, tmp_path, capsys):
    from panelctl.adb import AdbError
    (tmp_path / "downloads" / "a.apk").write_bytes(APK)

    def factory(path):
        base = make_runner()(path)

        def run(args):
            if "install" in list(args):
                raise AdbError(f"Failure [{code}]")
            return base(args)
        return run
    assert cli.main(["install", str(tmp_path / "downloads" / "a.apk"), "--trust-unverified", "--yes"], factory) == 1
    assert words in capsys.readouterr().err


def test_backup_writes_a_file(tmp_path):
    assert cli.main(["backup"], make_runner()) == 0
    assert list((tmp_path / "backups").glob("packages-*.txt"))


def test_usage_errors_exit_64(capsys):
    assert cli.main(["install", "--nonsense"], make_runner()) == 64
    assert cli.main(["launch", "unknownapp"], make_runner()) == 64
    assert capsys.readouterr().err.startswith("error: ")


def test_apps_and_profiles_list(capsys):
    assert cli.main(["apps"]) == 0 and cli.main(["profiles"]) == 0
    out = capsys.readouterr().out
    assert "diplay" in out and "suzuki-swift-factory-unit" in out and "unverified report" in out
