"""Read facts about the connected panel. Only a fixed list of non-identifying properties is collected."""
from __future__ import annotations

import re
from typing import Optional

from .adb import Adb, AdbError
from .apps import KNOWN_PROJECTION_PACKAGES

# Never the serial number, IMEI, Wi-Fi details, accounts or installed-app list beyond projection apps.
PROPERTIES = {
    "brand": "ro.product.brand",
    "manufacturer": "ro.product.manufacturer",
    "model": "ro.product.model",
    "device": "ro.product.device",
    "board": "ro.product.board",
    "platform": "ro.board.platform",
    "android": "ro.build.version.release",
    "sdk": "ro.build.version.sdk",
    "abi": "ro.product.cpu.abi",
    "abilist": "ro.product.cpu.abilist",
    "firmware": "ro.build.display.id",
}
SIZE = re.compile(r"(\d+)x(\d+)")
DENSITY = re.compile(r"(\d+)\s*$")


def _first_number(text: str, pattern: "re.Pattern[str]") -> Optional[tuple]:
    last = None
    for line in text.splitlines():  # "Override size" (if any) comes after "Physical size" and wins
        match = pattern.search(line)
        if match:
            last = match.groups()
    return last


def detect(adb: Adb) -> dict:
    info: dict = {}
    for name, key in PROPERTIES.items():
        try:
            info[name] = adb.prop(key) or None
        except AdbError:
            info[name] = None
    info["abis"] = [a.strip() for a in str(info.pop("abilist") or "").split(",") if a.strip()]
    if not info["abis"] and info.get("abi") and str(info["abi"]) not in ("arm64-v8a", "x86_64"):
        info["abis"] = [str(info["abi"])]  # a 64-bit panel without a list may still run 32-bit code: do not guess
    for name, command, pattern in (("screen", "size", SIZE), ("density", "density", DENSITY)):
        try:
            found = _first_number(adb.run("shell", "wm", command), pattern)
        except AdbError:
            found = None
        info[name] = ("x".join(found) if name == "screen" else found[0]) if found else None
    try:
        packages = {line.split(":", 1)[1].strip() for line in adb.run("shell", "pm", "list", "packages").splitlines()
                    if line.startswith("package:")}
    except AdbError:
        packages = set()
    info["projection_apps"] = sorted(packages & set(KNOWN_PROJECTION_PACKAGES))
    return info


def assess(info: dict) -> list[str]:
    """Plain-language notes about what the readings mean for CarPlay setup."""
    notes = []
    try:
        sdk = int(info.get("sdk") or 0)
    except ValueError:
        sdk = 0
    if sdk and sdk < 24:
        notes.append("Android is older than 7.0, which DiPlay does not support. Stop here.")
    elif sdk and sdk < 29:
        notes.append("Android 7.0 to 9: wired CarPlay is the realistic goal; wireless on these versions is unconfirmed.")
    elif sdk:
        notes.append("Android 10 or newer: wired and wireless are both possible in principle.")
    if info.get("abi") and not str(info["abi"]).startswith(("arm", "x86")):
        notes.append(f"Unusual processor type ({info['abi']}); an APK may not run.")
    if info.get("projection_apps"):
        notes.append("Projection apps already installed: " + ", ".join(info["projection_apps"])
                     + ". Run only one projection app at a time.")
    return notes
