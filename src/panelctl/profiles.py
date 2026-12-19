"""Community panel profiles: what worked on which panel. Plain JSON files in the ``panels`` folder."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

STATUSES = ("ok", "fail", "untested")
FEATURES = ("wired", "wireless")
REQUIRED = ("id", "brand", "model", "app", "wired", "wireless", "source", "verified")


class ProfileError(ValueError):
    pass


def validate(profile: dict) -> None:
    missing = [key for key in REQUIRED if key not in profile]
    if missing:
        raise ProfileError(f"missing {', '.join(missing)}")
    for feature in FEATURES:
        if profile[feature] not in STATUSES:
            raise ProfileError(f"{feature} must be one of {', '.join(STATUSES)}")
    if not isinstance(profile["verified"], bool):
        raise ProfileError("verified must be true or false")
    if not isinstance(profile["source"], dict) or not profile["source"].get("kind"):
        raise ProfileError("source needs a kind (for example tester-report or community-video-caption)")
    for key in profile:
        if key in ("serial", "serialno", "imei", "wifi_password", "email"):
            raise ProfileError(f"{key} must not be stored in a profile")


def load_profiles(folder: Path) -> list[dict]:
    profiles = []
    for path in sorted(folder.glob("*.json")):
        if path.name.startswith("_"):
            continue
        try:
            profile = json.loads(path.read_text(encoding="utf-8"))
            validate(profile)
        except (OSError, ValueError) as problem:
            raise ProfileError(f"{path.name}: {problem}") from None
        profiles.append(profile)
    return profiles


def match(profiles: list[dict], info: dict) -> list[dict]:
    """Profiles that share the brand or the board or SoC with the detected panel, best first."""
    def score(profile: dict) -> int:
        points = 0
        if _same(profile.get("brand"), info.get("brand")) or _same(profile.get("brand"), info.get("manufacturer")):
            points += 2
        if _same(profile.get("model"), info.get("model")) or _same(profile.get("model"), info.get("device")):
            points += 3
        if _same(profile.get("soc"), info.get("platform")) or _same(profile.get("soc"), info.get("board")):
            points += 2
        if profile.get("sdk") is not None and str(profile.get("sdk")) == str(info.get("sdk")):
            points += 1
        return points

    ranked = sorted(((score(p), p) for p in profiles), key=lambda pair: -pair[0])
    return [p for points, p in ranked if points >= 2]


def _same(a: Optional[object], b: Optional[object]) -> bool:
    return bool(a) and bool(b) and str(a).strip().lower() == str(b).strip().lower()
