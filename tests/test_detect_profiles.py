from pathlib import Path

import pytest

from panelctl.adb import AdbError, Adb
from panelctl.detect import assess, detect
from panelctl.profiles import ProfileError, load_profiles, match, validate

PANELS = Path(__file__).resolve().parents[1] / "panels"


def fake(answers):
    def run(args):
        key = " ".join(args[2:] if args[:1] == ["-s"] else args)
        for needle, reply in answers.items():
            if needle in key:
                if isinstance(reply, Exception):
                    raise reply
                return reply
        return ""
    return run


# Made-up readings for a pretend Honda Civic panel. They are test data, not a real device report.
ANSWERS = {
    "ro.product.model": "Civic\n", "ro.product.brand": "Honda\n", "ro.build.version.sdk": "28\n",
    "ro.build.version.release": "9\n", "ro.product.cpu.abi": "arm64-v8a\n", "ro.board.platform": "sc9863a\n",
    "wm size": "Physical size: 1024x600\nOverride size: 1280x720\n", "wm density": "Physical density: 160\n",
    "pm list packages": "package:com.shihab.diplay\npackage:com.example.other\n",
}


def test_detect_reads_only_the_listed_facts():
    info = detect(Adb(fake(ANSWERS), "S"))
    assert info["model"] == "Civic" and info["sdk"] == "28" and info["abi"] == "arm64-v8a"
    assert info["screen"] == "1280x720" and info["density"] == "160"
    assert info["projection_apps"] == ["com.shihab.diplay"]
    assert "com.example.other" not in str(info) and "serial" not in str(info).lower()


def test_detect_survives_failures():
    info = detect(Adb(fake({"wm size": AdbError("no"), "pm list": AdbError("no")}), "S"))
    assert info["screen"] is None and info["projection_apps"] == []


def test_assessment_by_android_version():
    assert "older than 7.0" in assess({"sdk": "23"})[0]
    assert "wired" in assess({"sdk": "26"})[0]
    assert "both" in assess({"sdk": "30"})[0]
    assert any("only one projection app" in n for n in assess({"sdk": "30", "projection_apps": ["com.shihab.diplay"]}))


def test_every_shipped_profile_is_valid_and_honest():
    profiles = load_profiles(PANELS)
    assert profiles
    for profile in profiles:
        assert profile["verified"] is False or profile["source"]["kind"] != "community-video-caption"


def test_template_is_valid():
    import json
    validate(json.loads((PANELS / "_template.json").read_text(encoding="utf-8")))


@pytest.mark.parametrize("change", [{"wired": "maybe"}, {"verified": "yes"}, {"source": {}}, {"serial": "123"}])
def test_bad_profiles_are_rejected(change):
    import json
    good = json.loads((PANELS / "_template.json").read_text(encoding="utf-8"))
    with pytest.raises(ProfileError):
        validate({**good, **change})


def test_matching_prefers_the_same_model():
    profiles = [{"brand": "Suzuki", "model": "Swift"}, {"brand": "Honda", "model": "Civic", "soc": "sc9863a"}]
    assert match(profiles, {"brand": "Honda", "model": "Civic", "platform": "sc9863a"})[0]["model"] == "Civic"
    assert match(profiles, {"brand": "Other"}) == []
