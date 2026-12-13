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

# Two processes write this file: the plugin (short-lived, on every zap) and the
# background service. Every write must therefore merge into the file on disk
# instead of saving this process's whole snapshot, otherwise a stale snapshot
# resurrects an old playback_session_id and the next channel switch releases
# the wrong (already dead) session.
LOCK_TIMEOUT = 2.0
LOCK_STALE = 30.0


class State:
    def __init__(self, filename="state.json"):
        self.dir = profile_dir()
        ensure_dir(self.dir)
        self.path = os.path.join(self.dir, filename)
        self.data = {}
        self.load()

    def _read(self):
        """Return the state file contents without touching ``self.data``."""
        try:
            if KODI and xbmcvfs is not None:
                if xbmcvfs.exists(self.path):
                    f = xbmcvfs.File(self.path)
                    try:
                        return json.loads(f.read() or "{}")
                    finally:
                        f.close()
            elif os.path.exists(self.path):
                with open(self.path, "r", encoding="utf-8") as fh:
                    return json.load(fh)
        except Exception as exc:
            log("failed to read state: %s" % exc)
            return None
        return {}

    def load(self):
        # Take the same lock as writers so a read never lands inside another
        # process's delete/rename window and sees an empty state.
        lock = self._lock()
        try:
            self.data = self._read() or {}
        finally:
            self._unlock(lock)

    def reload(self):
        """Pick up changes written by the other Kodi process."""
        self.load()

    def save(self):
        try:
            atomic_write(self.path, json.dumps(self.data, ensure_ascii=False, indent=2))
        except Exception as exc:
            log("failed to save state: %s" % exc)

    def _lock(self):
        """Best-effort cross-process lock; returns the lock path or None."""
        path = self.path + ".lock"
        deadline = time.time() + LOCK_TIMEOUT
        while True:
            try:
                fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, str(os.getpid()).encode("ascii"))
                os.close(fd)
                return path
            except FileExistsError:
                try:
                    if time.time() - os.path.getmtime(path) > LOCK_STALE:
                        os.remove(path)
                        continue
                except OSError:
                    pass
                if time.time() >= deadline:
                    log("state lock timeout; continuing without it")
                    return None
                time.sleep(0.02)
            except OSError as exc:
                log("state lock unavailable: %s" % exc)
                return None

    def _unlock(self, path):
        if not path:
            return
        try:
            os.remove(path)
        except OSError:
            pass

    def _mutate(self, values=None, remove=()):
        """Apply changes on top of the current file, preserving other writers' keys."""
        lock = self._lock()
        try:
            data = self._read()
            if data is None:
                data = dict(self.data)
            changed = False
            for key, value in (values or {}).items():
                if data.get(key) != value:
                    data[key] = value
                    changed = True
            for key in remove:
                if key in data:
                    data.pop(key, None)
                    changed = True
            self.data = data
            if changed:
                self.save()
        finally:
            self._unlock(lock)

    def get(self, key, default=None):
        return self.data.get(key, default)

    def set(self, key, value):
        self._mutate({key: value})

    def update(self, values):
        self._mutate(values)

    def clear_session(self):
        self._mutate(remove=("user_id", "session_id", "timeout", "auth_cookies"))

    def mark_generated(self, channels, events):
        self._mutate({
            "last_generated": int(time.time()),
            "channel_count": channels,
            "event_count": events,
        })

    def clear_playback(self):
        self._mutate(remove=(
            "playback_session_id",
            "playback_heartbeat_url",
            "playback_heartbeat_interval",
            "playback_heartbeat_include_auth",
            "playback_started",
            "playback_last_heartbeat",
            "playback_kind",
        ))
