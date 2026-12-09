# -*- coding: utf-8 -*-
"""Persistent runtime state (device/session/profile/playback)."""
import json
import os
import time

from .util import KODI, atomic_write, ensure_dir, log, profile_dir

try:
    import xbmcvfs
except ImportError:
    xbmcvfs = None


class State:
    def __init__(self, filename="state.json"):
        self.dir = profile_dir()
        ensure_dir(self.dir)
        self.path = os.path.join(self.dir, filename)
        self.data = {}
        self.load()

    def load(self):
        try:
            if KODI and xbmcvfs is not None:
                if xbmcvfs.exists(self.path):
                    f = xbmcvfs.File(self.path)
                    try:
                        self.data = json.loads(f.read() or "{}")
                    finally:
                        f.close()
            elif os.path.exists(self.path):
                with open(self.path, "r", encoding="utf-8") as fh:
                    self.data = json.load(fh)
        except Exception as exc:
            log("failed to load state: %s" % exc)
            self.data = {}

    def save(self):
        try:
            atomic_write(self.path, json.dumps(self.data, ensure_ascii=False, indent=2))
        except Exception as exc:
            log("failed to save state: %s" % exc)

    def get(self, key, default=None):
        return self.data.get(key, default)

    def set(self, key, value):
        if self.data.get(key) != value:
            self.data[key] = value
            self.save()

    def update(self, values):
        self.data.update(values)
        self.save()

    def clear_session(self):
        for key in ("user_id", "session_id", "timeout"):
            self.data.pop(key, None)
        self.save()

    def mark_generated(self, channels, events):
        self.data["last_generated"] = int(time.time())
        self.data["channel_count"] = channels
        self.data["event_count"] = events
        self.save()

    def clear_playback(self):
        for key in (
            "playback_session_id",
            "playback_heartbeat_url",
            "playback_heartbeat_interval",
            "playback_heartbeat_include_auth",
            "playback_started",
            "playback_last_heartbeat",
            "playback_kind",
        ):
            self.data.pop(key, None)
        self.save()
