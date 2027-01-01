"""Command line. Everything that changes the panel needs --yes; without it the command only shows its plan."""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Callable, Optional, Sequence

from . import __version__
from .adb import PAIR_CODE, Adb, AdbError, PolicyError, find_adb, panel_address, subprocess_runner
from .tools import install_platform_tools
from .apkcheck import abi_problem, native_abis
from .apps import APPS
from .detect import assess, detect
from .diagnose import MAX_BYTES, analyze, render as render_diagnosis
from .errors import explain
from .fetch import FetchError, fetch_app, http_open, verified_record
import shutil
from .profiles import ProfileError, load_profiles, match

ROOT = Path(__file__).resolve().parents[2]
PANELS = ROOT / "panels"
DOWNLOADS = ROOT / "downloads"
BACKUPS = ROOT / "backups"
REPORTS = ROOT / "reports"
USAGE_ERROR = 64
PACKAGES = tuple(app["package"] for app in APPS.values() if app["package"])
NO_ADB = ("adb was not found. Run 'python panelctl.py get-adb --yes' to download it, or pass --adb PATH. "
          "See docs/CONNECTING.md.")
NO_DEVICE = ("no device found. Check the cable (it must carry data), USB debugging on the panel and its USB mode. "
             "If the panel's USB ports only take drives and phones, use Wi-Fi: 'connect ADDRESS'. See docs/CONNECTING.md.")


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise _UsageError(message)


class _UsageError(Exception):
    pass


def _parser() -> argparse.ArgumentParser:
    parser = _Parser(prog="panelctl", description="Safe, step-by-step setup of phone projection on an Android car panel.")
    parser.add_argument("--version", action="version", version="%(prog)s " + __version__)
    commands = parser.add_subparsers(dest="command")

    def device_command(name, help_text, yes=False):
        sub = commands.add_parser(name, help=help_text)
        sub.add_argument("--adb", help="path to the adb program (default: platform-tools next to this repo, or PATH)")
        sub.add_argument("--serial", help="which device to use when several are connected")
        sub.add_argument("--wait", type=int, default=0, metavar="SECONDS",
                         help="wait this long for the panel to appear and be authorised")
        if yes:
            sub.add_argument("--yes", action="store_true", help="really do it (without this, only the plan is shown)")
        return sub

    device_command("doctor", "check that adb works and the panel is connected and authorised")
    device_command("detect", "read the panel's Android version, screen and processor; suggest what to expect")
    device_command("report", "print a privacy-safe summary to paste into a panel report")
    device_command("backup", "save the list of installed third-party apps to the backups folder")
    device_command("launch", "open an approved app on the panel").add_argument("app", choices=list(APPS))
    device_command("uninstall", "remove an approved app", yes=True).add_argument("app", choices=list(APPS))
    install = device_command("install", "install a downloaded, verified APK", yes=True)
    install.add_argument("apk", nargs="?", type=Path, help="APK inside the downloads folder (default: the verified one)")
    install.add_argument("--trust-unverified", action="store_true", help="install an APK that has no verification record")
    fetch = commands.add_parser("fetch", help="download an approved app from its official release and verify it")
    fetch.add_argument("app", choices=list(APPS))
    auto = device_command("auto", "do everything: check, back up, download, install, grant permissions, open the app", yes=True)
    auto.add_argument("--app", choices=list(APPS), default="diplay")
    device_command("status", "show whether the app is installed, its version and granted permissions").add_argument(
        "app", choices=list(APPS), nargs="?", default="diplay")
    diagnose = device_command("diagnose", "read a DiPlay diagnostic report and explain what is wrong")
    diagnose.add_argument("report", nargs="?", type=Path, help="a saved report (.txt); omit it and use --from-panel to fetch the newest")
    diagnose.add_argument("--from-panel", action="store_true", help="copy the newest report from the panel's Download/DiPlay folder")
    def wifi_command(name, help_text, address_help):
        sub = commands.add_parser(name, help=help_text)
        sub.add_argument("address", help=address_help)
        sub.add_argument("--adb", help="path to the adb program")
        return sub

    wifi_command("connect", "reach the panel over Wi-Fi instead of a cable", "the panel's address, like 192.168.43.1 or 192.168.43.1:5555")
    wifi_command("pair", "pair once with a panel that shows a Wi-Fi pairing code (Android 11 and newer)",
                 "the address and port in the panel's pairing window").add_argument("code", help="the 6-digit code on the panel")
    wifi_command("disconnect", "drop the Wi-Fi link to the panel", "the address used with connect")
    get_adb = commands.add_parser("get-adb", help="download Google's platform-tools (adb) next to this repo")
    get_adb.add_argument("--yes", action="store_true", help="really download it")
    stick = commands.add_parser("stick", help="put the verified APK and instructions on a USB drive (no laptop link needed)")
    stick.add_argument("destination", type=Path, help="the USB drive's folder, for example E:\\ or /Volumes/USB")
    stick.add_argument("--app", choices=list(APPS), default="diplay")
    skill = commands.add_parser("install-skill", help="install this project as an assistant skill")
    skill.add_argument("--dest", type=Path, required=True, help="your assistant's skills folder")
    skill.add_argument("--yes", action="store_true", help="really write the files")
    commands.add_parser("apps", help="list the apps this tool is allowed to handle")
    commands.add_parser("profiles", help="list panel profiles contributed so far")
    return parser


def _say(text: str = "") -> None:
    print(text)


def _fail(message: str, code: int = 1) -> int:
    print(f"error: {message}", file=sys.stderr)
    return code


def _connect(args, make_runner: Callable[[str], Callable], sleep: Callable[[float], None] = time.sleep) -> "Adb | int":
    path = find_adb(args.adb, ROOT)
    if not path:
        return _fail(NO_ADB)
    adb = Adb(make_runner(path), args.serial, PACKAGES, DOWNLOADS, REPORTS)
    waited = 0
    while True:
        devices = adb.devices()
        if args.serial:
            devices = [d for d in devices if d[0] == args.serial]
        if len(devices) == 1 and devices[0][1] == "device":
            break
        if waited >= getattr(args, "wait", 0) or len(devices) > 1:
            break
        sleep(2)
        waited += 2
    if not devices:
        return _fail(NO_DEVICE)
    if len(devices) > 1:
        return _fail("several devices are connected; pass --serial with one of: " + ", ".join(d[0] for d in devices))
    if devices[0][1] != "device":
        hints = {"unauthorized": "Look at the panel's screen and tap Allow on the USB debugging prompt (tick 'always allow').",
                 "no permissions": "On Linux, adb needs a udev rule for the panel (or to be run by a user in the plugdev group); "
                                   "see https://developer.android.com/tools/device. On Windows, install the panel's USB driver."}
        hint = hints.get(devices[0][1], "Unplug, replug and try again.")
        return _fail(f"the device is '{devices[0][1]}'. {hint}")
    return Adb(make_runner(path), devices[0][0], PACKAGES, DOWNLOADS, REPORTS)


def _wifi(args, make_runner: Callable[[str], Callable]) -> int:
    address = panel_address(args.address)
    if args.command == "pair":
        if ":" not in args.address:
            return _fail("include the port shown in the panel's pairing window, like 192.168.43.1:37000", USAGE_ERROR)
        if not PAIR_CODE.match(args.code):
            return _fail("the pairing code is the 6 digits shown on the panel", USAGE_ERROR)
    path = find_adb(args.adb, ROOT)
    if not path:
        return _fail(NO_ADB)
    adb = Adb(make_runner(path))
    words = [args.command, address] + ([args.code] if args.command == "pair" else [])
    try:
        answer = adb.run(*words)
    except AdbError as problem:
        answer = str(problem)
    lines = [line.strip() for line in answer.splitlines()]

    def said(*starts):
        return any(line.startswith(starts) for line in lines)

    if args.command == "disconnect":
        if not said("disconnected "):
            return _fail(f"could not disconnect {address}; it may not be connected")
        _say(f"Disconnected {address}.")
        return 0
    if args.command == "pair":
        if not said("Successfully paired to "):
            return _fail("pairing failed. Open the pairing window on the panel again: the code and port change each time.")
        _say(f"Paired. Now run: python panelctl.py connect {address.rsplit(':', 1)[0]}:PORT")
        _say("PORT is the one on the panel's main Wireless debugging screen, not the pairing window's.")
        return 0
    if said("failed to authenticate to "):
        return _fail("the panel is asking for permission: look at its screen, tap Allow (tick 'always allow'), then run connect again.")
    if not said("connected to ", "already connected to "):
        return _fail(f"could not connect to {address}. Check that the laptop and panel are on the same Wi-Fi or hotspot, that "
                     "wireless (network) debugging is on, and the port. See docs/CONNECTING.md.")
    _say(f"Connected to {address}. The other commands now work without a cable.")
    _say("When you are done, turn wireless debugging off on the panel: while it is on, others on the same network can try to connect.")
    return 0


def main(argv: Optional[Sequence[str]] = None, make_runner: Callable = subprocess_runner,
         opener: Callable = http_open) -> int:
    parser = _parser()
    try:
        args = parser.parse_args(argv)
    except _UsageError as problem:
        return _fail(str(problem), USAGE_ERROR)
    if args.command is None:
        parser.print_help()
        return 0
    try:
        return _dispatch(args, make_runner, opener)
    except PolicyError as problem:
        return _fail(f"refused: {problem}")
    except (AdbError, FetchError, ProfileError) as problem:
        return _fail(str(problem))


def _dispatch(args, make_runner, opener) -> int:
    if args.command == "apps":
        for name, app in APPS.items():
            _say(f"{name}: {app['title']}\n  source: https://github.com/{app['repo']}\n  {app['notes']}")
        return 0
    if args.command == "profiles":
        profiles = load_profiles(PANELS)
        for p in profiles:
            _say(f"{p['id']}: {p['brand']} {p['model']} | {p['app']} | wired {p['wired']}, wireless {p['wireless']}"
                 f" | {'verified' if p['verified'] else 'unverified report'}")
        return 0
    if args.command == "fetch":
        record = fetch_app(args.app, DOWNLOADS, opener)
        _say(f"Saved {record['file']} (release {record['version']}{', a pre-release' if record.get('prerelease') else ''}) to {DOWNLOADS}")
        _say(f"SHA-256 {record['sha256']} matches the release's published list.")
        _say("Note: this proves the file was not damaged or swapped in transit. It does not prove the app is safe; "
             "read docs/SAFETY.md.")
        return 0
    if args.command == "get-adb":
        if not args.yes:
            _say("Plan: download Google's platform-tools (about 10 MB) from dl.google.com into "
                 f"{ROOT / 'platform-tools'}. Add --yes to do it.")
            return 0
        exe = install_platform_tools(ROOT)
        _say(f"adb is ready: {exe}")
        return 0
    if args.command == "stick":
        return _stick(args, opener)
    if args.command == "diagnose" and args.report is not None:
        return _diagnose_file(args.report)
    if args.command == "diagnose" and not args.from_panel:
        return _fail("give a report file, or use --from-panel to fetch the newest one", USAGE_ERROR)
    if args.command == "install-skill":
        return _install_skill(args)
    if args.command == "auto":
        return _auto(args, make_runner, opener)
    if args.command in ("connect", "pair", "disconnect"):
        return _wifi(args, make_runner)
    connected = _connect(args, make_runner)
    if isinstance(connected, int):
        return connected
    return _device_command(args, connected)


def _device_command(args, adb: Adb) -> int:
    if args.command == "doctor":
        _say(f"adb works; one device ready: {adb.serial}")
        return 0
    if args.command == "status":
        return _status(args.app, adb)
    if args.command == "diagnose":
        return _diagnose_panel(adb)
    info = detect(adb)
    if args.command == "detect":
        for key, value in info.items():
            _say(f"{key}: {value if value else 'unknown'}")
        for note in assess(info):
            _say(f"- {note}")
        similar = match(load_profiles(PANELS), info)
        for p in similar[:3]:
            _say(f"- Similar panel on record: {p['brand']} {p['model']} (wired {p['wired']}, wireless {p['wireless']}, "
                 f"{'verified' if p['verified'] else 'unverified report'}); see panels/{p['id']}.json")
        return 0
    if args.command == "report":
        _say("Paste this into a 'Panel report' issue. It has no serial number or personal data:")
        _say("```json\n" + json.dumps({k: v for k, v in info.items()}, indent=2) + "\n```")
        return 0
    if args.command == "backup":
        BACKUPS.mkdir(exist_ok=True)
        target = BACKUPS / time.strftime("packages-%Y%m%d-%H%M%S.txt")
        target.write_text(adb.run("shell", "pm", "list", "packages", "-3"), encoding="utf-8")
        _say(f"Saved the list of installed third-party apps to {target}")
        return 0
    if args.command == "launch":
        package = APPS[args.app]["package"]
        adb.run("shell", "monkey", "-p", package, "-c", "android.intent.category.LAUNCHER", "1")
        _say(f"Opened {args.app} on the panel.")
        return 0
    if args.command == "uninstall":
        package = APPS[args.app]["package"]
        if not args.yes:
            _say(f"Plan: remove {package} from the panel. Its settings and pairing records go too. Add --yes to do it.")
            return 0
        adb.run("uninstall", package)
        _say(f"Removed {package}.")
        return 0
    if args.command == "install":
        return _install(args, adb)
    return _fail("unknown command", USAGE_ERROR)


def _install(args, adb: Adb) -> int:
    apk = args.apk
    if apk is None:
        found = sorted(p for p in DOWNLOADS.glob("*.apk") if verified_record(p)) if DOWNLOADS.is_dir() else []
        if len(found) != 1:
            return _fail("expected exactly one verified APK in the downloads folder; run 'fetch' first or name the file")
        apk = found[0]
    apk = apk if apk.is_absolute() else Path.cwd() / apk
    if DOWNLOADS.resolve() not in apk.resolve().parents:
        return _fail(f"refused: for safety only files in {DOWNLOADS} can be installed; copy {apk.name} there and run this again")
    record = verified_record(apk)
    if record is None and not args.trust_unverified:
        return _fail("this APK has no matching verification record. Use 'fetch', or add --trust-unverified if you "
                     "checked it yourself.")
    mismatch = abi_problem(native_abis(apk), detect(adb).get("abis") or [], apk.name)
    if mismatch:
        return _fail(mismatch)
    _say(f"Plan: install {apk.name} on {adb.serial} ({'verified ' + record['version'] if record else 'UNVERIFIED'}). "
         "Existing data of the same app is kept (update in place).")
    if not args.yes:
        _say("Nothing changed. Park the car, then add --yes.")
        return 0
    try:
        adb.run("install", "-r", str(apk))
    except AdbError as problem:
        return _fail(explain(str(problem)))
    _say("Installed. Next, on the panel's own screen: open the app, grant the permissions it asks for, then connect the "
         "iPhone with a USB data cable. See AGENTS.md step 7.")
    return 0


# Permissions DiPlay documents needing, chosen by Android version so unknown ones are never requested.
def _permissions_for(sdk: int) -> list:
    wanted = ["android.permission.RECORD_AUDIO"]
    if sdk >= 31:
        wanted += ["android.permission.BLUETOOTH_CONNECT", "android.permission.BLUETOOTH_SCAN",
                   "android.permission.BLUETOOTH_ADVERTISE"]
    if sdk >= 33:
        wanted += ["android.permission.POST_NOTIFICATIONS", "android.permission.NEARBY_WIFI_DEVICES"]
    else:
        wanted += ["android.permission.ACCESS_FINE_LOCATION"]
    return wanted


def _status(app: str, adb: Adb) -> int:
    package = APPS[app]["package"]
    if package not in {line.split(":", 1)[1].strip() for line in adb.run("shell", "pm", "list", "packages").splitlines()
                       if line.startswith("package:")}:
        _say(f"{app} is not installed.")
        return 0
    text = adb.run("shell", "dumpsys", "package", package)
    version = next((line.split("=", 1)[1].strip() for line in text.splitlines() if "versionName=" in line), "unknown")
    granted = sorted({line.strip().split(":")[0] for line in text.splitlines()
                      if line.strip().endswith("granted=true") and line.strip().startswith("android.permission.")})
    _say(f"{app} is installed (version {version}).")
    _say("Granted permissions: " + (", ".join(p.rsplit(".", 1)[1] for p in granted) if granted else "none"))
    return 0


def _auto(args, make_runner, opener) -> int:
    app = APPS[args.app]
    steps = ["check the connection and read the panel", "save a list of installed apps",
             f"download {args.app} from its official release and verify it", "install it (an update keeps settings)",
             "grant the permissions it documents, so no prompts are needed", "open it", "check the result"]
    if not find_adb(args.adb, ROOT):
        if not args.yes:
            _say("Plan: first download Google's platform-tools (adb, about 10 MB), then:")
        else:
            _say("Downloading adb...")
            install_platform_tools(ROOT)
    elif not args.yes:
        _say("Plan:")
    if not args.yes:
        for number, step in enumerate(steps, 1):
            _say(f"  {number}. {step}")
        _say(f"This installs {app['title']}, made by a third party; read docs/SAFETY.md first. Park the car, "
             "connect the panel with a USB data cable, then run again with --yes (it waits up to 60 s for the panel).")
        _say(f"Scope: {app['notes']}")
        return 0
    args.wait = args.wait or 60
    adb = _connect(args, make_runner)
    if isinstance(adb, int):
        return adb
    info = detect(adb)
    for note in assess(info):
        _say(f"- {note}")
    try:
        sdk = int(info.get("sdk") or 0)
    except ValueError:
        sdk = 0
    if sdk and sdk < 24:
        return _fail("this Android version is too old for the app; nothing was changed")
    BACKUPS.mkdir(exist_ok=True)
    (BACKUPS / time.strftime("packages-%Y%m%d-%H%M%S.txt")).write_text(adb.run("shell", "pm", "list", "packages", "-3"),
                                                                       encoding="utf-8")
    record = fetch_app(args.app, DOWNLOADS, opener)
    _say(f"Downloaded {record['file']} ({record['version']}{', published as a pre-release by its author' if record.get('prerelease') else ''}), "
         "checksum verified.")
    problem = abi_problem(native_abis(DOWNLOADS / record["file"]), info.get("abis") or [], app["title"].split(" (")[0])
    if problem:
        return _fail(problem)
    try:
        adb.run("install", "-r", str(DOWNLOADS / record["file"]))
    except AdbError as problem:
        return _fail(explain(str(problem), args.app) + " Nothing else was changed.")
    _say("Installed.")
    for permission in _permissions_for(sdk or 28):
        try:
            adb.run("shell", "pm", "grant", app["package"], permission)
        except AdbError:
            _say(f"  (this Android did not accept {permission.rsplit('.', 1)[1]}; the app will ask on screen)")
    try:
        adb.run("shell", "monkey", "-p", app["package"], "-c", "android.intent.category.LAUNCHER", "1")
    except AdbError:
        _say("  (could not open it from here; open it yourself from the panel's app list)")
    _status(args.app, adb)
    _say("")
    _say("Only a person can do these, on the car's screen and the phone:")
    for number, step in enumerate(app["next_steps"], 1):
        _say(f"  {number}. {step}")
    _say(app["picture_help"])
    return 0


def _stick(args, opener) -> int:
    if not args.destination.is_dir():
        return _fail("the USB drive folder was not found; plug it in and check the path")
    record = fetch_app(args.app, DOWNLOADS, opener)
    folder = args.destination / "CarPlay-setup"
    folder.mkdir(exist_ok=True)
    shutil.copy2(DOWNLOADS / record["file"], folder / record["file"])
    (folder / "README.txt").write_text(
        "1. Park the car and plug this USB drive into the car panel.\n"
        "2. Open the panel's file manager, find the CarPlay-setup folder and open the .apk file.\n"
        "3. Allow installing from this source if asked, then open the app.\n"
        f"4. Allow its permissions, then plug the iPhone into a USB DATA port with a data cable.\n"
        f"Verified release {record['version']}, SHA-256 {record['sha256']}\n"
        "Third-party app; read docs/SAFETY.md in the project before installing.\n", encoding="ascii")
    _say(f"Copied {record['file']} and instructions to {folder}")
    return 0


def _install_skill(args) -> int:
    template = (ROOT / "skills" / "carplay-apk-setup" / "SKILL.md").read_text(encoding="utf-8")
    text = template.replace("{{REPO_PATH}}", str(ROOT))
    target = args.dest / "carplay-apk-setup" / "SKILL.md"
    if not args.yes:
        _say(f"Plan: write {target}. Add --yes to do it.")
        return 0
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    _say(f"Skill installed: {target}")
    return 0


def _diagnose_file(path: Path) -> int:
    try:
        if path.stat().st_size > MAX_BYTES:
            return _fail("that file is too large to be a DiPlay report")
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as problem:
        return _fail(f"cannot read {path}: {problem.strerror}")
    print(render_diagnosis(*analyze(text)), end="")
    return 0


def _diagnose_panel(adb: Adb) -> int:
    from .adb import REPORT_DIR_ON_PANEL, REPORT_NAME

    try:
        listing = adb.run("shell", "ls", "-t", REPORT_DIR_ON_PANEL)
    except AdbError:
        listing = ""
    names = [line.strip() for line in listing.splitlines() if REPORT_NAME.match(line.strip())]
    if not names:
        return _fail("no DiPlay report was found on the panel. In DiPlay open Settings, Diagnostics, Save diagnostic report "
                     "right after the problem, then run this again.")
    REPORTS.mkdir(exist_ok=True)
    target = REPORTS / names[0]
    adb.run("pull", f"{REPORT_DIR_ON_PANEL}/{names[0]}", str(target))
    _say(f"Copied {names[0]} to {REPORTS} (it may contain private details; do not share it unread).")
    return _diagnose_file(target)
