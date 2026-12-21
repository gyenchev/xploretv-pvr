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
    get_operator,
    normalize_operator,
    state_file,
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

    def test_channel_group_overrides_apply_only_to_bulgaria(self):
        self.assertIsNotNone(channel_group_override("231", "bg"))
        self.assertIsNone(channel_group_override("231", "rs"))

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
