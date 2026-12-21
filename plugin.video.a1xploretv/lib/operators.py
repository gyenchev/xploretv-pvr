# -*- coding: utf-8 -*-
"""Per-operator A1 Xplore TV endpoints and presentation defaults.

A1 runs the same Zappware SDS Evolution middleware in each country with a
different host name and middleware path. Everything else (the REST auth
facade, SDSEVO GraphQL headers, Widevine proxy and mutation names) is shared.
"""

DEFAULT_OPERATOR = "bg"

OPERATORS = {
    "bg": {
        "name": "Bulgaria",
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
        "name": "Serbia",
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
}


def normalize_operator(value):
    text = str(value or "").strip().lower()
    if text in OPERATORS:
        return text
    aliases = {
        "bulgaria": "bg",
        "serbia": "rs",
        "srbija": "rs",
    }
    return aliases.get(text, DEFAULT_OPERATOR)


def get_operator(settings):
    return normalize_operator(settings.get("operator", DEFAULT_OPERATOR))


def for_settings(settings):
    return OPERATORS[get_operator(settings)]


def state_file(settings):
    return for_settings(settings)["state_file"]
