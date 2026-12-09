#!/usr/bin/env python3
"""Build an installable Kodi add-on zip.

The archive contains the add-on directory at its root, which is the layout Kodi
expects for "Install from zip file". Version and add-on ID are read from
addon.xml, so the archive name always matches the manifest.

Usage:
    python3 tools/package.py
    python3 tools/package.py --output-dir /tmp/a1-release
"""
import argparse
import hashlib
import os
import re
import sys
import xml.etree.ElementTree as ET
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADDON_DIR = os.path.join(ROOT, "plugin.video.a1xploretv")
MANIFEST = os.path.join(ADDON_DIR, "addon.xml")

EXCLUDED_DIRS = {"__pycache__", ".git", ".venv", "venv", "dist", "build"}
EXCLUDED_FILES = {".DS_Store", "Thumbs.db"}
EXCLUDED_SUFFIXES = (".pyc", ".pyo", ".zip", ".log")


def manifest_info(addon_dir=ADDON_DIR):
    tree = ET.parse(os.path.join(addon_dir, "addon.xml"))
    root = tree.getroot()
    addon_id = root.get("id")
    version = root.get("version")
    if not addon_id or not version:
        raise SystemExit("addon.xml is missing id or version")
    return addon_id, version


def archive_entries(addon_dir=ADDON_DIR):
    """Yield (archive name, source path) in a stable order.

    Directories are yielded with a trailing slash and no source path; files are
    yielded with their path. Development leftovers are skipped.
    """
    root_name = os.path.basename(addon_dir)
    yield root_name + "/", None
    for current, dirs, files in os.walk(addon_dir):
        dirs[:] = sorted(d for d in dirs if d not in EXCLUDED_DIRS)
        for name in dirs:
            path = os.path.join(current, name)
            yield os.path.join(root_name, os.path.relpath(path, addon_dir)) + "/", None
        for name in sorted(files):
            if name in EXCLUDED_FILES or name.endswith(EXCLUDED_SUFFIXES):
                continue
            path = os.path.join(current, name)
            yield os.path.join(root_name, os.path.relpath(path, addon_dir)), path


def manifest_with_version(addon_dir, version):
    """Return addon.xml bytes with the version attribute set to *version*."""
    with open(os.path.join(addon_dir, "addon.xml"), encoding="utf-8") as handle:
        content = handle.read()
    updated, count = re.subn(
        r'(<addon\b[^>]*\bversion=")[^"]+(")',
        r"\g<1>%s\g<2>" % version,
        content,
        count=1,
    )
    if count != 1:
        raise SystemExit("could not find the version attribute in addon.xml")
    return updated.encode("utf-8")


def build_zip(output_path, addon_dir=ADDON_DIR, manifest_version=None):
    parent = os.path.dirname(output_path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    manifest_name = os.path.join(os.path.basename(addon_dir), "addon.xml")
    manifest_data = None
    if manifest_version:
        manifest_data = manifest_with_version(addon_dir, manifest_version)
    count = 0
    with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for arcname, path in archive_entries(addon_dir):
            if path is None:
                archive.writestr(arcname, b"")
            elif manifest_data is not None and arcname == manifest_name:
                archive.writestr(arcname, manifest_data)
                count += 1
            else:
                archive.write(path, arcname)
                count += 1
    return count


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir",
        default=os.path.join(ROOT, "dist"),
        help="directory for the zip (default: dist/)",
    )
    args = parser.parse_args()

    addon_id, version = manifest_info()
    output_path = os.path.join(args.output_dir, "%s-%s.zip" % (addon_id, version))
    count = build_zip(output_path)
    size = os.path.getsize(output_path)
    print("built  %s" % output_path)
    print("files  %d" % count)
    print("size   %d bytes (%.1f KiB)" % (size, size / 1024.0))
    print("sha256 %s" % sha256(output_path))


if __name__ == "__main__":
    main()
