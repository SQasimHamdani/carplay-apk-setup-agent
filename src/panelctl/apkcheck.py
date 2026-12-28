"""Look inside a downloaded APK (a zip file) before it is installed. Nothing is run or unpacked to disk."""
from __future__ import annotations

import zipfile
from pathlib import Path
from typing import Optional, Sequence, Set

# Android lists, in order, every processor type a panel can run; a 64-bit panel normally lists the 32-bit ones too.
_PLAIN = {"arm64-v8a": "64-bit ARM", "armeabi-v7a": "32-bit ARM", "armeabi": "old 32-bit ARM", "x86": "32-bit x86",
          "x86_64": "64-bit x86"}


def native_abis(apk: Path) -> Optional[Set[str]]:
    """Processor types the APK ships native code for. Empty set: no native code. None: could not be read."""
    try:
        with zipfile.ZipFile(apk) as z:
            names = z.namelist()
    except (zipfile.BadZipFile, OSError):
        return None
    found = set()
    for name in names:
        parts = name.split("/")
        if len(parts) >= 3 and parts[0] == "lib" and parts[1]:
            found.add(parts[1])
    return found


def abi_problem(apk_abis: Optional[Set[str]], panel_abis: Sequence[str], app: str) -> Optional[str]:
    """A plain sentence if the app has native code the panel cannot run, otherwise None. Unknown never blocks."""
    if not apk_abis or not panel_abis or apk_abis & set(panel_abis):
        return None
    has = ", ".join(f"{a} ({_PLAIN.get(a, 'other')})" for a in sorted(apk_abis))
    runs = ", ".join(f"{a} ({_PLAIN.get(a, 'other')})" for a in panel_abis)
    note = " This panel looks like a 32-bit system, and this release only includes 64-bit code." if (
        "arm64-v8a" in apk_abis and not any(a in ("arm64-v8a", "x86_64") for a in panel_abis)) else ""
    return (f"{app} does not include code for this panel's processor. It ships: {has}. The panel runs: {runs}.{note} "
            "Nothing was changed. Ask the app's author whether a build for this processor exists.")
