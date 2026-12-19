"""Diagnosis rules. Fixture lines follow the shapes DiPlay's author quoted publicly in his issue replies (#1099, #1260, #709);
they are not copies of anyone's report."""
import pytest

from panelctl import cli
from panelctl.adb import PolicyError, check_policy
from panelctl.diagnose import analyze, render, scrub

from test_cli import car, fake_adb_and_dirs, make_runner  # noqa: F401  (fixtures reused)

HEADER = "DiPlay 0.2.21 · private beta diagnostic report\nAndroid {android} / API {api}\nHead unit: ACME TestUnit\nConnection: wireless\n"


def report(*lines, android="8.0.0", api=26):
    return HEADER.format(android=android, api=api) + "\n".join(lines) + "\n"


def stats(p50):
    return (f"12:51:06.010  Video: video stats rx=11.1fps shown=2.4fps maxGap=1843ms kbps=1140 recoveries=1 "
            f"touch2frame avg=-1ms max=0ms n=0 touchSendMax=0ms decode p50={p50}ms p90={p50 + 200}ms late=0")


DECODER = "12:51:01.192  Video: decoder=OMX.IMG.MSVDX.Decoder.AVC mime=video/avc size=540x870 operatingRate=30"


def ids(text):
    return [f.id for f in analyze(text)[1]]


def test_a_slow_hardware_decoder_is_found():
    text = report(DECODER, stats(776), stats(666), stats(958), stats(590))
    report_, findings = analyze(text)
    assert [f.id for f in findings] == ["hardware-decoder-slow"]
    assert "OMX.IMG.MSVDX.Decoder.AVC" in findings[0].explanation and "590" in findings[0].explanation
    assert report_.version == "0.2.21" and report_.api == 26
    assert any("issues/1099" in ref for ref in findings[0].references)


def test_a_healthy_decoder_is_not_blamed():
    assert ids(report(DECODER, stats(12), stats(15), stats(9), stats(11))) == []


def test_a_few_slow_lines_are_not_enough():
    assert ids(report(DECODER, stats(900), stats(800), stats(12), stats(10), stats(11), stats(9))) == []
    assert ids(report(DECODER, stats(900), stats(800))) == []


def test_advice_depends_on_android_9():
    lines = [DECODER, stats(700), stats(750), stats(800)]
    on_nine = analyze(report(*lines, android="9", api=28))[1][0].advice[0]
    elsewhere = analyze(report(*lines, android="10", api=29))[1][0].advice[0]
    assert "hides its HEVC software decoder" in on_nine and "Use software HEVC decoder" in elsewhere


def test_bluetooth_refusal_needs_a_failure_before_any_data():
    refused = ("12:42:16.339  CONNECTION_DIAGNOSTIC attempt={n} run=1 phase=WIRELESS Bluetooth RFCOMM stream "
               "result=FAILED beforeFirstByte=true readCalls=0 receivedBytes=0")
    assert ids(report(refused.format(n=1), refused.format(n=2))) == ["bluetooth-service-refused"]
    assert ids(report(refused.format(n=1))) == []  # one is not a pattern


def test_a_failed_read_after_data_arrived_is_a_normal_session_end():
    # This is the shape found in a real report where wireless had actually connected (receivedBytes=768).
    normal = ("12:42:16.339  CONNECTION_DIAGNOSTIC attempt=1 run=1 phase=WIRELESS Bluetooth RFCOMM reader "
              "result=FAILED beforeFirstByte=false readCalls=24 receivedBytes=768")
    assert ids(report(normal, normal, normal)) == []


def test_the_null_socket_manager_crash_is_found():
    npe = "12:00:00.001  wireless RFCOMM connect failed: NullPointerException at IBluetoothSocketManager.connectSocket(...)"
    assert ids(report(npe, npe)) == ["bluetooth-service-refused"]


def audio(rate, gaps=None):
    line = f"14:42:09.211  audio stats rx=252 dropped=0 underruns=+0 queue=24 maxGapMs=409 playbackRate={rate}"
    return [line] if gaps is None else [line, f"14:42:09.300  Receive: audio type=102 seqForwardGaps={gaps} interArrivalMaxMs=1274"]


def test_music_speed_swings_are_found_and_the_lost_packets_are_counted():
    text = report(*audio(48026), *audio(47280, gaps=42), *audio(48306))
    findings = analyze(text)[1]
    assert [f.id for f in findings] == ["wireless-music-speed-swings"]
    assert "42 lost audio packets" in findings[0].explanation and "47280" in findings[0].explanation


def test_a_steady_music_clock_is_left_alone():
    assert ids(report(*audio(48000), *audio(48010), *audio(47990))) == []


def test_no_findings_is_not_called_healthy():
    text = render(*analyze(report("nothing relevant")))
    assert "No known cause" in text and "not a clean bill of health" in text


def test_shown_lines_are_scrubbed():
    line = "12:00 connect aa:bb:cc:dd:ee:ff via 192.168.43.1 and fe80:0:0:0:1:2:3:4 " + "x" * 400
    out = scrub(line)
    assert "aa:bb" not in out and "192.168" not in out and "fe80" not in out and len(out) <= 220


# --- command line ---

def test_diagnose_a_file(tmp_path, capsys):
    path = tmp_path / "DiPlay-test.txt"
    path.write_text(report(DECODER, stats(700), stats(800), stats(900)), encoding="utf-8")
    assert cli.main(["diagnose", str(path)]) == 0
    out = capsys.readouterr().out
    assert "far too slow" in out and out.isascii()


def test_diagnose_needs_a_file_or_from_panel(capsys):
    assert cli.main(["diagnose"]) == 64
    assert cli.main(["diagnose", "no-such-file.txt"]) == 1
    assert "cannot read" in capsys.readouterr().err


def test_diagnose_refuses_a_huge_file(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "MAX_BYTES", 10)
    path = tmp_path / "big.txt"
    path.write_text("x" * 100)
    assert cli.main(["diagnose", str(path)]) == 1
    assert "too large" in capsys.readouterr().err


def panel_factory(names, calls):
    base = make_runner()

    def factory(adb_path):
        inner = base(adb_path)

        def run(args):
            args = list(args)
            calls.append(args)
            if "ls" in args:
                return names
            if "pull" in args:
                from pathlib import Path
                Path(args[-1]).write_text(report(DECODER, stats(700), stats(800), stats(900)), encoding="utf-8")
                return ""
            return inner(args)
        return run
    return factory


def test_from_panel_pulls_the_newest_report_and_explains_it(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "REPORTS", tmp_path / "reports")
    calls = []
    names = "DiPlay-20261024-125529-539.txt\nDiPlay-20261020-101010-111.txt\nnotes.txt\n"
    assert cli.main(["diagnose", "--from-panel"], panel_factory(names, calls)) == 0
    pulled = [c for c in calls if "pull" in c][0]
    assert pulled[-2] == "/sdcard/Download/DiPlay/DiPlay-20261024-125529-539.txt"  # newest first
    assert "far too slow" in capsys.readouterr().out


def test_from_panel_without_reports_explains_what_to_do(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "REPORTS", tmp_path / "reports")
    assert cli.main(["diagnose", "--from-panel"], panel_factory("notes.txt\n", [])) == 1
    assert "Save diagnostic report" in capsys.readouterr().err


@pytest.mark.parametrize("args", [
    ["pull", "/sdcard/Download/DiPlay/DiPlay-1.txt", "OUT/DiPlay-1.txt"],
])
def test_only_report_files_can_be_pulled(args, tmp_path):
    out = tmp_path / "reports"
    out.mkdir()
    good = ["pull", args[1], str(out / "DiPlay-1.txt")]
    check_policy(good, (), None, out)
    bad_cases = [
        ["pull", "/sdcard/DCIM/photo.jpg", str(out / "photo.jpg")],
        ["pull", "/sdcard/Download/DiPlay/../../secret.txt", str(out / "x.txt")],
        ["pull", "/sdcard/Download/DiPlay/other.txt", str(out / "other.txt")],
        ["pull", "/sdcard/Download/DiPlay/DiPlay-1.apk", str(out / "a.apk")],
        ["pull", "/sdcard/Download/DiPlay/DiPlay-1.txt", str(tmp_path / "elsewhere.txt")],
        ["pull", "/data/data/com.shihab.diplay/x.txt", str(out / "x.txt")],
    ]
    for bad in bad_cases:
        with pytest.raises(PolicyError):
            check_policy(bad, (), None, out)
    with pytest.raises(PolicyError):
        check_policy(good, (), None, None)  # no reports folder configured: refuse
