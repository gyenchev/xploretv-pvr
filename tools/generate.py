#!/usr/bin/env python3
"""Generate A1 M3U/XMLTV outside Kodi for development and smoke tests.

This uses the same state file as the Kodi add-on when A1_DEV_PROFILE points to
the add-on profile. It reads credentials from .env or the environment.
"""
import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADDON_PATH = os.path.join(ROOT, "plugin.video.a1xploretv")
sys.path.insert(0, ADDON_PATH)


def load_env():
    path = os.path.join(ROOT, ".env")
    if not os.path.exists(path):
        return
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key, value = key.strip(), value.strip()
            if key == "username":
                os.environ.setdefault("A1_USERNAME", value)
            elif key == "password":
                os.environ.setdefault("A1_PASSWORD", value)
            else:
                os.environ.setdefault(key, value)


def main():
    load_env()
    from lib.a1 import A1Client
    from lib.config import Settings
    from lib.generator import generate_all
    from lib.operators import state_file
    from lib.state import State

    parser = argparse.ArgumentParser()
    parser.add_argument("--channels", help="comma-separated channel ids (default from A1_CHANNEL_FILTER)")
    parser.add_argument("--past-days", type=int)
    parser.add_argument("--future-days", type=int)
    parser.add_argument("--refresh-hours", type=int)
    args = parser.parse_args()

    if args.channels is not None:
        os.environ["A1_CHANNEL_FILTER"] = args.channels
    if args.past_days is not None:
        os.environ["A1_EPG_PAST_DAYS"] = str(args.past_days)
    if args.future_days is not None:
        os.environ["A1_EPG_FUTURE_DAYS"] = str(args.future_days)
    if args.refresh_hours is not None:
        os.environ["A1_REFRESH_HOURS"] = str(args.refresh_hours)

    settings = Settings()
    state = State(state_file(settings))
    client = A1Client(settings, state)

    def progress(done, total, text):
        print("[%d/%d] %s" % (done, total, text), flush=True)

    stats = generate_all(client, settings, progress)
    print("channels=%d events=%d seconds=%s" % (stats["channels"], stats["events"], stats["seconds"]))
    print("m3u=%s" % stats["m3u_path"])
    print("epg=%s" % stats["epg_path"])


if __name__ == "__main__":
    main()
