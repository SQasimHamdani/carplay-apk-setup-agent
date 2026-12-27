# Troubleshooting

Change **one thing at a time** and test after each. Names of settings can differ between DiPlay versions; trust the app on the screen and its own
[compatibility notes](https://github.com/shihabal3amri/DiPlay/blob/main/docs/COMPATIBILITY.md).

## First: let the tool read the report
Save DiPlay's diagnostic report right after the problem (Settings, Diagnostics, Save diagnostic report), then run `python panelctl.py diagnose --from-panel`, or `python panelctl.py diagnose path/to/report.txt`.
It recognises the causes DiPlay's author has diagnosed in public and tells you what to do, with a link to where he explained it. If it finds nothing, that only means none of those patterns appear.

## "GitHub's hourly limit ... has been reached" when downloading
GitHub allows 60 requests an hour without a token, counted per internet address, so a shared mobile or office connection can run out without you doing anything.
Wait for the time the message gives and run it again. If it keeps happening, set the `GITHUB_TOKEN` environment variable to a token of your own (it needs no permissions), or use another connection.

## "does not include code for this panel's processor"
The tool opened the downloaded app before installing it and found it only contains code for processor types this panel does not list. A common case is a 32-bit panel (it lists `armeabi-v7a`) and an app release that only ships `arm64-v8a`. Nothing was installed or changed, and forcing it would not work. Ask the app's author whether a build for your processor exists, and include the two lists from the message; `python panelctl.py report` adds the panel details to share.

## Nothing happens when the iPhone is plugged in
- Use a USB **data** cable and the panel's USB **data** port. Charge-only cables and ports cannot work. Try another cable first.
- Close any other projection app, unlock the iPhone, tap Trust, and approve prompts on both screens.
- Replug after opening DiPlay. Reported by the app's author: if wired CarPlay drops every few seconds, reduce iPhone charging in DiPlay's USB settings.

## Pink, grey or green picture (sound works, picture is a flat colour)
**What it usually is.** DiPlay's author has diagnosed several of these (issues [#1099](https://github.com/shihabal3amri/DiPlay/issues/1099), [#1328](https://github.com/shihabal3amri/DiPlay/issues/1328),
[#1079](https://github.com/shihabal3amri/DiPlay/issues/1079)) as the panel's **hardware video decoder** not producing a picture, not a cable or Wi-Fi fault: the iPhone's video arrives fine, but frames take
hundreds of milliseconds to come out of the decoder. Lowering the resolution did not help in those reports.

**What the community has reported.** A Suzuki Swift owner (a public video; not verified by this project) fixed a pink, grey or green picture like this: open DiPlay's settings with a 3-finger swipe down, go to Advanced,
turn ON the **HEVC software decoder** (the setting is also called "Use software HEVC decoder"; it needs "Efficient video (HEVC)" in the same area); under Display set resolution 100%, 60 FPS, physical size automatic; save and reconnect.
This routes video through a software decoder instead of the faulty hardware one.

**Limits.**
- DiPlay's own docs advise 30 fps with HEVC off as the default, and say 60 fps and HEVC demand more of the hardware. If the picture then stutters, go back to 30 fps and a lower resolution.
- DiPlay hides the HEVC software decoder on Android 9 (it uses hardware decoding there). On Android 7 to 9, a software H.264 option has been requested but, per DiPlay's issues, was not built when this was written; an owner there may not be able to fix it.
- To confirm the cause, save DiPlay's diagnostic report while the picture is flat (Settings, Diagnostics) and look at the `Video:` lines: a very large `decode p50` (hundreds of ms) points at the decoder. The report is also what DiPlay's author asks for in an issue.

## Stutter or freezing
Per DiPlay's docs: try default icon size, 30 fps and a lower resolution (80% or 60%), and keep HEVC off unless it is needed for a colour problem.

## Wireless does not connect
Wired first. Wireless needs a hotspot (the car's own or Wi-Fi Direct) or the same Wi-Fi network, with Bluetooth on. Some cars keep Bluetooth for their own music and calls, which blocks it.
If wired works, that is a good result; wireless is a bonus.

## No sound, or Siri and calls cannot hear you
Check the microphone permission for DiPlay, the panel's volume channels, and that no other app is using the microphone. Report the panel model: microphones differ a lot between panels.

## Still stuck
Save DiPlay's diagnostic report (Settings, Diagnostics), read it for private details, and open a [Panel report](../../../issues/new/choose) here or an issue with the DiPlay project.
