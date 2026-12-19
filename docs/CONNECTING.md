# Path B: connect a laptop with adb

`adb` is Google's official tool for talking to Android devices. You need it only if the panel cannot install files by itself.

1. **Get adb.** Download "SDK Platform-Tools" for your system from Google's Android developer site (a small zip, about 10 MB). Unzip it so the folder is named
   `platform-tools` right next to this project's folder, or pass `--adb PATH` to every command.
2. **Turn on USB debugging on the panel.** In its Settings, find About (or System), tap "Build number" 7 times to unlock Developer options, then enable USB debugging.
   Many panels hide this, or lock it behind a password from the seller; if you cannot find it, use Path A instead. This project cannot and does not bypass those locks.
3. **Cable.** Use a USB cable that carries data, from the laptop to the panel's data USB port (often the one marked for the phone or the update port). Avoid hubs.
   Some panels need the USB mode set to the device or ADB role.
4. **Allow the laptop.** A prompt appears on the panel's screen: tick "Always allow" and tap OK.
5. **Test.** `python panelctl.py doctor` should say "one device ready". If it says unauthorized, look at the screen for the prompt; if it finds nothing, try another cable or port.

Wi-Fi adb exists on some panels but needs panel-specific steps; this project does not cover it yet.
