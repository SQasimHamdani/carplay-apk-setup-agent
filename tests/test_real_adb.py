"""The Wi-Fi commands run with a real adb program against a pretend panel on this computer's local-network address.

Off unless REAL_ADB=1 (GitHub's Ubuntu runners have adb). Pairing success cannot be imitated (it needs adb's encrypted
pairing protocol), so only the pairing failure path runs against the real program.
"""
import os
import shutil
import socket
import subprocess

import pytest

import fake_panel
from panelctl import cli
from panelctl.adb import panel_address

pytestmark = pytest.mark.skipif(os.environ.get("REAL_ADB") != "1", reason="needs a real adb; set REAL_ADB=1")


def local_address():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        probe.connect(("10.255.255.255", 1))  # sends nothing; only picks the interface
        return probe.getsockname()[0]


@pytest.fixture
def adb(monkeypatch):
    path = shutil.which("adb")
    assert path, "REAL_ADB=1 but adb is not on the PATH"
    monkeypatch.setenv("ANDROID_ADB_SERVER_PORT", "5199")  # our own adb server, not one already running
    yield path
    subprocess.run([path, "kill-server"], capture_output=True, timeout=30)


def test_connect_detect_disconnect_with_a_real_adb(adb, capsys):
    server, port = fake_panel.start(local_address())
    address = panel_address(f"{local_address()}:{port}")
    try:
        assert cli.main(["connect", address, "--adb", adb]) == 0, capsys.readouterr().err
        assert f"Connected to {address}" in capsys.readouterr().out
        assert cli.main(["connect", address, "--adb", adb]) == 0  # "already connected"
        assert cli.main(["doctor", "--serial", address, "--adb", adb, "--wait", "10"]) == 0, capsys.readouterr().err
        capsys.readouterr()
        assert cli.main(["detect", "--serial", address, "--adb", adb]) == 0, capsys.readouterr().err
        out = capsys.readouterr().out
        assert "model: Civic" in out and "screen: 1024x600" in out
        assert cli.main(["disconnect", address, "--adb", adb]) == 0, capsys.readouterr().err
        assert cli.main(["disconnect", address, "--adb", adb]) == 1  # no longer connected
    finally:
        server.close()


def closed_port():
    with socket.socket() as spare:
        spare.bind((local_address(), 0))
        return spare.getsockname()[1]


def test_nothing_listening_is_reported_as_a_failure(adb, capsys):
    assert cli.main(["connect", f"{local_address()}:{closed_port()}", "--adb", adb]) == 1
    assert "could not connect" in capsys.readouterr().err


def test_pairing_with_nothing_listening_fails_plainly(adb, capsys):
    assert cli.main(["pair", f"{local_address()}:{closed_port()}", "123456", "--adb", adb]) == 1
    assert "pairing failed" in capsys.readouterr().err
