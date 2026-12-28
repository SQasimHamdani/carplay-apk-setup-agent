"""Stop before installing an app whose native code cannot run on the panel (many cheap panels run 32-bit userland).
Fake APKs are small zip files made here; the panel is a pretend Honda (made-up values)."""
import io
import json
import zipfile

import pytest

from panelctl import cli
from panelctl.apkcheck import abi_problem, native_abis
from panelctl.detect import detect
from panelctl.fetch import sha256

from test_cli import CIVIC, car, fake_adb_and_dirs, make_runner  # noqa: F401  (fixtures are reused)


def apk(*abis, extra=()):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        z.writestr("AndroidManifest.xml", "x")
        for name in abis:
            z.writestr(f"lib/{name}/libnative.so", "x")
        for name in extra:
            z.writestr(name, "x")
    return buffer.getvalue()


def write(tmp_path, data, name="a.apk"):
    path = tmp_path / name
    path.write_bytes(data)
    return path


def test_native_abis_reads_the_lib_folders(tmp_path):
    assert native_abis(write(tmp_path, apk("arm64-v8a", "armeabi-v7a"))) == {"arm64-v8a", "armeabi-v7a"}
    assert native_abis(write(tmp_path, apk())) == set()  # no native code: runs anywhere
    assert native_abis(write(tmp_path, b"not a zip")) is None  # unknown: do not guess


@pytest.mark.parametrize("apk_abis,panel,blocked", [
    ({"arm64-v8a"}, ["arm64-v8a", "armeabi-v7a", "armeabi"], False),
    ({"armeabi-v7a"}, ["arm64-v8a", "armeabi-v7a"], False),   # 64-bit panels also run 32-bit code
    ({"arm64-v8a"}, ["armeabi-v7a", "armeabi"], True),        # 32-bit panel, 64-bit-only app
    ({"arm64-v8a", "armeabi-v7a"}, ["armeabi-v7a"], False),
    ({"x86_64"}, ["arm64-v8a"], True),
    (set(), ["armeabi-v7a"], False),
    (None, ["armeabi-v7a"], False),
    ({"arm64-v8a"}, [], False),                                # panel list unknown: let adb decide
])
def test_abi_problem(apk_abis, panel, blocked):
    assert bool(abi_problem(apk_abis, panel, "DiPlay")) is blocked


def test_the_message_names_both_sides_in_plain_words():
    text = abi_problem({"arm64-v8a"}, ["armeabi-v7a", "armeabi"], "DiPlay")
    assert "arm64-v8a" in text and "armeabi-v7a" in text and "32-bit" in text and "Nothing was changed" in text


def test_detect_reads_the_abi_list(monkeypatch):
    monkeypatch.setitem(CIVIC, "ro.product.cpu.abilist", "armeabi-v7a,armeabi")
    info = detect(cli.Adb(make_runner()("x")))
    assert info["abis"] == ["armeabi-v7a", "armeabi"]


def _opener(data):
    def opener(url):
        if "api.github.com" in url:
            return json.dumps([{"tag_name": "v1", "prerelease": False, "assets": [
                {"name": "DiPlay-1.0.apk", "browser_download_url": "https://github.com/x/y/releases/download/v1/DiPlay-1.0.apk"},
                {"name": "SHA256SUMS.txt", "browser_download_url": "https://github.com/x/y/releases/download/v1/SHA256SUMS.txt"}]}]).encode()
        if url.endswith("SHA256SUMS.txt"):
            return f"{sha256(data)}  DiPlay-1.0.apk\n".encode()
        return data
    return opener


def test_auto_stops_before_installing_a_64_bit_only_app_on_a_32_bit_panel(monkeypatch, capsys):
    monkeypatch.setitem(CIVIC, "ro.product.cpu.abilist", "armeabi-v7a,armeabi")
    log = []
    assert cli.main(["auto", "--yes"], make_runner(log=log), _opener(apk("arm64-v8a"))) == 1
    err = capsys.readouterr().err
    assert "32-bit" in err and "Nothing was changed" in err
    assert not any("install" in a for a in log) and not any("grant" in a for a in log)


def test_auto_installs_when_the_panel_can_run_the_app(monkeypatch):
    monkeypatch.setitem(CIVIC, "ro.product.cpu.abilist", "arm64-v8a,armeabi-v7a,armeabi")
    log = []
    assert cli.main(["auto", "--yes"], make_runner(log=log), _opener(apk("arm64-v8a"))) == 0
    assert any("install" in a for a in log)


def test_auto_installs_when_the_panel_list_is_unknown():
    log = []  # no abilist reported by this panel: adb itself decides, and explains a failure
    assert cli.main(["auto", "--yes"], make_runner(log=log), _opener(apk("arm64-v8a"))) == 0
    assert any("install" in a for a in log)


def test_the_install_command_checks_too(monkeypatch, tmp_path, capsys):
    monkeypatch.setitem(CIVIC, "ro.product.cpu.abilist", "armeabi-v7a")
    path = write(tmp_path / "downloads", apk("arm64-v8a"), "a.apk")
    log = []
    assert cli.main(["install", str(path), "--trust-unverified", "--yes"], make_runner(log=log)) == 1
    assert "32-bit" in capsys.readouterr().err
    assert not any("install" in a for a in log)


def test_a_32_bit_panel_without_a_list_is_still_caught(monkeypatch, capsys):
    monkeypatch.setitem(CIVIC, "ro.product.cpu.abi", "armeabi-v7a")
    assert cli.main(["auto", "--yes"], make_runner(), _opener(apk("arm64-v8a"))) == 1
    assert "32-bit" in capsys.readouterr().err


def test_a_32_bit_only_app_is_not_blocked_on_a_64_bit_panel_without_a_list():
    assert cli.main(["auto", "--yes"], make_runner(), _opener(apk("armeabi-v7a"))) == 0
