# -*- coding: utf-8 -*-
"""Background service: EPG refresh and playback heartbeat."""
import os
import sys
import threading
import time

import xbmc
import xbmcaddon

_ADDON = xbmcaddon.Addon()
_ADDON_PATH = _ADDON.getAddonInfo("path")
if _ADDON_PATH not in sys.path:
    sys.path.insert(0, _ADDON_PATH)

from lib.a1 import A1Client
from lib.config import Settings
from lib.generator import generate_all
from lib.iptvsimple import configure as configure_iptvsimple
from lib.operators import get_operator, state_file
from lib.state import State
from lib.util import log, profile_dir

SETTINGS = Settings()
STATE = State(state_file(SETTINGS))
CLIENT = A1Client(SETTINGS, STATE)
MONITOR = xbmc.Monitor()
PLAYER = xbmc.Player()

_OPERATOR = get_operator(SETTINGS)
_LOCK = os.path.join(profile_dir(), "generate.lock")
_THREAD = None
_LAST_GENERATION_CHECK = 0


def _lock_acquire():
    try:
        fd = os.open(_LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.write(fd, str(int(time.time())).encode("ascii"))
        os.close(fd)
        return True
    except FileExistsError:
        try:
            if time.time() - os.path.getmtime(_LOCK) > 3600:
                os.remove(_LOCK)
                return _lock_acquire()
        except OSError:
            pass
        return False


def _lock_release():
    try:
        os.remove(_LOCK)
    except OSError:
        pass


def _generation_worker():
    try:
        if not SETTINGS.get("username") or not SETTINGS.get("password"):
            return
        stats = generate_all(CLIENT, SETTINGS)
        if SETTINGS.get_bool("auto_configure_iptvsimple", True):
            try:
                configure_iptvsimple(stats["m3u_path"], stats["epg_path"], SETTINGS)
            except Exception as exc:
                log("IPTV Simple configuration failed: %s" % exc, xbmc.LOGERROR)
        log("background generation completed: %s channels, %s events" % (stats["channels"], stats["events"]))
    except Exception as exc:
        log("background generation failed: %s" % exc, xbmc.LOGERROR)
    finally:
        _lock_release()


def _maybe_generate():
    global _THREAD
    if _THREAD is not None and _THREAD.is_alive():
        return
    if not SETTINGS.get_bool("auto_generate", True):
        return
    if not SETTINGS.get("username") or not SETTINGS.get("password"):
        return
    if PLAYER.isPlaying():
        return
    hours = max(1, SETTINGS.get_int("refresh_hours", 12))
    last = int(STATE.get("last_generated") or 0)
    if last and time.time() - last < hours * 3600:
        return
    if not _lock_acquire():
        return
    _THREAD = threading.Thread(target=_generation_worker, name="a1-pvr-generate")
    _THREAD.daemon = True
    _THREAD.start()


def _heartbeat():
    session_id = STATE.get("playback_session_id")
    if not session_id:
        return
    playing = PLAYER.isPlaying()
    now = int(time.time())
    if not SETTINGS.get_bool("heartbeat", True):
        if not playing and now - int(STATE.get("playback_started") or now) > 180:
            CLIENT.stop_playback(session_id)
        return
    last = int(STATE.get("playback_last_heartbeat") or 0)
    interval = max(30, int(STATE.get("playback_heartbeat_interval") or 240))
    if playing:
        if now - last >= interval:
            if not CLIENT.heartbeat():
                # Space retries by the A1 interval, not by the 30s loop.
                STATE.set("playback_last_heartbeat", now)
                failures = int(STATE.get("playback_heartbeat_failures") or 0) + 1
                STATE.set("playback_heartbeat_failures", failures)
                if failures >= 3:
                    log("heartbeat failed three times; stopping playback session")
                    CLIENT.stop_playback(session_id)
                    STATE.clear_playback()
            else:
                STATE.set("playback_heartbeat_failures", 0)
    else:
        # Kodi may briefly report stopped while switching streams.
        if now - int(STATE.get("playback_started") or now) > 90:
            log("playback is no longer active; releasing A1 session")
            CLIENT.stop_playback(session_id)


def _sync_operator():
    """Swap state and client when the operator setting changes.

    Kodi keeps the service process alive across settings changes. Wait until
    any running generation has finished so it keeps the old client throughout.
    """
    global STATE, CLIENT, _OPERATOR
    operator = get_operator(SETTINGS)
    if operator == _OPERATOR:
        return
    if _THREAD is not None and _THREAD.is_alive():
        return
    log("operator changed from %s to %s; reloading state" % (_OPERATOR, operator))
    session_id = STATE.get("playback_session_id")
    if session_id:
        try:
            CLIENT.stop_playback(session_id)
        except Exception as exc:
            log("failed to stop previous operator playback: %s" % exc)
    _OPERATOR = operator
    STATE = State(state_file(SETTINGS))
    CLIENT = A1Client(SETTINGS, STATE)


def main():
    log("service started")
    # Let Kodi finish starting up.
    if MONITOR.waitForAbort(15):
        return
    while not MONITOR.abortRequested():
        try:
            _sync_operator()
            # The plugin updates the active state file on every zap. Reload it so the
            # heartbeat and session release always use the current session.
            STATE.reload()
            _heartbeat()
        except Exception as exc:
            log("heartbeat loop error: %s" % exc)
        try:
            _maybe_generate()
        except Exception as exc:
            log("generation check error: %s" % exc)
        if MONITOR.waitForAbort(30):
            break
    try:
        _sync_operator()
        STATE.reload()
        CLIENT.stop_playback(STATE.get("playback_session_id"))
    except Exception:
        pass
    log("service stopped")


if __name__ == "__main__":
    main()
