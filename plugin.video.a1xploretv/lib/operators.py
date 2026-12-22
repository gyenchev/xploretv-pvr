# -*- coding: utf-8 -*-
"""Per-operator A1 Xplore TV endpoints and presentation defaults.

A1 runs the same Zappware SDS Evolution middleware in each country with a
different host name and middleware path. The Smart TV service (A1 Xplore TV
without "GO") uses the same middleware under the ``stvweb`` hosts and a TV
device profile. Everything else (the REST auth facade, SDSEVO GraphQL headers,
Widevine proxy and mutation names) is shared.
"""
import base64
import uuid

DEFAULT_OPERATOR = "bg"

# The real device id is generated at runtime (``new_device_id``) and stored in
# the operator state file. These settings only select how it is encoded in the
# Widevine licence URL and which app user-agent preset is used by default.
SERVICE_DEFAULTS = {
    "go": {
        "license_device_id_format": "base64",
        "default_user_agent": "android_phone",
    },
    "tv": {
        "license_device_id_format": "raw",
        "default_user_agent": "SMART_TV_ANDROID_TV/9",
    },
}

USER_AGENT_PRESETS = {
    "go": {
        "android_phone": {
            "User-Agent": "android_phone",
            "Zappware-User-Agent": (
                "android_phone/37.1.8(474) (Nexx 4.0 Android Phone; "
                "Android 15; 15) Google (Pixel 9a)"
            ),
        },
        "android_tablet": {
            "User-Agent": "android_tablet",
            "Zappware-User-Agent": (
                "android_tablet/37.1.8(474) (Nexx 4.0 Android Tablet; "
                "Android 15; 15) Google (Pixel Tablet)"
            ),
        },
        "kodi": {"User-Agent": "Kodi A1 PVR/0.1"},
    },
    "tv": {
        "SMART_TV_ANDROID_TV/9": {
            "User-Agent": "SMART_TV_ANDROID_TV/9",
            "Zappware-User-Agent": "SMART_TV_ANDROID_TV/9",
        },
        "kodi": {"User-Agent": "Kodi A1 PVR/0.1"},
    },
}

OPERATORS = {
    "bg": {
        "service": "go",
        "auth_base": "https://web.a1xploretv.bg:8843/ext_dev_facade/auth",
        "graphql_url": "https://web.a1xploretv.bg:8443/sdsmiddleware/Mtel/graphql/4.0",
        "license_url": "https://wvps.a1xploretv.bg:8063/?deviceId={device_id}",
        "cookie_domain": "web.a1xploretv.bg",
        "cookie_suffix": "a1xploretv.bg",
        "channel_list_fallback": "59-6",
        "epg_lang": "bg",
        "state_file": "state.json",
    },
    "rs": {
        "service": "go",
        "auth_base": "https://web.xploretv.rs:8843/ext_dev_facade/auth",
        "graphql_url": "https://web.xploretv.rs:8443/sdsmiddleware/A1_Serbia/graphql/4.0",
        "license_url": "https://wvps.a1xploretv.bg:8063/?deviceId={device_id}",
        "cookie_domain": "web.xploretv.rs",
        "cookie_suffix": "xploretv.rs",
        # No known fallback id; always use initialChannelList from the API.
        "channel_list_fallback": "",
        "epg_lang": "sr",
        "state_file": "state-rs.json",
    },
    "hr": {
        "service": "go",
        "auth_base": "https://sdsottprod.a1.hr:8843/ext_dev_facade/auth",
        "graphql_url": "https://sdsottprod.a1.hr:8443/sdsmiddleware/Vipnet/graphql/4.0",
        "license_url": "https://vipottvmxdrmwv.vip.hr?deviceId={device_id}",
        "cookie_domain": "sdsottprod.a1.hr",
        "cookie_suffix": "a1.hr",
        "channel_list_fallback": "",
        "epg_lang": "hr",
        "state_file": "state-hr.json",
    },
    "si": {
        "service": "go",
        "auth_base": "https://web.xploretv.si:8843/ext_dev_facade/auth",
        "graphql_url": "https://web.xploretv.si:8443/sdsmiddleware/A1_Slovenia/graphql/4.0",
        "license_url": "https://wvps.a1xploretv.bg:8063/?deviceId={device_id}",
        "cookie_domain": "web.xploretv.si",
        "cookie_suffix": "xploretv.si",
        "channel_list_fallback": "",
        "epg_lang": "sl",
        "state_file": "state-si.json",
    },
    "mk": {
        "service": "go",
        "auth_base": "https://xploretv.mk:8843/ext_dev_facade/auth",
        "graphql_url": "https://xploretv.mk:8443/sdsmiddleware/A1_Macedonia/graphql/4.0",
        "license_url": "https://vipottvmxdrmwv.vip.hr?deviceId={device_id}",
        "cookie_domain": "xploretv.mk",
        "cookie_suffix": "xploretv.mk",
        "channel_list_fallback": "",
        "epg_lang": "mk",
        "state_file": "state-mk.json",
    },
    "at": {
        "service": "go",
        "auth_base": "https://sdsevowebott.xploretv.at:8843/ext_dev_facade/auth",
        "graphql_url": "https://sdsevowebott.xploretv.at:8443/sdsmiddleware/A1/graphql/4.0",
        "license_url": "https://widevine.xploretv.at:8063?deviceId={device_id}",
        "cookie_domain": "sdsevowebott.xploretv.at",
        "cookie_suffix": "xploretv.at",
        "channel_list_fallback": "",
        "epg_lang": "de",
        "state_file": "state-at.json",
    },
    "bg-tv": {
        "service": "tv",
        "auth_base": "https://stvweb.a1xploretv.bg:8843/ext_dev_facade/auth",
        "graphql_url": "https://stvweb.a1xploretv.bg:8443/sdsmiddleware/Mtel/graphql/4.0",
        "license_url": "https://wvps.a1xploretv.bg:8063/?deviceId={device_id}",
        "cookie_domain": "stvweb.a1xploretv.bg",
        "cookie_suffix": "a1xploretv.bg",
        "channel_list_fallback": "",
        "epg_lang": "bg",
        "state_file": "state-bg-tv.json",
        "device_type": "SMART_TV_ANDROID_TV",
        "device_id_style": "hex",
        "login_refresh": True,
        "restart_fallback": True,
        "profile_channel_list": True,
    },
    "hr-tv": {
        "service": "tv",
        "auth_base": "https://stvweb.a1xploretv.hr:8843/ext_dev_facade/auth",
        "graphql_url": "https://stvweb.a1xploretv.hr:8443/sdsmiddleware/Vipnet/graphql/4.0",
        "license_url": "https://vipottvmxdrmwv.vip.hr/?deviceId={device_id}",
        "cookie_domain": "stvweb.a1xploretv.hr",
        "cookie_suffix": "a1xploretv.hr",
        "channel_list_fallback": "",
        "epg_lang": "hr",
        "state_file": "state-hr-tv.json",
        "device_type": "SMART_TV_ANDROID_TV",
        "device_id_style": "hex",
        "login_refresh": True,
        "restart_fallback": True,
        "profile_channel_list": True,
    },
}


def normalize_operator(value):
    text = str(value or "").strip().lower()
    if text in OPERATORS:
        return text
    aliases = {
        "bulgaria": "bg",
        "serbia": "rs",
        "srbija": "rs",
        "croatia": "hr",
        "hrvatska": "hr",
        "slovenia": "si",
        "slovenija": "si",
        "macedonia": "mk",
        "north macedonia": "mk",
        "makedonija": "mk",
        "severna makedonija": "mk",
        "austria": "at",
        "osterreich": "at",
        "österreich": "at",
        "bg_tv": "bg-tv",
        "bulgaria-tv": "bg-tv",
        "bulgaria tv": "bg-tv",
        "bulgaria smart tv": "bg-tv",
        "smarttv-bg": "bg-tv",
        "hr_tv": "hr-tv",
        "croatia-tv": "hr-tv",
        "croatia tv": "hr-tv",
        "croatia smart tv": "hr-tv",
        "smarttv-hr": "hr-tv",
    }
    return aliases.get(text, DEFAULT_OPERATOR)


def get_operator(settings):
    return normalize_operator(settings.get("operator", DEFAULT_OPERATOR))


def state_file(settings):
    return OPERATORS[get_operator(settings)]["state_file"]


def service_defaults(operator):
    config = OPERATORS[normalize_operator(operator)]
    return SERVICE_DEFAULTS.get(config.get("service"), SERVICE_DEFAULTS["go"])


def user_agent_headers(operator, choice=""):
    """Return the app headers for *operator* and the configured user agent."""
    config = OPERATORS[normalize_operator(operator)]
    service = config.get("service", "go")
    presets = USER_AGENT_PRESETS.get(service, USER_AGENT_PRESETS["go"])
    selected = str(choice or "").strip()
    if selected not in presets:
        selected = SERVICE_DEFAULTS.get(service, SERVICE_DEFAULTS["go"])["default_user_agent"]
    return dict(presets.get(selected) or presets["kodi"])


def new_device_id(operator):
    """Return a device id in the format the operator's service expects."""
    config = OPERATORS[normalize_operator(operator)]
    if config.get("device_id_style") == "hex":
        return uuid.uuid4().hex
    return str(uuid.uuid4())


def device_type(operator, configured=""):
    """Return the device type for registration, applying TV defaults."""
    config = OPERATORS[normalize_operator(operator)]
    configured = str(configured or "").strip()
    if config.get("service") == "tv":
        if not configured or configured.upper() == "LINUX":
            return config.get("device_type") or "SMART_TV_ANDROID_TV"
    return configured or config.get("device_type") or "LINUX"


def format_license_url(operator, device_id):
    """Format the Widevine licence URL for *operator* and *device_id*."""
    config = OPERATORS[normalize_operator(operator)]
    defaults = SERVICE_DEFAULTS.get(config.get("service"), SERVICE_DEFAULTS["go"])
    encoding = config.get("license_device_id_format") or defaults["license_device_id_format"]
    value = str(device_id or "")
    if encoding != "raw":
        value = base64.b64encode(value.encode("utf-8")).decode("ascii")
    return config["license_url"].format(device_id=value)
