# -*- coding: utf-8 -*-
"""M3U and XMLTV generation."""
import collections
import datetime
import os
import time
from xml.sax.saxutils import escape, quoteattr

from .i18n import localized
from .operators import OPERATORS, get_operator
from .util import atomic_write, ensure_dir, log, profile_dir

XMLTV_DAYS_MAX = 14


def _parse_utc(value):
    if not value:
        return None
    text = str(value).strip()
    try:
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        parsed = datetime.datetime.fromisoformat(text)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=datetime.timezone.utc)
        return parsed.astimezone(datetime.timezone.utc)
    except Exception:
        return None


def _xmltv_time(value):
    parsed = _parse_utc(value)
    if not parsed:
        return None
    return parsed.strftime("%Y%m%d%H%M%S +0000")


def _attr(value):
    return quoteattr(str(value).replace("\r", " ").replace("\n", " "))


def _clean_m3u(value):
    return str(value or "").replace('"', "'").replace("\r", " ").replace("\n", " ").strip()


def _channel_key(channel_id):
    return "a1-%s" % channel_id


def _event_catchup(event):
    entitlements = event.get("eventEntitlements") or {}
    return bool(entitlements.get("catchupTV") or entitlements.get("restartTV"))


def channel_supports_catchup(events):
    """True when A1 reports real catch-up for at least one known event.

    Some channels (for example DM Sat) only allow live playback and restart:
    every event has ``catchupTV: false``. Advertising catch-up for them makes
    IPTV Simple offer old programmes that A1 refuses to play. When the EPG
    carries no entitlement data at all, keep the previous behaviour.
    """
    known = False
    for event in events:
        entitlements = event.get("eventEntitlements")
        if entitlements is None:
            continue
        known = True
        if entitlements.get("catchupTV"):
            return True
    return not known


def _rating_value(meta):
    ratings = meta.get("ratings") or []
    for rating in ratings:
        try:
            value = float(rating.get("value"))
            return max(0, min(10, int(round(value / 10.0))))
        except (TypeError, ValueError):
            continue
    return None


_BROAD_GROUPS = [
    (localized(30200), ("за възрастни", "adult", "еротик", "odrasli", "erotsk")),
    (localized(30201), ("анимация", "анимацион", "детски", "kids", "family",
                        "animir", "dečij", "decji", "deca", "porodič", "porodic")),
    (localized(30202), ("музика", "music", "концерт", "muzik", "koncert")),
    (localized(30203), ("спорт", "футбол", "тенис", "боен", "баскет", "волей",
                        "формула", "борба", "мотор", "автомоб",
                        "sport", "fudbal", "tenis", "košark", "kosark", "odbojk")),
    (localized(30204), ("новини", "информационно", "актуални", "икономика", "политика", "новинар",
                        "vesti", "informativ", "aktuelno", "ekonomij", "politik",
                        "info magazin", "reportaž", "reportaz", "prognoz")),
    (localized(30206), ("документален", "история", "исторически", "животни", "природа",
                        "пътуване", "туризъм", "религия", "култура", "наука", "медицина",
                        "образование", "селско", "военен", "социално", "право", "престъпност",
                        "риболов", "лов",
                        "dokumentar", "životinj", "zivotinj", "prirod",
                        "putovanj", "turizam", "religij", "kultur", "nauk", "medicin",
                        "obrazovanj", "poljoprivred", "vojn", "socijal", "ribolov")),
    (localized(30205), ("филм", "драма", "криминален", "трилър", "фантастика",
                        "приключенски", "биографичен", "романтична", "комедия", "екшън",
                        "film", "drama", "krimi", "triler", "naučn", "naucn", "fantastik",
                        "avantur", "biograf", "romant", "komedij", "akcij", "serij")),
    (localized(30207), ("забавление", "реалити", "тв шоу", "кулинарно", "игра", "хоби",
                        "zabav", "rijalit", "reality", "kulinar", "hobi",
                        "kviz", "talk", "mozaik")),
]


def broad_group(genre):
    """Collapse A1's very granular EPG genres into a small PVR group set."""
    text = str(genre or "").strip().lower()
    if not text:
        return None
    for group, needles in _BROAD_GROUPS:
        if any(needle in text for needle in needles):
            return group
    return localized(30208)


_IGNORED_GENRE_NEEDLES = ("реклам", "телепазар", "продажб", "търговск",
                          "reklam", "teleshop", "prodaj")

# A1 has no channel category. These are known channels whose content mix makes
# the airtime heuristic misleading (general-interest, kids, music, motorsport).
# Values are broad-group string ids (see resources/language).
CHANNEL_GROUP_OVERRIDES = {
    "231": 30209,   # BNT1 HD
    "105": 30209,   # БНТ 2
    "165": 30209,   # bTV HD
    "154": 30209,   # NOVA HD
    "8": 30209,     # BULGARIA ON AIR HD
    "36": 30209,    # MAX One
    "187": 30209,   # TV Shumen
    "50": 30202,    # MTV Europe
    "60": 30202,    # DM SAT
    "153": 30203,   # AutoMotorSport HD
    "44": 30206,    # Рыбалка и охота
    "24": 30206,    # Viasat Explore HD
    "114": 30201,   # Da Vinci
    "103": 30201, "210": 30201, "72": 30201, "65": 30201,
    "67": 30201, "68": 30201, "70": 30201, "73": 30201,
    "77": 30201,
}


def channel_group_override(channel_id, operator="bg"):
    if operator != "bg":
        return None
    group_id = CHANNEL_GROUP_OVERRIDES.get(str(channel_id))
    return localized(group_id) if group_id else None


def _event_seconds(event):
    start = _parse_utc(event.get("start"))
    end = _parse_utc(event.get("end"))
    if not start or not end:
        return 0
    return max(0, int((end - start).total_seconds()))


def choose_group(events, broad=True, min_share=35):
    """Pick a channel group from its past-week airtime, ignoring ads.

    Broad mode collapses granular genres and returns the general group when no
    broad group has enough airtime share to be representative.
    """
    now = datetime.datetime.now(datetime.timezone.utc)
    totals = collections.Counter()
    for event in events:
        start = _parse_utc(event.get("start"))
        if not start or start > now:
            continue
        genre = (((event.get("eventMetadata") or {}).get("genre")) or {}).get("title")
        if not genre:
            continue
        low = str(genre).lower()
        if any(needle in low for needle in _IGNORED_GENRE_NEEDLES):
            continue
        seconds = _event_seconds(event)
        if seconds <= 0:
            continue
        group = broad_group(genre) if broad else genre
        if group:
            totals[group] += seconds
    total = sum(totals.values())
    if not total:
        return None
    top, top_seconds = totals.most_common(1)[0]
    share = (top_seconds * 100.0) / total
    if broad and share < max(0, min(100, int(min_share))):
        return localized(30209)
    return top


def _programme_xml(event, channel_id, allow_adult, allow_catchup=True, lang="bg"):
    if not allow_adult and ((event.get("parentalRating") or {}).get("adult")):
        return None
    start = _xmltv_time(event.get("start"))
    stop = _xmltv_time(event.get("end"))
    if not start or not stop:
        return None
    meta = event.get("eventMetadata") or {}
    title = meta.get("title") or event.get("title") or ""
    desc = meta.get("fullDescription") or meta.get("shortDescription") or ""
    genre = ((meta.get("genre") or {}).get("title")) or ""
    thumb = ((event.get("thumbnail") or {}).get("url")) or ((event.get("backgroundImage") or {}).get("url")) or ""
    attrs = [
        "start=%s" % _attr(start),
        "stop=%s" % _attr(stop),
        "channel=%s" % _attr(_channel_key(channel_id)),
    ]
    if allow_catchup and _event_catchup(event) and event.get("id"):
        attrs.append("catchup-id=%s" % _attr(event.get("id")))

    parts = ["  <programme %s>" % " ".join(attrs)]
    parts.append("    <title lang=\"%s\">%s</title>" % (lang, escape(title)))
    if desc:
        parts.append("    <desc lang=\"%s\">%s</desc>" % (lang, escape(desc)))
    if genre:
        parts.append("    <category lang=\"%s\">%s</category>" % (lang, escape(genre)))
    if thumb:
        parts.append("    <icon src=%s />" % _attr(thumb))
    episode = meta.get("episodeInfo") or {}
    season = episode.get("season")
    number = episode.get("number")
    if episode.get("title"):
        parts.append("    <sub-title lang=\"%s\">%s</sub-title>" % (lang, escape(episode.get("title"))))
    if season is not None and number is not None:
        try:
            parts.append("    <episode-num system=\"onscreen\">S%02dE%02d</episode-num>" % (int(season), int(number)))
        except (TypeError, ValueError):
            pass
    if meta.get("year"):
        parts.append("    <date>%s</date>" % escape(str(meta.get("year"))))
    rating = _rating_value(meta)
    if rating is not None:
        parts.append("    <star-rating><value>%d/10</value></star-rating>" % rating)
    directors = meta.get("directors") or []
    actors = meta.get("actors") or []
    if directors or actors:
        parts.append("    <credits>")
        for name in directors[:8]:
            parts.append("      <director>%s</director>" % escape(str(name)))
        for name in actors[:15]:
            parts.append("      <actor>%s</actor>" % escape(str(name)))
        parts.append("    </credits>")
    parts.append("  </programme>")
    return "\n".join(parts)


def _channel_xml(channel):
    channel_id = channel.get("id")
    title = channel.get("title") or ""
    logo = ((channel.get("logo") or {}).get("url")) or ""
    parts = ["  <channel id=%s>" % _attr(_channel_key(channel_id)),
             "    <display-name>%s</display-name>" % escape(title)]
    if logo:
        parts.append("    <icon src=%s />" % _attr(logo))
    parts.append("  </channel>")
    return "\n".join(parts)


def build_m3u(channels, settings):
    fallback_group = _clean_m3u(settings.get("group_title") or "A1 Xplore TV")
    catchup_days = max(0, settings.get_int("catchup_days", 7))
    lines = ["#EXTM3U"]
    for index, channel in enumerate(channels, start=1):
        channel_id = channel.get("id")
        title = _clean_m3u(channel.get("title") or channel_id)
        logo = ((channel.get("logo") or {}).get("url")) or ""
        number = channel.get("defaultNumber")
        try:
            number = int(number) if number else index
        except (TypeError, ValueError):
            number = index
        is_radio = str(channel.get("kind") or "TV").upper() == "RADIO"
        radio = ' radio="true"' if is_radio else ""
        channel_group = localized(30210) if is_radio else _clean_m3u(channel.get("_group") or fallback_group)
        catchup_source = (
            "plugin://plugin.video.a1xploretv/play?event_id={catchup-id}"
        )
        catchup = ""
        if channel.get("_catchup", True):
            catchup = ' catchup="vod" catchup-source="%s" catchup-days="%s"' % (
                catchup_source, catchup_days,
            )
        lines.append(
            '#EXTINF:-1 tvg-id="%s" tvg-chno="%s" tvg-name="%s" tvg-logo="%s" '
            'group-title="%s"%s%s,%s'
            % (_channel_key(channel_id), number, title, logo, channel_group, catchup, radio, title)
        )
        lines.append("plugin://plugin.video.a1xploretv/play?channel_id=%s" % channel_id)
    return "\n".join(lines) + "\n"


def build_xmltv(channels, events_by_channel, allow_adult, lang="bg"):
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<tv generator-info-name="A1 Xplore TV PVR">',
    ]
    for channel in channels:
        lines.append(_channel_xml(channel))
    for channel in channels:
        channel_id = channel.get("id")
        allow_catchup = channel.get("_catchup", True)
        for event in events_by_channel.get(str(channel_id), []):
            programme = _programme_xml(event, channel_id, allow_adult, allow_catchup, lang)
            if programme:
                lines.append(programme)
    lines.append("</tv>")
    return "\n".join(lines) + "\n"


def generate_all(client, settings, progress=None):
    started = time.time()
    all_channels = client.get_channels()
    only_ids = set(part.strip() for part in str(settings.get("channel_filter") or "").split(",") if part.strip())
    include_unsubscribed = settings.get_bool("include_unsubscribed", False)
    include_radio = settings.get_bool("include_radio", False)
    allow_adult = settings.get_bool("allow_adult", False)
    channels = []
    for channel in all_channels:
        if str(channel.get("kind") or "TV").upper() == "RADIO" and not include_radio:
            continue
        if not allow_adult and ((channel.get("parentalRating") or {}).get("adult")):
            continue
        if not include_unsubscribed and not ((channel.get("userInfo") or {}).get("subscribed")):
            continue
        if only_ids and str(channel.get("id")) not in only_ids:
            continue
        channels.append(channel)

    if not channels:
        raise RuntimeError("No channels matched the current filters")

    channels.sort(key=lambda c: (
        0 if c.get("defaultNumber") is not None else 1,
        int(c.get("defaultNumber") or 999999),
        str(c.get("title") or ""),
    ))

    past_days = max(0, min(XMLTV_DAYS_MAX, settings.get_int("epg_past_days", 7)))
    future_days = max(0, min(XMLTV_DAYS_MAX, settings.get_int("epg_future_days", 2)))
    total_days = max(1, past_days + future_days + 1)
    start_date = datetime.datetime.now(datetime.timezone.utc).replace(
        hour=0, minute=0, second=0, microsecond=0
    ) - datetime.timedelta(days=past_days)
    delay_ms = max(0, settings.get_int("request_delay_ms", 100))

    events_by_channel = {}
    total = len(channels)
    for index, channel in enumerate(channels, start=1):
        channel_id = str(channel.get("id"))
        if progress:
            progress(index - 1, total, "EPG: %s" % (channel.get("title") or channel_id))
        try:
            guide_channel, events = client.get_guide(channel_id, start_date, total_days)
            if guide_channel.get("title") and not channel.get("title"):
                channel["title"] = guide_channel.get("title")
            if guide_channel.get("logo") and not channel.get("logo"):
                channel["logo"] = guide_channel.get("logo")
            events_by_channel[channel_id] = events
        except Exception as exc:
            log("EPG failed for channel %s: %s" % (channel_id, exc))
            events_by_channel[channel_id] = []
        if delay_ms:
            time.sleep(delay_ms / 1000.0)

    group_by_genre = settings.get_bool("group_by_genre", True)
    group_broad = settings.get_bool("group_broad", True)
    min_share = settings.get_int("group_min_share", 35)
    fallback_group = settings.get("group_title") or "A1 Xplore TV"
    operator = get_operator(settings)
    epg_lang = OPERATORS[operator]["epg_lang"]
    for channel in channels:
        events = events_by_channel.get(str(channel.get("id")), [])
        channel["_catchup"] = channel_supports_catchup(events)
    if group_by_genre:
        for channel in channels:
            group = channel_group_override(channel.get("id"), operator) or choose_group(
                events_by_channel.get(str(channel.get("id")), []),
                broad=group_broad,
                min_share=min_share,
            )
            if group:
                channel["_group"] = group
    channels.sort(key=lambda c: (
        str(c.get("_group") or fallback_group),
        0 if c.get("defaultNumber") is not None else 1,
        int(c.get("defaultNumber") or 999999),
        str(c.get("title") or ""),
    ))

    if progress:
        progress(total, total, localized(30133))

    profile = profile_dir()
    ensure_dir(profile)
    m3u_path = os.path.join(profile, "playlist.m3u")
    epg_path = os.path.join(profile, "epg.xml")
    m3u = build_m3u(channels, settings)
    xmltv = build_xmltv(channels, events_by_channel, allow_adult, epg_lang)
    atomic_write(m3u_path, m3u)
    atomic_write(epg_path, xmltv)

    settings.set("m3u_path_display", m3u_path)
    settings.set("epg_path_display", epg_path)
    event_count = sum(len(items) for items in events_by_channel.values())
    client.state.mark_generated(len(channels), event_count)
    log("generated %d channels / %d events in %.1fs" % (len(channels), event_count, time.time() - started))
    return {
        "channels": len(channels),
        "events": event_count,
        "m3u_path": m3u_path,
        "epg_path": epg_path,
        "seconds": round(time.time() - started, 1),
    }
