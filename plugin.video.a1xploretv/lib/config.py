# -*- coding: utf-8 -*-
"""Settings wrapper: Kodi settings in Kodi, environment variables in development."""
import os

from .util import ADDON, KODI, log

_ENV_MAP = {
    "operator": "A1_OPERATOR",
    "username": "A1_USERNAME",
    "password": "A1_PASSWORD",
    "device_name": "A1_DEVICE_NAME",
    "device_type": "A1_DEVICE_TYPE",
    "auto_generate": "A1_AUTO_GENERATE",
    "refresh_hours": "A1_REFRESH_HOURS",
    "epg_past_days": "A1_EPG_PAST_DAYS",
    "epg_future_days": "A1_EPG_FUTURE_DAYS",
    "catchup_days": "A1_CATCHUP_DAYS",
    "logo_white": "A1_LOGO_WHITE",
    "include_unsubscribed": "A1_INCLUDE_UNSUBSCRIBED",
    "include_radio": "A1_INCLUDE_RADIO",
    "allow_adult": "A1_ALLOW_ADULT",
    "channel_filter": "A1_CHANNEL_FILTER",
    "group_title": "A1_GROUP_TITLE",
    "group_by_genre": "A1_GROUP_BY_GENRE",
    "group_broad": "A1_GROUP_BROAD",
    "group_min_share": "A1_GROUP_MIN_SHARE",
    "request_delay_ms": "A1_REQUEST_DELAY_MS",
    "max_bandwidth": "A1_MAX_BANDWIDTH",
    "stop_previous_session": "A1_STOP_PREVIOUS_SESSION",
    "heartbeat": "A1_HEARTBEAT",
    "catchup_trim_preroll": "A1_CATCHUP_TRIM_PREROLL",
    "auto_configure_iptvsimple": "A1_AUTO_CONFIGURE_IPTVSIMPLE",
    "expert_mode": "A1_EXPERT_MODE",
    "user_agent_go": "A1_USER_AGENT_GO",
    "user_agent_tv": "A1_USER_AGENT_TV",
}

_DEFAULTS = {
    "operator": "bg",
    "username": "",
    "password": "",
    "device_name": "",
    "device_type": "LINUX",
    "auto_generate": "true",
    "refresh_hours": "12",
    "epg_past_days": "7",
    "epg_future_days": "2",
    "catchup_days": "7",
    "logo_white": "true",
    "include_unsubscribed": "false",
    "include_radio": "false",
    "allow_adult": "false",
    "channel_filter": "",
    "group_title": "A1 Xplore TV",
    "group_by_genre": "true",
    "group_broad": "true",
    "group_min_share": "35",
    "request_delay_ms": "100",
    "max_bandwidth": "0",
    "stop_previous_session": "true",
    "heartbeat": "true",
    "catchup_trim_preroll": "true",
    "auto_configure_iptvsimple": "true",
    "expert_mode": "false",
    "user_agent_go": "android_phone",
    "user_agent_tv": "SMART_TV_ANDROID_TV/9",
}


class Settings:
    def get(self, key, default=None):
        fallback = _DEFAULTS.get(key, default if default is not None else "")
        if KODI and ADDON is not None:
            value = ADDON.getSetting(key)
            return value if value != "" else str(fallback)
        env_key = _ENV_MAP.get(key)
        if env_key:
            value = os.environ.get(env_key)
            if value is not None:
                return value
        return str(fallback)

    def get_bool(self, key, default=False):
        value = str(self.get(key, "true" if default else "false")).strip().lower()
        return value in ("1", "true", "yes", "on")

    def get_int(self, key, default=0):
        try:
            return int(float(str(self.get(key, default)).strip()))
        except (TypeError, ValueError):
            return default

    def set(self, key, value):
        if KODI and ADDON is not None:
            ADDON.setSetting(key, str(value))
        else:
            env_key = _ENV_MAP.get(key)
            if env_key:
                os.environ[env_key] = str(value)
        log("setting %s = %s" % (key, value))
