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
import sys
import xml.etree.ElementTree as ET
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADDON_DIR = os.path.join(ROOT, "plugin.video.a1xploretv")
MANIFEST = os.path.join(ADDON_DIR, "addon.xml")

EXCLUDED_DIRS = {"__pycache__", ".git", ".venv", "venv", "dist", "build"}
EXCLUDED_FILES = {".DS_Store", "Thumbs.db"}
EXCLUDED_SUFFIXES = (".pyc", ".pyo", ".zip", ".log")


def manifest_info():
    tree = ET.parse(MANIFEST)
    root = tree.getroot()
    addon_id = root.get("id")
    version = root.get("version")
    if not addon_id or not version:
        raise SystemExit("addon.xml is missing id or version")
    return addon_id, version


def archive_entries():
    """Yield (archive name, source path) in a stable order.

    Directories are yielded with a trailing slash and no source path; files are
    yielded with their path. Development leftovers are skipped.
    """
    root_name = os.path.basename(ADDON_DIR)
    yield root_name + "/", None
    for current, dirs, files in os.walk(ADDON_DIR):
        dirs[:] = sorted(d for d in dirs if d not in EXCLUDED_DIRS)
        for name in dirs:
            path = os.path.join(current, name)
            yield os.path.join(root_name, os.path.relpath(path, ADDON_DIR)) + "/", None
        for name in sorted(files):
            if name in EXCLUDED_FILES or name.endswith(EXCLUDED_SUFFIXES):
                continue
            path = os.path.join(current, name)
            yield os.path.join(root_name, os.path.relpath(path, ADDON_DIR)), path


def build_zip(output_path):
    parent = os.path.dirname(output_path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    count = 0
    with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for arcname, path in archive_entries():
            if path is None:
                archive.writestr(arcname, b"")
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
