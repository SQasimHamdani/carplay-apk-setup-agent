"""Get Google's platform-tools (adb) onto the laptop, so the person does not have to."""
from __future__ import annotations

import io
import platform
import stat
import zipfile
from pathlib import Path
from typing import Callable

from .fetch import FetchError

HOST = "dl.google.com"
URL = "https://dl.google.com/android/repository/platform-tools-latest-{os}.zip"
MAX_BYTES = 80 * 1024 * 1024
SYSTEMS = {"Windows": "windows", "Darwin": "darwin", "Linux": "linux"}


def platform_tools_url(system: str = "") -> str:
    name = SYSTEMS.get(system or platform.system())
    if not name:
        raise FetchError("this computer type is not supported for the automatic adb download")
    return URL.format(os=name)


def download(url: str, limit: int = MAX_BYTES) -> bytes:
    import urllib.request
    from urllib.parse import urlparse

    if urlparse(url).hostname != HOST or not url.startswith("https://"):
        raise FetchError("refusing to download adb from an unexpected address")
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "panelctl"}), timeout=120) as r:  # noqa: S310
            data = r.read(limit + 1)
    except OSError as problem:
        raise FetchError(f"download failed: {problem}") from None
    if len(data) > limit:
        raise FetchError("the adb download is larger than expected; refusing it")
    return data


def install_platform_tools(dest: Path, fetcher: Callable[[str], bytes] = download, system: str = "") -> Path:
    """Download and unzip platform-tools into ``dest/platform-tools``; returns the adb program's path."""
    data = fetcher(platform_tools_url(system))
    target = (dest / "platform-tools").resolve()
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise FetchError("the adb download was not a valid zip file") from None
    with archive:
        for member in archive.infolist():
            out = (dest / member.filename).resolve()
            if target != out and target not in out.parents:  # no path escaping the folder
                raise FetchError("the adb zip contains an unsafe path; refusing it")
        archive.extractall(dest)
    exe = target / ("adb.exe" if (system or platform.system()) == "Windows" else "adb")
    if not exe.is_file():
        raise FetchError("adb was not found inside the download")
    if exe.suffix != ".exe":
        exe.chmod(exe.stat().st_mode | stat.S_IXUSR)
    return exe
