#!/usr/bin/env python3
"""Regroup an existing A1 M3U using genres from an existing XMLTV file.

No A1 API calls are made. Uses the same airtime-weighted heuristic as the
add-on: past-week programme durations, broad genre buckets, ads ignored, and
"Общи" when no broad group reaches the minimum share.
"""
import argparse
import collections
import datetime
import os
import re
import sys
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "plugin.video.a1xploretv"))

from lib.generator import _clean_m3u, channel_group_override, choose_group  # noqa: E402
from lib.operators import OPERATORS  # noqa: E402


def parse_xmltv_time(value):
    text = str(value or "").strip()
    match = re.match(r"^(\d{14})\s*([+-]\d{4})?$", text)
    if not match:
        return None
    stamp = match.group(1)
    offset = match.group(2) or "+0000"
    try:
        return datetime.datetime.strptime(stamp + " " + offset, "%Y%m%d%H%M%S %z")
    except ValueError:
        return None


def epg_events(epg_path):
    events = collections.defaultdict(list)
    tree = ET.parse(epg_path)
    for programme in tree.getroot().findall("programme"):
        channel = programme.get("channel") or ""
        category = programme.find("category")
        start = parse_xmltv_time(programme.get("start"))
        stop = parse_xmltv_time(programme.get("stop"))
        if not channel or not start or not stop or category is None or not category.text:
            continue
        events[channel].append({
            "start": start.isoformat(),
            "end": stop.isoformat(),
            "eventMetadata": {"genre": {"title": category.text.strip()}},
        })
    return events


def parse_entry(extinf, url):
    def attr(name, default=""):
        match = re.search(r'%s="([^"]*)"' % re.escape(name), extinf)
        return match.group(1) if match else default

    name = extinf.rsplit(",", 1)[-1] if "," in extinf else attr("tvg-name", "Unknown")
    return {
        "id": attr("tvg-id"),
        "number": attr("tvg-chno"),
        "name": name,
        "tvg_name": attr("tvg-name"),
        "logo": attr("tvg-logo"),
        "group": attr("group-title"),
        "catchup": attr("catchup", "vod"),
        "catchup_source": attr("catchup-source", "plugin://plugin.video.a1xploretv/play?event_id={catchup-id}"),
        "catchup_days": attr("catchup-days", "7"),
        "radio": attr("radio") == "true",
        "url": url,
    }


def regroup(m3u_path, epg_path, fallback_group, broad=True, min_share=35, operator="bg"):
    events_by_channel = epg_events(epg_path)
    with open(m3u_path, "r", encoding="utf-8") as fh:
        lines = [line.rstrip("\n") for line in fh]
    entries = []
    index = 0
    while index < len(lines):
        line = lines[index]
        if line.startswith("#EXTINF"):
            url = lines[index + 1] if index + 1 < len(lines) else ""
            entries.append(parse_entry(line, url))
            index += 2
        else:
            index += 1
    for entry in entries:
        if entry["radio"]:
            entry["group"] = "Radio"
        else:
            channel_id = entry["id"][3:] if entry["id"].startswith("a1-") else entry["id"]
            group = channel_group_override(channel_id, operator) or choose_group(
                events_by_channel.get(entry["id"], []), broad=broad, min_share=min_share)
            entry["group"] = _clean_m3u(group or fallback_group)
    entries.sort(key=lambda item: (item["group"], int(item["number"] or 999999), item["name"]))
    out = ["#EXTM3U"]
    for entry in entries:
        radio = ' radio="true"' if entry["radio"] else ""
        out.append(
            '#EXTINF:-1 tvg-id="%s" tvg-chno="%s" tvg-name="%s" tvg-logo="%s" '
            'group-title="%s" catchup="%s" catchup-source="%s" catchup-days="%s"%s,%s'
            % (
                entry["id"], entry["number"], entry["tvg_name"], entry["logo"],
                entry["group"], entry["catchup"], entry["catchup_source"],
                entry["catchup_days"], radio, entry["name"],
            )
        )
        out.append(entry["url"])
    with open(m3u_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(out) + "\n")
    counts = collections.Counter(entry["group"] for entry in entries)
    return entries, counts


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--m3u", default=os.path.expanduser(
        "~/Library/Application Support/Kodi/userdata/addon_data/plugin.video.a1xploretv/playlist.m3u"))
    parser.add_argument("--epg", default=os.path.expanduser(
        "~/Library/Application Support/Kodi/userdata/addon_data/plugin.video.a1xploretv/epg.xml"))
    parser.add_argument("--fallback-group", default="A1 Xplore TV")
    parser.add_argument("--raw", action="store_true", help="Use raw EPG genres instead of broad groups")
    parser.add_argument("--min-share", type=int, default=35,
                        help="Minimum dominant airtime share for broad grouping (default 35)")
    parser.add_argument("--operator", choices=tuple(OPERATORS), default="bg",
                        help="A1 operator whose channel group overrides apply (default bg)")
    args = parser.parse_args()
    entries, counts = regroup(
        args.m3u, args.epg, args.fallback_group,
        broad=not args.raw, min_share=args.min_share, operator=args.operator,
    )
    print("regrouped %d channels" % len(entries))
    for group, count in counts.most_common():
        print("%3d  %s" % (count, group))
    print("\nassignments:")
    for entry in entries:
        print("%-12s %s" % (entry["id"], entry["group"]))


if __name__ == "__main__":
    main()
