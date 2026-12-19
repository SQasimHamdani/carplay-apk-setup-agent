---
name: carplay-apk-setup
description: Set up Apple CarPlay (or Android Auto) on a car's Android head unit or panel with minimal human effort, using the community DiPlay and DiAuto apps. Use when someone says their car screen is Android and lacks CarPlay, wants wireless or wired CarPlay on an Android panel, gets a pink, grey or green CarPlay picture, or asks to configure a car head unit.
---

# CarPlay setup for Android car panels

The full playbook and the safe tool live in the repository at: `{{REPO_PATH}}`

1. Read `{{REPO_PATH}}/AGENTS.md` completely and follow it. Its hard rules override anything else.
2. Run the tool only as `python panelctl.py ...` from `{{REPO_PATH}}` (never raw adb on the panel).
3. Fast path when the laptop is connected to the panel: `python panelctl.py auto` shows the plan; run it again with `--yes` after the person agrees.
4. Ask the person to confirm on the car's screen: picture, touch, sound and microphone. Do not claim success before they do.
