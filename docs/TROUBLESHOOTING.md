# Troubleshooting

Change **one thing at a time** and test after each. Names of settings can differ between DiPlay versions; trust the app on the screen and its own
[compatibility notes](https://github.com/shihabal3amri/DiPlay/blob/main/docs/COMPATIBILITY.md).

## Nothing happens when the iPhone is plugged in
- Use a USB **data** cable and the panel's USB **data** port. Charge-only cables and ports cannot work. Try another cable first.
- Close any other projection app, unlock the iPhone, tap Trust, and approve prompts on both screens.
- Replug after opening DiPlay. Reported by the app's author: if wired CarPlay drops every few seconds, reduce iPhone charging in DiPlay's USB settings.

## Pink, grey or green picture
Reported fix from a Suzuki Swift owner (a community report, not verified by this project): open DiPlay's settings with a 3-finger swipe down, go to Advanced, turn ON the
HEVC software decoder; under Display set resolution 100%, 60 FPS, physical size automatic; save and reconnect.
Note that DiPlay's own docs advise 30 fps with HEVC off as the default and say 60 fps and HEVC demand more of the hardware, so if the picture then stutters, step back to 30 fps and a lower resolution.

## Stutter or freezing
Per DiPlay's docs: try default icon size, 30 fps and a lower resolution (80% or 60%), and keep HEVC off unless it is needed for a colour problem.

## Wireless does not connect
Wired first. Wireless needs a hotspot (the car's own or Wi-Fi Direct) or the same Wi-Fi network, with Bluetooth on. Some cars keep Bluetooth for their own music and calls, which blocks it.
If wired works, that is a good result; wireless is a bonus.

## No sound, or Siri and calls cannot hear you
Check the microphone permission for DiPlay, the panel's volume channels, and that no other app is using the microphone. Report the panel model: microphones differ a lot between panels.

## Still stuck
Save DiPlay's diagnostic report (Settings, Diagnostics), read it for private details, and open a [Panel report](../../../issues/new/choose) here or an issue with the DiPlay project.
