# -*- coding: utf-8 -*-
"""Regression tests for per-operator configuration and Serbian XMLTV."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADDON_PATH = os.path.join(ROOT, "plugin.video.a1xploretv")
if ADDON_PATH not in sys.path:
    sys.path.insert(0, ADDON_PATH)

from lib.generator import build_xmltv, channel_group_override  # noqa: E402
from lib.operators import (  # noqa: E402
    OPERATORS,
    device_type,
    format_license_url,
    get_operator,
    new_device_id,
    normalize_operator,
    service_defaults,
    state_file,
    user_agent_headers,
)


class FakeSettings:
    def __init__(self, operator=""):
        self.operator = operator

    def get(self, key, default=None):
        if key == "operator":
            return self.operator
        return default


class OperatorsTest(unittest.TestCase):
    def test_normalize_operator_accepts_codes_and_aliases(self):
        self.assertEqual(normalize_operator("rs"), "rs")
        self.assertEqual(normalize_operator(" Srbija "), "rs")
        self.assertEqual(normalize_operator("serbia"), "rs")
        self.assertEqual(normalize_operator("bg"), "bg")
        self.assertEqual(normalize_operator(""), "bg")
        self.assertEqual(normalize_operator("unknown"), "bg")
        self.assertEqual(normalize_operator("Croatia"), "hr")
        self.assertEqual(normalize_operator("Slovenija"), "si")
        self.assertEqual(normalize_operator("North Macedonia"), "mk")
        self.assertEqual(normalize_operator("Österreich"), "at")
        self.assertEqual(normalize_operator("bg_tv"), "bg-tv")
        self.assertEqual(normalize_operator("Croatia Smart TV"), "hr-tv")

    def test_operators_use_separate_endpoints_and_state_files(self):
        self.assertEqual(get_operator(FakeSettings("rs")), "rs")
        self.assertEqual(state_file(FakeSettings("bg")), "state.json")
        self.assertEqual(state_file(FakeSettings("rs")), "state-rs.json")
        self.assertIn("web.a1xploretv.bg", OPERATORS["bg"]["auth_base"])
        self.assertIn("web.xploretv.rs", OPERATORS["rs"]["auth_base"])
        self.assertIn(
            "/sdsmiddleware/A1_Serbia/graphql/4.0",
            OPERATORS["rs"]["graphql_url"],
        )
        self.assertEqual(state_file(FakeSettings("hr")), "state-hr.json")
        self.assertEqual(state_file(FakeSettings("si")), "state-si.json")
        self.assertEqual(state_file(FakeSettings("mk")), "state-mk.json")
        self.assertEqual(state_file(FakeSettings("at")), "state-at.json")
        self.assertEqual(state_file(FakeSettings("bg-tv")), "state-bg-tv.json")
        self.assertEqual(state_file(FakeSettings("hr-tv")), "state-hr-tv.json")

    def test_go_operator_endpoints(self):
        self.assertIn("sdsottprod.a1.hr", OPERATORS["hr"]["auth_base"])
        self.assertIn("/sdsmiddleware/Vipnet/", OPERATORS["hr"]["graphql_url"])
        self.assertIn("web.xploretv.si", OPERATORS["si"]["auth_base"])
        self.assertIn("/sdsmiddleware/A1_Slovenia/", OPERATORS["si"]["graphql_url"])
        self.assertIn("xploretv.mk", OPERATORS["mk"]["auth_base"])
        self.assertIn("/sdsmiddleware/A1_Macedonia/", OPERATORS["mk"]["graphql_url"])
        self.assertIn("sdsevowebott.xploretv.at", OPERATORS["at"]["auth_base"])
        self.assertIn("/sdsmiddleware/A1/", OPERATORS["at"]["graphql_url"])

    def test_smart_tv_operator_endpoints_and_defaults(self):
        for operator, host, path in (
            ("bg-tv", "stvweb.a1xploretv.bg", "/sdsmiddleware/Mtel/"),
            ("hr-tv", "stvweb.a1xploretv.hr", "/sdsmiddleware/Vipnet/"),
        ):
            config = OPERATORS[operator]
            self.assertEqual(config["service"], "tv")
            self.assertIn(host, config["auth_base"])
            self.assertIn(path, config["graphql_url"])
            self.assertEqual(device_type(operator, ""), "SMART_TV_ANDROID_TV")
            self.assertEqual(device_type(operator, "LINUX"), "SMART_TV_ANDROID_TV")
            self.assertEqual(device_type(operator, "ANDROID_TV"), "ANDROID_TV")
            self.assertEqual(len(new_device_id(operator)), 32)
        self.assertEqual(device_type("bg", ""), "LINUX")

    def test_license_url_uses_base64_for_go_and_raw_for_tv(self):
        device_id = "00000000-0000-4000-8000-000000000000"
        self.assertTrue(
            format_license_url("bg", device_id).endswith(
                "?deviceId=MDAwMDAwMDAtMDAwMC00MDAwLTgwMDAtMDAwMDAwMDAwMDAw"
            )
        )
        self.assertTrue(
            format_license_url("bg-tv", "abc123").endswith("?deviceId=abc123")
        )
        self.assertIn("vipottvmxdrmwv.vip.hr", format_license_url("hr", device_id))
        self.assertIn("widevine.xploretv.at", format_license_url("at", device_id))
        self.assertEqual(service_defaults("bg")["license_device_id_format"], "base64")
        self.assertEqual(service_defaults("bg-tv")["license_device_id_format"], "raw")

    def test_user_agent_defaults_per_service_type(self):
        go = user_agent_headers("bg", "")
        self.assertEqual(go["User-Agent"], "android_phone")
        self.assertIn("Nexx 4.0 Android Phone", go["Zappware-User-Agent"])
        tablet = user_agent_headers("hr", "android_tablet")
        self.assertEqual(tablet["User-Agent"], "android_tablet")
        self.assertIn("Nexx 4.0 Android Tablet", tablet["Zappware-User-Agent"])
        self.assertEqual(
            user_agent_headers("bg", "kodi"),
            {"User-Agent": "Kodi A1 PVR/0.1"},
        )
        tv = user_agent_headers("hr-tv", "")
        self.assertEqual(tv["User-Agent"], "SMART_TV_ANDROID_TV/9")
        self.assertEqual(tv["Zappware-User-Agent"], "SMART_TV_ANDROID_TV/9")
        self.assertEqual(
            user_agent_headers("bg-tv", "kodi"),
            {"User-Agent": "Kodi A1 PVR/0.1"},
        )

    def test_channel_group_overrides_apply_only_to_bulgaria(self):
        self.assertIsNotNone(channel_group_override("231", "bg"))
        self.assertIsNone(channel_group_override("231", "rs"))
        self.assertIsNone(channel_group_override("231", "hr"))
        self.assertIsNone(channel_group_override("231", "bg-tv"))

    def test_xmltv_programme_language(self):
        channels = [{"id": "1", "title": "Kanal"}]
        events = {
            "1": [{
                "id": "event-1",
                "start": "2026-01-01T10:00:00Z",
                "end": "2026-01-01T11:00:00Z",
                "eventMetadata": {
                    "title": "Emisija",
                    "fullDescription": "Opis",
                    "genre": {"title": "Drama"},
                },
            }]
        }
        xml = build_xmltv(channels, events, allow_adult=False, lang="sr")
        self.assertIn('<title lang="sr">Emisija</title>', xml)
        self.assertIn('<desc lang="sr">Opis</desc>', xml)
        self.assertIn('<category lang="sr">Drama</category>', xml)
        default_xml = build_xmltv(channels, events, allow_adult=False)
        self.assertIn('<title lang="bg">Emisija</title>', default_xml)


if __name__ == "__main__":
    unittest.main()
