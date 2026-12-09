#!/usr/bin/env python3
"""Build the Kodi add-on repository published on GitHub Pages.

Output layout (``build/pages``)::

    index.html        (redirects to /repo/)
    .nojekyll
    repo/index.html
    repo/addons.xml
    repo/addons.xml.md5
    repo/repository.a1xploretv.zip
    repo/plugin.video.a1xploretv/plugin.video.a1xploretv-<version>.zip
    repo/repository.a1xploretv/repository.a1xploretv-<version>.zip

The tree is published to the ``gyenchev.github.io`` user site, so the
repository lives at ``https://gyenchev.github.io/repo/``.

The plugin version defaults to the ``v*`` tag at HEAD, so the repository always
serves the released build; without a tag it falls back to ``addon.xml``. The
repository add-on version is independent and comes from its own manifest.

Usage:
    python3 tools/repo.py
    python3 tools/repo.py --version 0.1.0 --output-dir /tmp/pages
"""
import argparse
import copy
import hashlib
import os
import shutil
import sys
import xml.etree.ElementTree as ET

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS_DIR)
sys.path.insert(0, TOOLS_DIR)

import package  # noqa: E402
import release  # noqa: E402

PLUGIN_DIR = os.path.join(ROOT, "plugin.video.a1xploretv")
REPO_ADDON_DIR = os.path.join(ROOT, "repository.a1xploretv")
SOURCE_URL = "https://github.com/gyenchev/xploretv-pvr"


def resolve_version(explicit=None):
    if explicit:
        return explicit.lstrip("v")
    tagged = release.git(
        "tag", "--points-at", "HEAD", "--list", "v*", "--sort=-v:refname"
    )
    if tagged:
        return tagged.splitlines()[0].lstrip("v")
    return package.manifest_info(PLUGIN_DIR)[1]


def manifest_root(addon_dir):
    return ET.parse(os.path.join(addon_dir, "addon.xml")).getroot()


def addons_xml(version):
    root = ET.Element("addons")
    plugin = copy.deepcopy(manifest_root(PLUGIN_DIR))
    plugin.set("version", version)
    root.append(plugin)
    root.append(copy.deepcopy(manifest_root(REPO_ADDON_DIR)))
    body = ET.tostring(root, encoding="unicode")
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        + body
        + "\n"
    ).encode("utf-8")


def index_html(plugin_version, repo_id, repo_version):
    return """<!doctype html>
<html lang="bg">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>A1 Xplore TV — хранилище за Kodi</title>
</head>
<body>
<h1>A1 Xplore TV — хранилище за Kodi</h1>
<p>Неофициално хранилище за добавката A1 Xplore TV PVR. Текуща версия:
<code>%(plugin_version)s</code>.</p>
<h2>Инсталиране</h2>
<ol>
<li>Изтеглете <code>%(repo)s.zip</code> от списъка с файлове по-долу.</li>
<li>В Kodi отворете <strong>Добавки &rarr; Инсталиране от zip файл</strong> и изберете файла.</li>
<li>След това отворете <strong>Добавки &rarr; Инсталиране от хранилище &rarr; A1 Xplore TV Repository &rarr; Видео добавки</strong> и инсталирайте <strong>A1 Xplore TV PVR</strong>.</li>
</ol>
<h2>English</h2>
<p>Unofficial repository for the A1 Xplore TV PVR add-on. Current version:
<code>%(plugin_version)s</code>.</p>
<ol>
<li>Download <code>%(repo)s.zip</code> from the file list below.</li>
<li>In Kodi open <strong>Add-ons &rarr; Install from zip file</strong> and pick the file.</li>
<li>Then open <strong>Add-ons &rarr; Install from repository &rarr; A1 Xplore TV Repository &rarr; Video add-ons</strong> and install <strong>A1 Xplore TV PVR</strong>.</li>
</ol>
<h2>Файлове / Files</h2>
<ul>
<li><a href="%(repo)s.zip">%(repo)s.zip</a></li>
<li><a href="addons.xml">addons.xml</a></li>
<li><a href="addons.xml.md5">addons.xml.md5</a></li>
<li><a href="plugin.video.a1xploretv/plugin.video.a1xploretv-%(plugin_version)s.zip">plugin.video.a1xploretv-%(plugin_version)s.zip</a></li>
</ul>
<p>Source: https://github.com/gyenchev/xploretv-pvr</p>
<p>Repository add-on: <code>%(repo)s %(repo_version)s</code></p>
</body>
</html>
""" % {
        "repo": repo_id,
        "plugin_version": plugin_version,
        "repo_version": repo_version,
    }


def root_index_html():
    return """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="refresh" content="0; url=repo/">
<title>A1 Xplore TV Kodi repository</title>
</head>
<body>
<p><a href="repo/">A1 Xplore TV Kodi repository</a></p>
</body>
</html>
"""


def build(output_dir, version):
    if not release.VERSION_RE.match(version):
        raise SystemExit("invalid version %r; expected X.Y.Z" % version)

    site_dir = os.path.abspath(output_dir)
    repo_dir = os.path.join(site_dir, "repo")
    if os.path.isdir(site_dir):
        shutil.rmtree(site_dir)
    os.makedirs(repo_dir)

    plugin_id, _ = package.manifest_info(PLUGIN_DIR)
    repo_id, repo_version = package.manifest_info(REPO_ADDON_DIR)

    plugin_zip = os.path.join(
        repo_dir, plugin_id, "%s-%s.zip" % (plugin_id, version)
    )
    plugin_files = package.build_zip(plugin_zip, PLUGIN_DIR, version)

    repo_zip = os.path.join(
        repo_dir, repo_id, "%s-%s.zip" % (repo_id, repo_version)
    )
    repo_files = package.build_zip(repo_zip, REPO_ADDON_DIR)
    shutil.copyfile(repo_zip, os.path.join(repo_dir, "%s.zip" % repo_id))

    data = addons_xml(version)
    with open(os.path.join(repo_dir, "addons.xml"), "wb") as handle:
        handle.write(data)
    digest = hashlib.md5(data).hexdigest()
    with open(
        os.path.join(repo_dir, "addons.xml.md5"), "w", encoding="ascii"
    ) as handle:
        handle.write(digest + "\n")

    page = index_html(version, repo_id, repo_version)
    with open(os.path.join(repo_dir, "index.html"), "w", encoding="utf-8") as handle:
        handle.write(page)
    with open(os.path.join(site_dir, "index.html"), "w", encoding="utf-8") as handle:
        handle.write(root_index_html())
    open(os.path.join(site_dir, ".nojekyll"), "w").close()

    print("site      %s" % site_dir)
    print("plugin    %s %s (%d files)" % (plugin_id, version, plugin_files))
    print("repo      %s %s (%d files)" % (repo_id, repo_version, repo_files))
    print("addons    %s" % os.path.join(repo_dir, "addons.xml"))
    print("md5       %s" % digest)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--version",
        default=None,
        help="plugin version (default: v* tag at HEAD, then addon.xml)",
    )
    parser.add_argument(
        "--output-dir",
        default=os.path.join(ROOT, "build", "pages"),
        help="directory for the Pages artifact (default: build/pages)",
    )
    args = parser.parse_args(argv)

    build(args.output_dir, resolve_version(args.version))
    return 0


if __name__ == "__main__":
    sys.exit(main())
