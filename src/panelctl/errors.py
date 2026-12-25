"""Plain-language explanations for the install failures people actually meet."""
from __future__ import annotations

EXPLANATIONS = (
    ("INSTALL_FAILED_UPDATE_INCOMPATIBLE",
     "The panel already has this app, signed with a different key, so it cannot be updated in place. Do not uninstall yet: "
     "save any diagnostic report from the app first, because uninstalling erases its settings and pairing records. "
     "Then run 'uninstall' (with --yes) and install again."),
    ("INSTALL_FAILED_VERSION_DOWNGRADE",
     "The panel already has a newer version than the one downloaded. Nothing was changed; keep the newer one."),
    ("INSTALL_FAILED_OLDER_SDK",
     "This Android version is too old for the app (its author sets the minimum). Nothing was changed."),
    ("INSTALL_FAILED_NO_MATCHING_ABIS",
     "The app does not include code for this panel's processor type, so it cannot run here."),
    ("INSTALL_FAILED_INSUFFICIENT_STORAGE",
     "The panel is out of storage. Free some space in its settings (clear caches, remove unused apps) and try again."),
    ("INSTALL_FAILED_USER_RESTRICTED",
     "The panel's firmware blocks installing apps this way. Try the no-cable path (docs/GUIDE.md) or 'stick'. "
     "This project does not bypass such locks."),
    ("INSTALL_FAILED_VERIFICATION_FAILURE",
     "The panel's own app check rejected the file. Check its security settings for 'install unknown apps' or app verification."),
    ("INSTALL_PARSE_FAILED",
     "The file could not be read as an app; it may be damaged. Run 'fetch' again."),
)


def explain(message: str, app: str = "") -> str:
    """A helpful sentence for an adb install error, or the original message when it is not a known one.

    ``app`` adds that app's own advice for the same error, if its documentation has any."""
    from .apps import APPS
    for code, text in EXPLANATIONS:
        if code in message:
            extra = APPS.get(app, {}).get("hints", {}).get(code, "")
            return f"{text} {extra}".rstrip() + f" (adb said: {code})"
    return message
