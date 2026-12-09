# -*- coding: utf-8 -*-
"""Add-on strings in the Kodi UI language.

Kodi loads ``resources/language/resource.language.<lang>/strings.po`` itself;
the development tools run outside Kodi and use the English table as fallback.
"""
import os

from .util import ADDON, KODI, addon_path

LANGUAGE_DIR = os.path.join("resources", "language")
DEFAULT_LANGUAGE = "resource.language.en_gb"

_CACHE = {}
_ESCAPES = {"n": "\n", "t": "\t", '"': '"', "\\": "\\"}


def _unescape(value):
    result = []
    pending = False
    for char in value:
        if pending:
            result.append(_ESCAPES.get(char, "\\" + char))
            pending = False
        elif char == "\\":
            pending = True
        else:
            result.append(char)
    return "".join(result)


def _quoted(line):
    if '"' not in line:
        return None
    return _unescape(line[line.index('"') + 1:line.rindex('"')])


def parse_po(path):
    """{string id: text} of one strings.po file, translations over msgids."""
    strings = {}
    string_id = msgid = msgstr = None
    with open(path, "r", encoding="utf-8") as handle:
        for raw in handle:
            line = raw.strip()
            if line.startswith("msgctxt"):
                string_id = int(line.split('"')[1].lstrip("#"))
                msgid = msgstr = None
            elif line.startswith("msgid"):
                msgid = _quoted(line)
            elif line.startswith("msgstr"):
                msgstr = _quoted(line)
            elif not line:
                if string_id is not None:
                    strings[string_id] = msgstr or msgid or ""
                string_id = msgid = msgstr = None
    if string_id is not None:
        strings[string_id] = msgstr or msgid or ""
    return strings


def english():
    if DEFAULT_LANGUAGE not in _CACHE:
        path = os.path.join(addon_path(), LANGUAGE_DIR, DEFAULT_LANGUAGE, "strings.po")
        _CACHE[DEFAULT_LANGUAGE] = parse_po(path) if os.path.exists(path) else {}
    return _CACHE[DEFAULT_LANGUAGE]


def localized(string_id):
    """String *string_id* in the Kodi UI language, English elsewhere."""
    if KODI:
        text = ADDON.getLocalizedString(string_id)
        if text:
            return text
    return english().get(string_id, "")
