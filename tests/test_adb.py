from pathlib import Path

import pytest

from panelctl.adb import Adb, PolicyError, check_policy

PKG = ("com.shihab.diplay",)


@pytest.mark.parametrize("args", [
    ["devices", "-l"],
    ["version"],
    ["shell", "getprop", "ro.product.model"],
    ["shell", "wm", "size"],
    ["shell", "pm", "list", "packages", "-3"],
    ["shell", "monkey", "-p", "com.shihab.diplay", "-c", "android.intent.category.LAUNCHER", "1"],
    ["uninstall", "com.shihab.diplay"],
])
def test_allowed_commands_pass(args):
    check_policy(args, PKG)


@pytest.mark.parametrize("args", [
    ["shell", "rm", "-rf", "/sdcard"],
    ["shell", "su", "-c", "id"],
    ["shell", "getprop", "ro.x; reboot"],
    ["shell", "getprop"],
    ["shell", "pm", "disable-user", "--user", "0", "com.android.systemui"],
    ["shell", "settings", "put", "global", "adb_enabled", "0"],
    ["shell", "monkey", "-p", "com.other.app", "-c", "android.intent.category.LAUNCHER", "1"],
    ["uninstall", "com.android.systemui"],
    ["reboot"],
    ["root"],
    ["push", "a", "/system/b"],
    ["install", "-r", "evil.txt"],
    ["install", "-g", "x.apk"],
    ["shell"],
    [],
])
def test_everything_else_is_refused(args):
    with pytest.raises(PolicyError):
        check_policy(args, PKG)


def test_install_only_from_the_downloads_folder(tmp_path):
    downloads = tmp_path / "downloads"
    downloads.mkdir()
    (downloads / "a.apk").write_bytes(b"x")
    check_policy(["install", "-r", str(downloads / "a.apk")], PKG, downloads)
    with pytest.raises(PolicyError):
        check_policy(["install", "-r", str(tmp_path / "other.apk")], PKG, downloads)
    with pytest.raises(PolicyError):
        check_policy(["install", "-r", str(downloads / ".." / "other.apk")], PKG, downloads)


def test_serial_is_added_and_checked():
    seen = []
    adb = Adb(lambda args: seen.append(list(args)) or "", "abc:5555", PKG)
    adb.run("shell", "wm", "size")
    assert seen == [["-s", "abc:5555", "shell", "wm", "size"]]
    with pytest.raises(PolicyError):
        Adb(lambda args: "", "abc; reboot", PKG)


def test_devices_are_parsed():
    out = "List of devices attached\nR58 device usb:1 model:X\nZZ unauthorized usb:2\n\n"
    assert Adb(lambda args: out).devices() == [("R58", "device"), ("ZZ", "unauthorized")]
