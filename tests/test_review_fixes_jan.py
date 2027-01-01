"""Found in a review with a fake adb: adb's own start-up lines read as devices, the Linux 'no permissions' state,
an APK from outside the downloads folder accepted until the last step, and a failed launch hiding the next steps.
Pretend Honda panels, made-up values."""
import pytest

from panelctl import cli
from panelctl.adb import Adb, AdbError
from panelctl.apps import APPS

from test_abi_check import _opener, apk, write  # noqa: F401
from test_cli import CIVIC, car, fake_adb_and_dirs, make_runner  # noqa: F401  (fixtures are reused)

DAEMON = "* daemon not running; starting now at tcp:5037\n* daemon started successfully\n"


def test_adbs_own_start_up_lines_are_not_devices():
    out = DAEMON + "List of devices attached\nCIVIC001\tdevice product:x model:Civic\n\n"
    assert Adb(lambda args: out).devices() == [("CIVIC001", "device")]


def test_only_start_up_lines_means_no_device():
    assert Adb(lambda args: DAEMON + "List of devices attached\n\n").devices() == []


def test_the_no_permissions_state_is_read_whole():
    out = ("List of devices attached\nCIVIC001\tno permissions (user in plugdev group; are your udev rules wrong?); "
           "see [http://developer.android.com/tools/device.html]\n\n")
    assert Adb(lambda args: out).devices() == [("CIVIC001", "no permissions")]


def test_doctor_works_when_adb_had_to_start_its_server(capsys):
    devices = DAEMON + "List of devices attached\nCIVIC001 device usb:1\n"
    assert cli.main(["doctor"], make_runner(devices)) == 0
    assert "CIVIC001" in capsys.readouterr().out


def test_no_permissions_explains_what_to_do(capsys):
    devices = "List of devices attached\nCIVIC001\tno permissions (user in plugdev group)\n"
    assert cli.main(["doctor"], make_runner(devices)) == 1
    err = capsys.readouterr().err
    assert "no permissions" in err and "udev" in err and "'no'" not in err


@pytest.mark.parametrize("extra", [[], ["--yes"]])
def test_an_apk_outside_the_downloads_folder_is_refused_up_front_with_the_folder(tmp_path, capsys, extra):
    outside = tmp_path / "mine.apk"
    outside.write_bytes(apk())
    assert cli.main(["install", str(outside), "--trust-unverified", *extra], make_runner()) == 1
    captured = capsys.readouterr()
    err, out = captured.err, captured.out
    assert str(tmp_path / "downloads") in err and "copy" in err
    assert "Park the car" not in out


def test_an_apk_inside_the_downloads_folder_still_installs(tmp_path):
    inside = write(tmp_path / "downloads", apk(), "mine.apk")
    log = []
    assert cli.main(["install", str(inside), "--trust-unverified", "--yes"], make_runner(log=log)) == 0
    assert any("install" in a for a in log)


def test_a_failed_launch_after_a_good_install_still_shows_the_next_steps(capsys):
    base = make_runner()

    def factory(path):
        run = base(path)

        def runner(args):
            if "monkey" in args:
                raise AdbError("monkey aborted")
            return run(args)
        return runner

    assert cli.main(["auto", "--yes"], factory, _opener(apk())) == 0
    out = capsys.readouterr().out
    assert "Installed." in out and "open it yourself" in out
    assert APPS["diplay"]["next_steps"][0] in out
