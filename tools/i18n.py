#!/usr/bin/env python3
"""Check that every string the add-on uses exists in every language file.

Scans ``localized(<id>)`` calls and the numeric labels in ``settings.xml``, then
compares them with ``resources/language/*/strings.po``.

Usage:
    python3 tools/i18n.py
"""
import os
import re
import sys
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADDON_PATH = os.path.join(ROOT, "plugin.video.a1xploretv")
sys.path.insert(0, ADDON_PATH)

from lib.i18n import LANGUAGE_DIR, parse_po  # noqa: E402

LANGUAGES = (
    "resource.language.en_gb",
    "resource.language.bg_bg",
    "resource.language.sr_rs",
)
SOURCE_RE = re.compile(r"localized\(\s*(\d+)\s*\)")


def used_ids():
    ids = set()
    for current, dirs, files in os.walk(ADDON_PATH):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for name in sorted(files):
            if not name.endswith(".py"):
                continue
            with open(os.path.join(current, name), "r", encoding="utf-8") as handle:
                ids.update(int(value) for value in SOURCE_RE.findall(handle.read()))
    settings = ET.parse(os.path.join(ADDON_PATH, "resources", "settings.xml")).getroot()
    for element in settings.iter():
        for attribute in ("label", "help"):
            label = element.get(attribute)
            if label and label.isdigit():
                ids.add(int(label))
    return ids


def main():
    used = used_ids()
    tables = {
        language: parse_po(
            os.path.join(ADDON_PATH, LANGUAGE_DIR, language, "strings.po")
        )
        for language in LANGUAGES
    }
    problems = []
    for language, table in tables.items():
        missing = sorted(used - set(table))
        empty = sorted(string_id for string_id in used if not table.get(string_id))
        if missing:
            problems.append(
                "%s is missing ids: %s"
                % (language, ", ".join(str(value) for value in missing))
            )
        if empty:
            problems.append(
                "%s has empty strings for: %s"
                % (language, ", ".join(str(value) for value in empty))
            )
    english = tables[LANGUAGES[0]]
    for language in LANGUAGES[1:]:
        table = tables[language]
        only_english = sorted(set(english) - set(table))
        only_other = sorted(set(table) - set(english))
        if only_english:
            problems.append(
                "%s is missing ids: %s" % (language, ", ".join(str(value) for value in only_english))
            )
        if only_other:
            problems.append(
                "%s has extra ids: %s" % (language, ", ".join(str(value) for value in only_other))
            )

    unused = sorted(set(english) - used)
    print("used    %d ids" % len(used))
    for language, table in tables.items():
        print("%-28s %d strings" % (language, len(table)))
    if unused:
        print("unused  %s" % ", ".join(str(value) for value in unused))
    for problem in problems:
        print("error   %s" % problem)
    if problems:
        return 1
    print("translations OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
