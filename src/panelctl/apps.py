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
    },
    "diauto": {
        "title": "DiAuto (Android Auto receiver for BYD DiLink)",
        # Application ID stated in DiAuto's own README. Not checked on a device by this project.
        "package": "com.andrerinas.headunitrevived",
        "repo": "shihabal3amri/DiAuto",
        "website": "https://shihabal3amri.github.io/DiAuto/",
        "notes": "Made for BYD DiLink; not reported as tested on other cars.",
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
