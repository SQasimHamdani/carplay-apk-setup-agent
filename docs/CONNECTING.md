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

## No working USB port? Connect over Wi-Fi
On many panels the USB ports only take drives and phones, so a laptop cable does nothing. If the panel offers **Wireless debugging** or **ADB over network** (usually in Developer options), use that.
Menus differ between panels, some have neither, and this project has not tried it on a real panel.

1. Put the laptop and the panel on the same network: the car's or panel's hotspot, or your phone's hotspot. Do not use public Wi-Fi.
2. Turn the option on and note the panel's address (on the same screen, or in its Wi-Fi details).
3. If the panel shows **Pair device with pairing code** (Android 11 and newer), pair once with the address and port in that window:
   `python panelctl.py pair 192.168.43.1:37000 123456`
4. Connect: `python panelctl.py connect 192.168.43.1:PORT`, using the port on the panel's main Wireless debugging screen. With the older "ADB over network" option there is no pairing and the port is usually 5555, so `connect 192.168.43.1` is enough.
5. If a prompt appears on the panel, tap **Allow**, then run the same command again. `doctor`, `detect`, `auto` and the rest now work without a cable.
   If one says several devices are connected (newer adb can list a paired panel twice), add `--serial 192.168.43.1:PORT`.
6. **When you are done, turn the option off.** While it is on, other devices on that network can try to connect. `python panelctl.py disconnect 192.168.43.1:PORT` ends the laptop's link but does not switch the option off.

Only local-network addresses are accepted (10.x, 172.16 to 172.31, 192.168.x, 169.254.x).
