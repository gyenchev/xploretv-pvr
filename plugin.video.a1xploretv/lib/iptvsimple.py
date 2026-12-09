# -*- coding: utf-8 -*-
"""Write PVR IPTV Simple Client instance settings.

A dedicated instance is created instead of modifying whatever instance the
user already has. That avoids clobbering another provider's playlist and makes
the A1 setup easy to identify in Kodi's PVR client list.
"""
import json
import os
import re
import shutil
import time
import xml.etree.ElementTree as ET

from .util import KODI, atomic_write, ensure_dir, log, translate_path

try:
    import xbmc
except ImportError:  # development / unit tests
    xbmc = None

PVR_ADDON_ID = "pvr.iptvsimple"
INSTANCE_NAME = "A1 Xplore TV"
INSTANCE_FILE_RE = re.compile(r"^instance-settings-(\d+)\.xml$")


def _set(root, key, value):
    node = root.find("./setting[@id='%s']" % key)
    if node is None:
        node = ET.SubElement(root, "setting", {"id": key})
    node.text = str(value)


def _instance_name(root):
    return (root.findtext("./setting[@id='kodi_addon_instance_name']") or "").strip()


def _instances_dir():
    return translate_path("special://profile/addon_data/pvr.iptvsimple")


def _read_instance(path):
    try:
        return ET.parse(path).getroot()
    except Exception:
        return None


def _find_instance(directory, m3u_path):
    """Return (number, path, root) for the A1 instance, or a new one.

    An instance named ``A1 Xplore TV`` wins. If the user renamed it, an
    instance already pointing at our playlist is reused instead of creating a
    duplicate.
    """
    numbers = []
    playlist_match = None
    if os.path.isdir(directory):
        for name in sorted(os.listdir(directory)):
            match = INSTANCE_FILE_RE.match(name)
            if not match:
                continue
            number = int(match.group(1))
            numbers.append(number)
            path = os.path.join(directory, name)
            root = _read_instance(path)
            if root is None:
                continue
            if _instance_name(root) == INSTANCE_NAME:
                return number, path, root
            if playlist_match is None:
                configured = (root.findtext("./setting[@id='m3uPath']") or "").strip()
                if configured and configured == m3u_path:
                    playlist_match = (number, path, root)

    if playlist_match is not None:
        return playlist_match

    number = max(numbers, default=0) + 1
    path = os.path.join(directory, "instance-settings-%d.xml" % number)
    return number, path, ET.Element("settings", {"version": "2"})


def _pvr_installed():
    if not KODI:
        return True
    if xbmc is not None:
        try:
            if xbmc.getCondVisibility("System.HasAddon(%s)" % PVR_ADDON_ID):
                return True
        except Exception:
            pass
    return os.path.exists(
        translate_path("special://home/addons/%s/addon.xml" % PVR_ADDON_ID)
    )


def _set_addon_enabled(enabled):
    if not KODI or xbmc is None:
        return False
    try:
        result = xbmc.executeJSONRPC(json.dumps({
            "jsonrpc": "2.0",
            "method": "Addons.SetAddonEnabled",
            "params": {"addonid": PVR_ADDON_ID, "enabled": bool(enabled)},
            "id": 1,
        }))
        return '"result":"OK"' in result or '"result": "OK"' in result
    except Exception as exc:
        log("could not set %s enabled=%s: %s" % (PVR_ADDON_ID, enabled, exc))
        return False


def _reload_pvr():
    """Make Kodi re-read IPTV Simple instance files.

    Disabling and enabling the PVR client is enough to pick up a new instance,
    so a full Kodi restart is normally not needed.
    """
    _set_addon_enabled(False)
    time.sleep(1)
    return _set_addon_enabled(True)


def configure(m3u_path, epg_path, settings, base_dir=None):
    if base_dir:
        directory = base_dir
    else:
        if not _pvr_installed():
            raise RuntimeError(
                "PVR IPTV Simple Client is not installed. Install it from "
                "Kodi's add-on repository, then run auto-configure again."
            )
        directory = _instances_dir()

    ensure_dir(directory)
    number, path, root = _find_instance(directory, m3u_path)

    if os.path.exists(path):
        try:
            shutil.copy2(path, path + ".a1.bak")
        except Exception as exc:
            log("could not back up IPTV Simple settings: %s" % exc)

    _set(root, "kodi_addon_instance_name", INSTANCE_NAME)
    _set(root, "kodi_addon_instance_enabled", "true")

    _set(root, "m3uPathType", "0")
    _set(root, "m3uPath", m3u_path)
    _set(root, "m3uUrl", "")
    _set(root, "m3uCache", "false")
    _set(root, "m3uRefreshMode", "1")
    _set(root, "m3uRefreshIntervalMins", "60")
    _set(root, "startNum", "1")
    _set(root, "numberByOrder", "false")

    _set(root, "epgPathType", "0")
    _set(root, "epgPath", epg_path)
    _set(root, "epgUrl", "")
    _set(root, "epgCache", "false")
    _set(root, "epgTimeShift", "0")
    _set(root, "epgTSOverride", "false")
    _set(root, "epgIgnoreCaseForChannelIds", "true")

    _set(root, "logoPathType", "0")
    _set(root, "logoPath", "")
    _set(root, "logoBaseUrl", "")
    _set(root, "useLogosLocalPathOnly", "false")
    _set(root, "logoFromEpg", "1")

    _set(root, "mediaEnabled", "false")
    _set(root, "tvGroupMode", "0")

    _set(root, "catchupEnabled", "true")
    _set(root, "catchupQueryFormat", "")
    _set(root, "catchupDays", str(max(0, settings.get_int("catchup_days", 7))))
    _set(root, "allChannelsCatchupMode", "0")
    _set(root, "catchupOverrideMode", "0")
    _set(root, "catchupCorrection", "0")
    _set(root, "catchupPlayEpgAsLive", "false")
    _set(root, "catchupWatchEpgBeginBufferMins", "0")
    _set(root, "catchupWatchEpgEndBufferMins", "0")
    _set(root, "catchupOnlyOnFinishedProgrammes", "false")

    # Kodi's local timeshift uses inputstream.ffmpegdirect, which cannot play
    # Widevine DASH. Live seeking is provided by inputstream.adaptive itself.
    for key in ("timeshiftEnabled", "timeshiftEnabledAll", "timeshiftEnabledHttp",
                "timeshiftEnabledUdp", "timeshiftEnabledCustom"):
        _set(root, key, "false")

    try:
        ET.indent(root)
    except AttributeError:
        pass
    xml = ET.tostring(root, encoding="utf-8")
    atomic_write(path, xml.decode("utf-8"))
    log("configured IPTV Simple instance %d (%s) at %s" % (number, INSTANCE_NAME, path))

    if not base_dir:
        if not _reload_pvr():
            log("PVR IPTV Simple could not be reloaded; restart Kodi to apply the settings")
    return path
