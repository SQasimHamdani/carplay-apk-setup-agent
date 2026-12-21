"""Connecting over Wi-Fi. Many panels' USB ports only take drives and phones, so a laptop cable does nothing there."""
import pytest

from panelctl import cli
from panelctl.adb import Adb, AdbError, PolicyError, check_policy, panel_address

from test_cli import car, fake_adb_and_dirs, make_runner  # noqa: F401  (fixtures reused)


@pytest.mark.parametrize("given,expected", [
    ("192.168.43.1", "192.168.43.1:5555"),
    ("10.0.0.7:37125", "10.0.0.7:37125"),
    ("172.16.0.2", "172.16.0.2:5555"),
    ("172.31.255.254:5555", "172.31.255.254:5555"),
    ("169.254.10.20", "169.254.10.20:5555"),
])
def test_local_network_addresses_are_accepted(given, expected):
    assert panel_address(given) == expected


@pytest.mark.parametrize("bad", [
    "8.8.8.8", "172.32.0.1", "192.169.1.1", "127.0.0.1", "0.0.0.0", "224.0.0.1", "panel.local", "example.com:5555",
    "192.168.1.5:0", "192.168.1.5:65536", "192.168.1.5:abc", "192.168.1.5:", "192.168.1", "192.168.1.5 ; reboot",
    "-H", "fe80::1", "", " 192.168.1.5", "192.168.1.5\n",
])
def test_anything_else_is_refused(bad):
    with pytest.raises(PolicyError):
        panel_address(bad)


def test_policy_allows_only_the_exact_wifi_commands():
    for good in (["connect", "192.168.1.5:5555"], ["disconnect", "192.168.1.5:5555"], ["pair", "192.168.1.5:37000", "123456"]):
        check_policy(good)
    for bad in (["connect", "8.8.8.8:5555"], ["connect", "192.168.1.5"], ["connect"], ["disconnect"],
                ["pair", "192.168.1.5:37000"], ["pair", "192.168.1.5:37000", "12345"], ["pair", "192.168.1.5:37000", "12345a"],
                ["pair", "8.8.8.8:37000", "123456"], ["tcpip", "5555"], ["connect", "192.168.1.5:5555", "extra"]):
        with pytest.raises(PolicyError):
            check_policy(bad)


def test_a_refused_pairing_command_does_not_echo_the_code():
    with pytest.raises(PolicyError) as caught:
        check_policy(["pair", "8.8.8.8:37000", "123456"])
    assert "123456" not in str(caught.value)


def test_wifi_commands_are_not_prefixed_with_a_device_name():
    seen = []
    Adb(lambda args: seen.append(list(args)) or "", serial="CIVIC001").run("connect", "192.168.1.5:5555")
    assert seen == [["connect", "192.168.1.5:5555"]]


# --- command line ---

def wifi_adb(answer, calls=None):
    def factory(adb_path):
        def run(args):
            if calls is not None:
                calls.append(list(args))
            if isinstance(answer, Exception):
                raise answer
            return answer
        return run
    return factory


@pytest.mark.parametrize("answer", ["connected to 192.168.43.1:5555\n", "already connected to 192.168.43.1:5555\n"])
def test_connect_succeeds_and_warns_to_switch_it_off(answer, capsys):
    calls = []
    assert cli.main(["connect", "192.168.43.1"], wifi_adb(answer, calls)) == 0
    assert calls == [["connect", "192.168.43.1:5555"]]
    out = capsys.readouterr().out
    assert "Connected to 192.168.43.1:5555" in out and "turn wireless debugging off" in out.lower() and out.isascii()


@pytest.mark.parametrize("answer", [
    # adb often exits successfully even when it did not connect, so the text decides.
    "failed to connect to '192.168.43.1:5555': Connection refused\n",
    "cannot connect to 192.168.43.1:5555: No route to host (113)\n",
    AdbError("failed to connect to 192.168.43.1:5555"),
])
def test_connect_failure_is_an_error_even_if_adb_says_ok(answer, capsys):
    assert cli.main(["connect", "192.168.43.1"], wifi_adb(answer)) == 1
    err = capsys.readouterr().err
    assert "could not connect" in err and "same Wi-Fi" in err


def test_connect_waiting_for_permission_says_to_tap_allow(capsys):
    assert cli.main(["connect", "192.168.43.1"], wifi_adb("failed to authenticate to 192.168.43.1:5555\n")) == 1
    assert "tap Allow" in capsys.readouterr().err


def test_connect_refuses_a_public_address_without_running_adb(capsys):
    calls = []
    assert cli.main(["connect", "8.8.8.8"], wifi_adb("connected to 8.8.8.8:5555", calls)) == 1
    assert calls == [] and "local network" in capsys.readouterr().err


def test_pair_then_says_how_to_connect(capsys):
    calls = []
    answer = "Successfully paired to 192.168.43.1:37000 [guid=adb-xyz]\n"
    assert cli.main(["pair", "192.168.43.1:37000", "123456"], wifi_adb(answer, calls)) == 0
    assert calls == [["pair", "192.168.43.1:37000", "123456"]]
    out = capsys.readouterr().out
    assert "connect 192.168.43.1:" in out and "123456" not in out


def test_pair_needs_the_port_shown_on_the_panel(capsys):
    assert cli.main(["pair", "192.168.43.1", "123456"], wifi_adb("")) == 64
    assert "port" in capsys.readouterr().err


def test_pair_failure_is_explained(capsys):
    assert cli.main(["pair", "192.168.43.1:37000", "000000"], wifi_adb("Failed: Wrong password or connection was dropped.\n")) == 1
    err = capsys.readouterr().err
    assert "pairing failed" in err and "000000" not in err


def test_disconnect_one_panel_only(capsys):
    calls = []
    assert cli.main(["disconnect", "192.168.43.1"], wifi_adb("disconnected 192.168.43.1:5555\n", calls)) == 0
    assert calls == [["disconnect", "192.168.43.1:5555"]]


def test_no_device_message_mentions_wifi(capsys):
    assert cli.main(["doctor"], make_runner("List of devices attached\n")) == 1
    assert "connect" in capsys.readouterr().err and "Wi-Fi" in cli.NO_DEVICE


def test_a_wireless_panel_works_with_the_other_commands(capsys):
    def factory(adb_path):
        inner = make_runner("List of devices attached\n192.168.43.1:5555 device product:x model:Civic\n")(adb_path)
        return lambda args: inner(list(args)[2:] if list(args)[:2] == ["-s", "192.168.43.1:5555"] else list(args))
    assert cli.main(["detect"], factory) == 0
    assert "screen: 1024x600" in capsys.readouterr().out
