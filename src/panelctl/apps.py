"""The only apps this tool will download, install, launch or remove. Nothing else is accepted."""
from __future__ import annotations

# Owners and repositories are fixed here on purpose: a download from anywhere else is refused.
APPS = {
    "diplay": {
        "title": "DiPlay (CarPlay receiver for Android head units)",
        "package": "com.shihab.diplay",
        "repo": "shihabal3amri/DiPlay",
        "website": "https://shihabal3amri.github.io/DiPlay/",
        "notes": "Stated scope is BYD; other brands are unsupported by its author but some work. Check its own docs.",
        # What a person must still do after 'auto', in order. Taken from DiPlay's own guide.
        "next_steps": [
            "Plug the iPhone into a USB DATA port with a data cable.",
            "Tap Trust / allow on the iPhone and approve any USB or VPN prompt on the panel.",
        ],
        "picture_help": "If the picture is pink, grey or green, or wireless fails: docs/TROUBLESHOOTING.md.",
        "hints": {"INSTALL_FAILED_OLDER_SDK": "DiPlay needs Android 7.0 or newer."},
    },
    "diauto": {
        "title": "DiAuto (Android Auto receiver for BYD DiLink)",
        # Application ID stated in DiAuto's own README. Not checked on a device by this project.
        "package": "com.andrerinas.headunitrevived",
        "repo": "shihabal3amri/DiAuto",
        "website": "https://shihabal3amri.github.io/DiAuto/",
        "notes": "Made for BYD DiLink; its author tested only BYD DiLink 5.1 on Android 13. Other panels are unverified.",
        # From DiAuto's docs/INSTALL.md. It works with an Android phone that supports Android Auto, not an iPhone.
        # The overlay permission cannot be granted by this tool; DiAuto asks for it on screen.
        "next_steps": [
            "On the phone (it must support Android Auto): turn Bluetooth and Wi-Fi on, then pair it in the CAR's "
            "Bluetooth settings.",
            "Open DiAuto on the panel, allow the overlay permission and anything else it asks for on screen, then tap "
            "Connect phone. Accept Android Auto's first-connection prompts on the phone.",
            "For a wired connection use a USB DATA cable and choose Connect with USB.",
        ],
        "picture_help": "If the picture is wrong, try the other View Mode in DiAuto's Display and performance settings; "
                        "if wireless keeps failing, see docs/INSTALL.md in the DiAuto repository.",
        "hints": {
            "INSTALL_FAILED_UPDATE_INCOMPATIBLE": (
                "For DiAuto this usually means a private preview build, or the upstream Open Headunit app (same "
                "application ID, different key), is on the panel. Its guide says to export the settings from that app "
                "first, then uninstall it and install the public build; pairing may need repeating. Do not remove the "
                "official BYD phone app: it is unrelated."),
        },
    },
}

# Hosts a release download may come from (GitHub's own API and release storage).
ALLOWED_HOSTS = (
    "api.github.com",
    "github.com",
    "objects.githubusercontent.com",
    "release-assets.githubusercontent.com",
)

# Packages of other projection apps, only used to tell the user what is already installed.
KNOWN_PROJECTION_PACKAGES = (
    "com.shihab.diplay",
    "com.carlinkit.autokit",
    "com.autokit.carlink",
    "com.google.android.projection.gearhead",
)
