#!/usr/bin/env python3
"""Build the Kodi add-on repository published on GitHub Pages.

Output layout (``build/pages``)::

    index.html        (redirects to /repo/)
    .nojekyll
    repo/index.html
    repo/addons.xml
    repo/addons.xml.md5
    repo/repository.gyenchev.zip
    repo/plugin.video.a1xploretv/plugin.video.a1xploretv-<version>.zip
    repo/repository.gyenchev/repository.gyenchev-<version>.zip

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
REPO_ADDON_DIR = os.path.join(ROOT, "repository.gyenchev")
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
<title>Gyenchev Repository — добавки за Kodi</title>
</head>
<body>
<h1>Gyenchev Repository — добавки за Kodi</h1>
<p>Неофициално хранилище за добавки за Kodi. В момента съдържа
<strong>A1 Xplore TV PVR</strong> <code>%(plugin_version)s</code>.</p>
<h2>Инсталиране чрез източник</h2>
<ol>
<li>В Kodi отворете <strong>Настройки &rarr; Файлов мениджър &rarr; Добавяне на източник</strong>.</li>
<li>Въведете <code>https://gyenchev.github.io/repo/</code> и задайте име
<code>Gyenchev</code>.</li>
<li>Отворете <strong>Добавки &rarr; Инсталиране от zip файл &rarr; Gyenchev &rarr;
<code>%(repo)s.zip</code></strong> и инсталирайте хранилището.</li>
<li>Отворете <strong>Добавки &rarr; Инсталиране от хранилище &rarr; Gyenchev Repository
&rarr; Видео добавки &rarr; A1 Xplore TV PVR</strong> и инсталирайте добавката.</li>
</ol>
<h2>Инсталиране от изтеглен файл</h2>
<p>Изтеглете <code>%(repo)s.zip</code> от списъка с файлове по-долу и го инсталирайте
чрез <strong>Добавки &rarr; Инсталиране от zip файл</strong>.</p>
<h2>English</h2>
<p>Unofficial Kodi add-on repository. It currently hosts
<strong>A1 Xplore TV PVR</strong> <code>%(plugin_version)s</code>.</p>
<h3>Install from a source</h3>
<ol>
<li>In Kodi open <strong>Settings &rarr; File manager &rarr; Add source</strong>.</li>
<li>Enter <code>https://gyenchev.github.io/repo/</code> and name it
<code>Gyenchev</code>.</li>
<li>Open <strong>Add-ons &rarr; Install from zip file &rarr; Gyenchev &rarr;
<code>%(repo)s.zip</code></strong> and install the repository.</li>
<li>Open <strong>Add-ons &rarr; Install from repository &rarr; Gyenchev Repository
&rarr; Video add-ons &rarr; A1 Xplore TV PVR</strong> and install the add-on.</li>
</ol>
<h3>Install from a downloaded file</h3>
<p>Download <code>%(repo)s.zip</code> from the file list below and install it with
<strong>Add-ons &rarr; Install from zip file</strong>.</p>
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
<title>Gyenchev Repository</title>
</head>
<body>
<p><a href="repo/">Gyenchev Repository</a></p>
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
