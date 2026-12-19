"""Read a DiPlay diagnostic report and say what is wrong, using diagnoses DiPlay's author has published.

Every rule names the DiPlay issue where the diagnosis was made, so a finding can be checked at its source.
A rule fires only on direct evidence in the report. Anything else is left alone: "no known cause found" is a normal result.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable, Optional

MAX_BYTES = 12 * 1024 * 1024
MAC = re.compile(r"\b(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}\b")
IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
IPV6 = re.compile(r"\b(?:[0-9A-Fa-f]{1,4}:){3,7}[0-9A-Fa-f]{1,4}\b")
HEADER_VERSION = re.compile(r"^DiPlay (\S+)")
HEADER_ANDROID = re.compile(r"^Android ([\d.]+) / API (\d+)")
STATS_DECODE = re.compile(r"Video: video stats .*?decode p50=(\d+)ms p90=(\d+)ms")
DECODER = re.compile(r"Video: decoder=(\S+) mime=(\S+)")
AUDIO_RATE = re.compile(r"audio stats .*?playbackRate=(\d+)")
SEQ_GAPS = re.compile(r"Receive: audio .*?seqForwardGaps=(\d+)")
# Only a failure BEFORE any data arrived means the panel refused the connection. A failed read after bytes were
# received (receivedBytes > 0) is a normal end of a session that did connect.
RFCOMM_FAILED = re.compile(r"Bluetooth RFCOMM [^\n]*result=FAILED[^\n]*beforeFirstByte=true|NullPointerException[^\n]*connectSocket|connectSocket[^\n]*NullPointerException")
IAP2_UNAVAILABLE = re.compile(r"cachedIap2Service=(?:unknown|false)")
NOMINAL_RATE = 48000


def scrub(line: str, limit: int = 220) -> str:
    """One report line, safe to show: addresses masked, length limited."""
    line = IPV6.sub("<ip>", MAC.sub("<mac>", line.strip()))
    line = IPV4.sub("<ip>", line)
    return line if len(line) <= limit else line[: limit - 3] + "..."


@dataclass
class Finding:
    id: str
    title: str
    explanation: str
    advice: list[str]
    references: list[str]
    evidence: list[str] = field(default_factory=list)


@dataclass
class Report:
    version: Optional[str] = None
    android: Optional[str] = None
    api: Optional[int] = None
    head_unit: Optional[str] = None
    connection: Optional[str] = None
    lines: list[str] = field(default_factory=list)


def parse(text: str) -> Report:
    report = Report(lines=text.splitlines())
    for line in report.lines[:40]:
        if (m := HEADER_VERSION.match(line)) and report.version is None:
            report.version = m.group(1)
        elif m := HEADER_ANDROID.match(line):
            report.android, report.api = m.group(1), int(m.group(2))
        elif line.startswith("Head unit:"):
            report.head_unit = line.split(":", 1)[1].strip()
        elif line.startswith("Connection:"):
            report.connection = line.split(":", 1)[1].strip()
    return report


def _first(report: Report, pattern: "re.Pattern[str]", count: int = 2) -> list[str]:
    return [scrub(line) for line in report.lines if pattern.search(line)][:count]


def _slow_decoder(report: Report) -> Optional[Finding]:
    p50s = [int(m.group(1)) for line in report.lines if (m := STATS_DECODE.search(line))]
    slow = [value for value in p50s if value >= 300]
    if len(slow) < 3 or len(slow) * 2 < len(p50s):  # several stats lines, and most of them
        return None
    decoder = next((m.group(1) for line in report.lines if (m := DECODER.search(line))), "the default decoder")
    advice = ["If it persists, open an issue on the DiPlay project with this report attached (read the report for private details first)."]
    if report.api == 28:
        advice.insert(0, "This is Android 9: DiPlay hides its HEVC software decoder here, so there is no setting to try yet.")
    else:
        advice.insert(0, "Try: DiPlay Settings > Advanced > Video and audio: turn on Efficient video (HEVC) and Use software HEVC decoder (if offered), "
                         "then reconnect. Keep 30 fps first; lowering the resolution did not help in the linked reports.")
    return Finding(
        "hardware-decoder-slow", "The panel's hardware video decoder is far too slow",
        f"Frames take {min(slow)} to {max(slow)} ms to come out of {decoder} (a healthy decoder needs tens of ms), "
        "while the iPhone's video arrives normally. DiPlay's author has diagnosed flat green, pink or grey pictures like this as a decoder problem, not a cable or Wi-Fi fault.",
        advice, ["https://github.com/shihabal3amri/DiPlay/issues/1099", "https://github.com/shihabal3amri/DiPlay/issues/1328",
                 "https://github.com/shihabal3amri/DiPlay/issues/1079"],
        _first(report, STATS_DECODE))


def _bluetooth_refused(report: Report) -> Optional[Finding]:
    failures = [line for line in report.lines if RFCOMM_FAILED.search(line)]
    if len(failures) < 2:
        return None
    return Finding(
        "bluetooth-service-refused", "Wireless CarPlay cannot start: the panel refuses the iPhone's Bluetooth service",
        "DiPlay needs one Bluetooth connection to the iPhone to swap the Wi-Fi details. On some head-unit firmware Android itself rejects that connection "
        "before any data is exchanged, so no app can open it. Wired CarPlay does not need it.",
        ["Use wired CarPlay (USB data cable and data port) on this panel.", "Nothing in this tool can change the firmware's Bluetooth stack."],
        ["https://github.com/shihabal3amri/DiPlay/issues/709", "https://github.com/shihabal3amri/DiPlay/issues/273"],
        [scrub(line) for line in failures[:2]] + _first(report, IAP2_UNAVAILABLE, 1))


def _audio_clock_swing(report: Report) -> Optional[Finding]:
    rates = [int(m.group(1)) for line in report.lines if (m := AUDIO_RATE.search(line))]
    swung = [rate for rate in rates if abs(rate - NOMINAL_RATE) >= 600]
    if len(rates) < 3 or not swung:
        return None
    gaps = sum(int(m.group(1)) for line in report.lines if (m := SEQ_GAPS.search(line)))
    return Finding(
        "wireless-music-speed-swings", "Wireless music speeds up or slows down",
        f"The music clock was pushed as far as {min(rates)} to {max(rates)} Hz (nominal {NOMINAL_RATE}). "
        + (f"The report shows {gaps} lost audio packets, which is the usual trigger: lost Wi-Fi packets look like a fast clock, so DiPlay slows the music. "
           if gaps else "This matches DiPlay's known behaviour when Wi-Fi drops audio packets. "),
        ["Move the iPhone closer or use the 5 GHz hotspot if the panel offers it.", "Try a larger wireless music buffer in DiPlay's audio settings (a reporter used 1000 ms).",
         "Wired CarPlay does not have this problem. A fix for the packet-loss case is tracked in DiPlay's PR 1206."],
        ["https://github.com/shihabal3amri/DiPlay/issues/1260", "https://github.com/shihabal3amri/DiPlay/pull/1206"],
        _first(report, AUDIO_RATE, 2))


RULES: list[Callable[[Report], Optional[Finding]]] = [_slow_decoder, _bluetooth_refused, _audio_clock_swing]


def analyze(text: str) -> tuple[Report, list[Finding]]:
    report = parse(text)
    return report, [finding for rule in RULES if (finding := rule(report))]


def render(report: Report, findings: list[Finding]) -> str:
    out = [f"DiPlay {report.version or '?'} on Android {report.android or '?'} (API {report.api or '?'}), "
           f"{report.connection or 'connection unknown'}, head unit {scrub(report.head_unit or 'unknown')}", ""]
    if not findings:
        out += ["No known cause was found in this report. That is not a clean bill of health: it only means none of the documented patterns appear.",
                "Next: reproduce on the newest DiPlay, save a fresh report right after the failure, and open an issue with it (check it for private details first)."]
    for number, f in enumerate(findings, 1):
        out += [f"{number}. {f.title}", f"   Why: {f.explanation}"]
        out += [f"   Do: {step}" for step in f.advice]
        out += [f"   Evidence: {line}" for line in f.evidence]
        out += [f"   Source: {ref}" for ref in f.references]
        out.append("")
    return "\n".join(out).rstrip() + "\n"
