# -*- coding: utf-8 -*-
"""Small compatibility helpers so the add-on can also be exercised outside Kodi."""
import os

try:
    import xbmc
    import xbmcaddon
    import xbmcvfs
    KODI = True
except ImportError:  # development / unit tests
    xbmc = None
    xbmcaddon = None
    xbmcvfs = None
    KODI = False

ADDON_ID = "plugin.video.a1xploretv"

if KODI:
    ADDON = xbmcaddon.Addon(ADDON_ID)
else:
    ADDON = None


def log(message, level=None):
    if KODI:
        xbmc.log("[A1 PVR] " + str(message), level if level is not None else xbmc.LOGINFO)
    else:
        print("[A1 PVR] " + str(message))


def translate_path(path):
    if KODI and hasattr(xbmcvfs, "translatePath"):
        return xbmcvfs.translatePath(path)
    return os.path.expanduser(path)


def profile_dir():
    if KODI:
        return translate_path(ADDON.getAddonInfo("profile"))
    explicit = os.environ.get("A1_DEV_PROFILE")
    if explicit:
        return explicit
    return os.path.join(os.getcwd(), ".dev_state")


def addon_path():
    if KODI:
        return ADDON.getAddonInfo("path")
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def ensure_dir(path):
    if KODI:
        if not xbmcvfs.exists(path):
            xbmcvfs.mkdirs(path)
    else:
        os.makedirs(path, exist_ok=True)


def atomic_write(path, text):
    tmp = path + ".tmp"
    if KODI:
        f = xbmcvfs.File(tmp, "w")
        try:
            f.write(text)
        finally:
            f.close()
        if xbmcvfs.exists(path):
            xbmcvfs.delete(path)
        xbmcvfs.rename(tmp, path)
    else:
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(text)
        os.replace(tmp, path)


def read_query(name):
    path = os.path.join(addon_path(), "resources", "queries", name)
    if KODI:
        f = xbmcvfs.File(path)
        try:
            return f.read()
        finally:
            f.close()
    with open(path, "r", encoding="utf-8") as fh:
        return fh.read()
