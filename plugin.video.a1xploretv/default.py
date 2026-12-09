# -*- coding: utf-8 -*-
"""A1 Xplore TV PVR add-on entry point."""
import datetime
import os
import sys
import urllib.parse

import xbmc
import xbmcaddon
import xbmcgui
import xbmcplugin
import xbmcvfs

ADDON = xbmcaddon.Addon()
ADDON_PATH = ADDON.getAddonInfo("path")
if ADDON_PATH not in sys.path:
    sys.path.insert(0, ADDON_PATH)

from lib.a1 import A1Client, A1Error
from lib.config import Settings
from lib.generator import generate_all
from lib.iptvsimple import INSTANCE_NAME as IPTV_INSTANCE_NAME
from lib.iptvsimple import configure as configure_iptvsimple
from lib.state import State
from lib.util import log, profile_dir, translate_path

SETTINGS = Settings()
STATE = State()
CLIENT = A1Client(SETTINGS, STATE)

MENU = [
    "Generate playlist & EPG now",
    "Configure IPTV Simple Client",
    "Show account / device status",
    "Recreate session",
    "Open settings",
]


def _progress_dialog():
    dialog = xbmcgui.DialogProgressBG()
    dialog.create("A1 Xplore TV", "Starting...")

    def update(done, total, text):
        percent = int((done / float(total)) * 100) if total else 0
        dialog.update(percent, "A1 Xplore TV", text or "")

    return dialog, update


def do_generate():
    if not SETTINGS.get("username") or not SETTINGS.get("password"):
        xbmcgui.Dialog().ok("A1 Xplore TV", "Enter your A1 username and password in the add-on settings first.")
        ADDON.openSettings()
        return
    dialog, progress = _progress_dialog()
    try:
        stats = generate_all(CLIENT, SETTINGS, progress)
        note = ""
        if SETTINGS.get_bool("auto_configure_iptvsimple", True):
            try:
                configure_iptvsimple(stats["m3u_path"], stats["epg_path"], SETTINGS)
                note = "\n\nIPTV Simple: configured the \"%s\" instance." % IPTV_INSTANCE_NAME
            except Exception as exc:
                log("IPTV Simple configuration failed: %s" % exc, xbmc.LOGERROR)
                note = "\n\nIPTV Simple configuration failed:\n%s" % exc
        xbmcgui.Dialog().ok(
            "A1 Xplore TV",
            "Generated %d channels and %d programmes.\n\n%s\n%s%s\n\nIf channels do not appear, restart Kodi."
            % (stats["channels"], stats["events"], stats["m3u_path"], stats["epg_path"], note),
        )
    except Exception as exc:
        log("generation failed: %s" % exc, xbmc.LOGERROR)
        xbmcgui.Dialog().ok("A1 Xplore TV", "Generation failed:\n%s" % exc)
    finally:
        dialog.close()


def do_configure():
    profile = profile_dir()
    m3u_path = os.path.join(profile, "playlist.m3u")
    epg_path = os.path.join(profile, "epg.xml")
    if not os.path.exists(m3u_path) or not os.path.exists(epg_path):
        xbmcgui.Dialog().ok("A1 Xplore TV", "Generate the playlist and EPG first.")
        return
    try:
        path = configure_iptvsimple(m3u_path, epg_path, SETTINGS)
        xbmcgui.Dialog().ok(
            "A1 Xplore TV",
            "IPTV Simple Client configured.\n\nInstance: %s\n%s\n\nKodi reloaded PVR IPTV Simple. If no channels appear, restart Kodi."
            % (IPTV_INSTANCE_NAME, path),
        )
    except Exception as exc:
        log("IPTV Simple configuration failed: %s" % exc, xbmc.LOGERROR)
        xbmcgui.Dialog().ok("A1 Xplore TV", "Configuration failed:\n%s" % exc)


def do_status():
    last = int(STATE.get("last_generated") or 0)
    last_text = time_text(last) if last else "never"
    lines = [
        "Device: %s" % (STATE.get("device_id") or "not registered"),
        "User: %s" % (STATE.get("user_id") or "-"),
        "Profile: %s" % (STATE.get("profile_id") or "-"),
        "Channel list: %s" % (STATE.get("channel_list_id") or "-"),
        "Session expires: %s" % (time_text(int(STATE.get("timeout") or 0)) if STATE.get("timeout") else "-"),
        "Last generated: %s" % last_text,
        "Channels: %s" % (STATE.get("channel_count") or 0),
        "Programmes: %s" % (STATE.get("event_count") or 0),
        "",
        "M3U: %s" % (STATE.get("m3u_path_display") or os.path.join(profile_dir(), "playlist.m3u")),
        "EPG: %s" % (STATE.get("epg_path_display") or os.path.join(profile_dir(), "epg.xml")),
    ]
    xbmcgui.Dialog().textviewer("A1 Xplore TV status", "\n".join(lines))


def do_recreate_session():
    if not SETTINGS.get("username") or not SETTINGS.get("password"):
        xbmcgui.Dialog().ok("A1 Xplore TV", "Enter your A1 username and password in the add-on settings first.")
        ADDON.openSettings()
        return
    try:
        # Drop the cached token so the next login re-authenticates, and
        # re-registers the device when A1 no longer knows it.
        STATE.clear_session()
        CLIENT.ensure_session()
        xbmcgui.Dialog().ok(
            "A1 Xplore TV",
            "Session recreated.\n\nDevice: %s\nUser: %s"
            % (STATE.get("device_id") or "not registered", STATE.get("user_id") or "-"),
        )
    except Exception as exc:
        log("session recreation failed: %s" % exc, xbmc.LOGERROR)
        xbmcgui.Dialog().ok("A1 Xplore TV", "Could not recreate the session:\n%s" % exc)


def time_text(epoch):
    if not epoch:
        return "-"
    import datetime
    return datetime.datetime.fromtimestamp(epoch).strftime("%Y-%m-%d %H:%M:%S")


def _stream_seconds(info):
    """Duration between A1 streamStart and streamEnd, or 0 if unavailable."""
    try:
        start = datetime.datetime.fromisoformat(str(info.get("streamStart")).replace("Z", "+00:00"))
        end = datetime.datetime.fromisoformat(str(info.get("streamEnd")).replace("Z", "+00:00"))
        return max(0, int((end - start).total_seconds()))
    except (TypeError, ValueError):
        return 0


def do_play(handle, params):
    channel_id = (params.get("channel_id") or [None])[0]
    event_id = (params.get("event_id") or [None])[0]
    if not channel_id and not event_id:
        xbmcgui.Dialog().ok("A1 Xplore TV", "Missing channel_id or event_id")
        xbmcplugin.setResolvedUrl(handle, False, xbmcgui.ListItem())
        return
    try:
        if event_id:
            info = CLIENT.catchup_event(event_id)
            start_offset = int(((info.get("event") or {}).get("startOverTVBeforeTime")) or 0)
            if not SETTINGS.get_bool("catchup_trim_preroll", True):
                start_offset = 0
        else:
            info = CLIENT.play_channel(channel_id)
            start_offset = 0
        url = info.get("url")
        if not url:
            raise A1Error("A1 returned an empty stream URL")

        li = xbmcgui.ListItem(path=url, offscreen=True)
        li.setMimeType("application/dash+xml")
        li.setContentLookup(False)
        li.setProperty("inputstream", "inputstream.adaptive")
        li.setProperty("inputstream.adaptive.manifest_type", "mpd")
        license_url = CLIENT.license_url()
        kodi_major = 0
        try:
            kodi_major = int(xbmc.getInfoLabel("System.BuildVersion").split(".")[0])
        except Exception:
            pass
        if kodi_major >= 21:
            li.setProperty("inputstream.adaptive.drm_legacy", "com.widevine.alpha|%s|" % license_url)
        else:
            li.setProperty("inputstream.adaptive.license_type", "com.widevine.alpha")
            li.setProperty("inputstream.adaptive.license_key", license_url + "||R{SSM}|")
        max_bandwidth = SETTINGS.get_int("max_bandwidth", 0)
        if max_bandwidth > 0:
            li.setProperty("inputstream.adaptive.max_bandwidth", str(max_bandwidth))
        if start_offset:
            # A1 catch-up assets include a few minutes before the EPG event.
            # A plain "StartOffset" property is not copied from a resolved
            # plugin item by Kodi, so set a resume point: Kodi then starts
            # playback at that offset.
            #
            # Target one second before the event start: inputstream.adaptive
            # rounds a seek up to the next segment boundary, so this lands on
            # the boundary just before the programme (a sub-second overlap)
            # instead of a few seconds into it. That makes consecutive
            # catch-up programmes join without a jump.
            seek_to = max(0, start_offset - 1)
            try:
                total = _stream_seconds(info)
                tag = li.getVideoInfoTag()
                # Kodi only treats a resume point as set when the total
                # duration is positive (CBookmark::IsSet).
                tag.setResumePoint(float(seek_to), float(total))
                log("catchup resume point %ss of %ss (asset pre-roll %ss)" % (seek_to, total, start_offset))
            except AttributeError:
                li.setProperty("StartOffset", str(start_offset))
                li.setProperty("ResumeTime", str(start_offset))

        cdm_path = translate_path("special://home/cdm/libwidevinecdm.dylib")
        cdm_exists = xbmcvfs.exists(cdm_path)
        if cdm_exists:
            log("Widevine CDM present; skipping inputstreamhelper check")
        else:
            try:
                import inputstreamhelper
                helper = inputstreamhelper.Helper("mpd", drm="com.widevine.alpha")
                if not helper.check_inputstream():
                    raise A1Error("InputStream Adaptive / Widevine is not available")
            except ImportError:
                log("inputstreamhelper is not installed; trying playback anyway")
            except Exception as exc:
                raise A1Error("Widevine setup failed: %s" % exc)

        log("resolving %s playback for %s" % ("catchup" if event_id else "live", event_id or channel_id))
        xbmcplugin.setResolvedUrl(handle, True, li)
    except Exception as exc:
        log("playback failed: %s" % exc, xbmc.LOGERROR)
        xbmcgui.Dialog().notification("A1 Xplore TV", str(exc), xbmcgui.NOTIFICATION_ERROR, 8000)
        xbmcplugin.setResolvedUrl(handle, False, xbmcgui.ListItem())


def main():
    base_url = sys.argv[0]
    handle = int(sys.argv[1]) if len(sys.argv) > 1 else -1
    query = sys.argv[2][1:] if len(sys.argv) > 2 and sys.argv[2].startswith("?") else (sys.argv[2] if len(sys.argv) > 2 else "")
    params = urllib.parse.parse_qs(query)

    if params.get("channel_id") or params.get("event_id"):
        do_play(handle, params)
        return

    choice = xbmcgui.Dialog().select("A1 Xplore TV", MENU)
    if choice == 0:
        do_generate()
    elif choice == 1:
        do_configure()
    elif choice == 2:
        do_status()
    elif choice == 3:
        do_recreate_session()
    elif choice == 4:
        ADDON.openSettings()
    if handle >= 0:
        xbmcplugin.endOfDirectory(handle, succeeded=True)


if __name__ == "__main__":
    main()
