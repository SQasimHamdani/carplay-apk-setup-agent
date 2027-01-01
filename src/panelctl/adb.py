"""A narrow wrapper around the adb program.

Only a short list of commands can run. Anything else raises PolicyError before adb is even started,
so an instruction typed or injected elsewhere cannot make this tool change the unit in other ways.
"""
from __future__ import annotations

import ipaddress
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Callable, Optional, Sequence

PACKAGE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z0-9_]+)+$")
PROPERTY = re.compile(r"^[a-z][a-z0-9._]*$")
SERIAL = re.compile(r"^[A-Za-z0-9._:\-]+$")
TIMEOUT = 120
PAIR_CODE = re.compile(r"^[0-9]{6}$")
ADDRESS = re.compile(r"^([0-9]{1,3}(?:\.[0-9]{1,3}){3})(?::([0-9]{1,5}))?\Z")
DEFAULT_ADB_PORT = 5555
# A panel being set up is on the same local network. Public addresses, this computer and names are never contacted.
LOCAL_NETWORKS = tuple(ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16"))
NOT_PREFIXED = ("devices", "version", "start-server", "connect", "disconnect", "pair")
REPORT_DIR_ON_PANEL = "/sdcard/Download/DiPlay"
REPORT_NAME = re.compile(r"^DiPlay[A-Za-z0-9._\-]*\.txt$")

# Permissions the approved apps document needing. Nothing else can be granted through this tool.
GRANTABLE = (
    "android.permission.RECORD_AUDIO",
    "android.permission.POST_NOTIFICATIONS",
    "android.permission.ACCESS_FINE_LOCATION",
    "android.permission.ACCESS_COARSE_LOCATION",
    "android.permission.BLUETOOTH_CONNECT",
    "android.permission.BLUETOOTH_SCAN",
    "android.permission.BLUETOOTH_ADVERTISE",
    "android.permission.NEARBY_WIFI_DEVICES",
)


class PolicyError(Exception):
    """The command is not on the allowed list."""


class AdbError(Exception):
    """adb is missing, or it failed."""


def panel_address(text: str) -> str:
    """``text`` as ``ip:port`` if it is an address on a local network, otherwise PolicyError."""
    match = ADDRESS.match(text)
    if match:
        port = int(match.group(2)) if match.group(2) is not None else DEFAULT_ADB_PORT
        try:
            ip = ipaddress.ip_address(match.group(1))
        except ValueError:
            ip = None
        if ip is not None and 0 < port < 65536 and any(ip in network for network in LOCAL_NETWORKS):
            return f"{ip}:{port}"
    raise PolicyError("give the panel's address on your local network, like 192.168.43.1 or 192.168.43.1:5555")


def _is_panel_address(text: str) -> bool:
    try:
        return panel_address(text) == text
    except PolicyError:
        return False


def _shell_allowed(rest: Sequence[str], packages: Sequence[str]) -> bool:
    if rest[:1] == ["getprop"]:
        return len(rest) == 2 and bool(PROPERTY.match(rest[1]))
    if list(rest) in (["wm", "size"], ["wm", "density"], ["pm", "list", "packages"], ["pm", "list", "packages", "-3"],
                      ["pm", "list", "features"]):
        return True
    if list(rest) == ["ls", "-t", REPORT_DIR_ON_PANEL]:  # list DiPlay's own report folder, newest first
        return True
    if rest[:2] == ["pm", "grant"] and len(rest) == 4:
        return rest[2] in packages and rest[3] in GRANTABLE
    if rest[:2] == ["pm", "path"] or rest[:2] == ["dumpsys", "package"]:
        return len(rest) == 3 and bool(PACKAGE.match(rest[2]))
    if rest[:2] == ["monkey", "-p"] and len(rest) == 6:
        return rest[2] in packages and rest[3:] == ["-c", "android.intent.category.LAUNCHER", "1"]
    return False


def check_policy(args: Sequence[str], packages: Sequence[str] = (), apk_dir: Optional[Path] = None,
                 report_dir: Optional[Path] = None) -> None:
    """Raise PolicyError unless ``args`` (without any -s serial prefix) is an allowed adb command."""
    args = list(args)
    ok = False
    if args in (["devices", "-l"], ["version"], ["start-server"]):
        ok = True
    elif args[:1] in (["connect"], ["disconnect"]) and len(args) == 2:
        ok = _is_panel_address(args[1])  # one panel on the local network; a bare "disconnect" would drop everything
    elif args[:1] == ["pair"] and len(args) == 3:
        ok = _is_panel_address(args[1]) and bool(PAIR_CODE.match(args[2]))
    elif args[:1] == ["shell"] and len(args) > 1:
        ok = _shell_allowed(args[1:], packages)
    elif args[:2] == ["install", "-r"] and len(args) == 3:
        path = Path(args[2])
        ok = path.suffix == ".apk" and (apk_dir is None or apk_dir.resolve() in path.resolve().parents)
    elif args[:1] == ["uninstall"] and len(args) == 2:
        ok = args[1] in packages
    elif args[:1] == ["pull"] and len(args) == 3 and report_dir is not None:
        # Only DiPlay's own diagnostic report files, only into the reports folder.
        source, target = args[1], Path(args[2])
        name = source.rsplit("/", 1)[-1]
        ok = (source == f"{REPORT_DIR_ON_PANEL}/{name}" and bool(REPORT_NAME.match(name))
              and report_dir.resolve() in target.resolve().parents)
    if not ok:
        shown = 2 if args[:1] == ["pair"] else 3  # never repeat a pairing code back
        raise PolicyError("adb " + " ".join(args[:shown]) + (" ..." if len(args) > shown else "") + " is not an allowed command")


def find_adb(explicit: Optional[str] = None, base: Optional[Path] = None) -> Optional[str]:
    """The adb program: the given path, a ``platform-tools`` folder next to this repo, or the PATH."""
    if explicit:
        return explicit if Path(explicit).is_file() else None
    exe = "adb.exe" if os.name == "nt" else "adb"
    if base is not None:
        local = base / "platform-tools" / exe
        if local.is_file():
            return str(local)
    return shutil.which("adb")


Runner = Callable[[Sequence[str]], str]


def subprocess_runner(adb_path: str) -> Runner:
    def run(args: Sequence[str]) -> str:
        try:
            done = subprocess.run([adb_path, *args], capture_output=True, text=True, timeout=TIMEOUT)
        except (OSError, subprocess.TimeoutExpired) as problem:
            raise AdbError(f"could not run adb: {problem}") from None
        if done.returncode != 0:
            raise AdbError((done.stderr or done.stdout).strip() or f"adb exited with {done.returncode}")
        return done.stdout

    return run


class Adb:
    """Runs allowed adb commands through ``runner`` (a real adb, or a fake one in tests)."""

    def __init__(self, runner: Runner, serial: Optional[str] = None, packages: Sequence[str] = (),
                 apk_dir: Optional[Path] = None, report_dir: Optional[Path] = None):
        if serial is not None and not SERIAL.match(serial):
            raise PolicyError("the device name has unexpected characters")
        self._runner, self.serial, self.packages, self.apk_dir = runner, serial, tuple(packages), apk_dir
        self.report_dir = report_dir

    def run(self, *args: str) -> str:
        check_policy(args, self.packages, self.apk_dir, self.report_dir)
        prefix = ["-s", self.serial] if self.serial and args[0] not in NOT_PREFIXED else []
        return self._runner([*prefix, *args])

    def prop(self, key: str) -> str:
        return self.run("shell", "getprop", key).strip()

    def devices(self) -> list[tuple[str, str]]:
        """(serial, state) for each device adb lists; state is 'device', 'unauthorized' or 'offline'."""
        lines = self.run("devices", "-l").splitlines()
        # adb may print "* daemon not running ..." lines first when it has to start its server: rows start after the header.
        header = next((i for i, line in enumerate(lines) if line.strip().startswith("List of devices")), -1)
        found = []
        for line in lines[header + 1:]:
            parts = line.strip().split(None, 1)
            if len(parts) < 2 or parts[0].startswith("*"):
                continue
            state = "no permissions" if parts[1].startswith("no permissions") else parts[1].split()[0]
            found.append((parts[0], state))
        return found
