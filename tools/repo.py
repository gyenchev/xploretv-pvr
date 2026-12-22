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

The repository serves the last ``MAX_VERSIONS`` releases so Kodi's
**Add-on information -> Versions** dialog can install older builds. Release
versions come from stable ``v<major>.<minor>.<patch>`` tags (pre-release tags
such as ``v0.2.0-pre`` are ignored): the tag at HEAD is built from the working
tree, older ones are exported from their tags. Before the first tag the
``addon.xml`` version is used. The repository add-on version is independent
and comes from its own manifest.

Usage:
    python3 tools/repo.py
    python3 tools/repo.py --version 0.1.0 --output-dir /tmp/pages
"""
import argparse
import copy
import hashlib
import io
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import xml.etree.ElementTree as ET

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS_DIR)
sys.path.insert(0, TOOLS_DIR)

import package  # noqa: E402
import release  # noqa: E402

PLUGIN_PATH = "plugin.video.a1xploretv"
PLUGIN_DIR = os.path.join(ROOT, PLUGIN_PATH)
REPO_ADDON_DIR = os.path.join(ROOT, "repository.gyenchev")
SOURCE_URL = "https://github.com/gyenchev/xploretv-pvr"
MAX_VERSIONS = 5


def head_tag_version():
    """Version of the ``v*`` tag at HEAD, or ``None``."""
    tagged = release.git(
        "tag", "--points-at", "HEAD", "--list", "v*", "--sort=-v:refname"
    )
    for line in tagged.splitlines():
        version = line.strip().lstrip("v")
        if release.VERSION_RE.match(version):
            return version
    return None


def release_tags():
    """[(version, tag)] for every release tag, newest version first."""
    output = release.git("tag", "--list", "v*", "--sort=-v:refname")
    result = []
    for line in output.splitlines():
        tag = line.strip()
        version = tag.lstrip("v")
        if not release.VERSION_RE.match(version):
            continue
        # Skip tags from before the add-on existed in the tree.
        check = subprocess.run(
            ("git", "cat-file", "-e", "%s:%s/addon.xml" % (tag, PLUGIN_PATH)),
            cwd=ROOT,
            capture_output=True,
            check=False,
        )
        if check.returncode != 0:
            continue
        result.append((version, tag))
    return result


def resolve_version(explicit=None):
    """Newest version the repository serves."""
    if explicit:
        return explicit.lstrip("v")
    version = head_tag_version()
    if version:
        return version
    tags = release_tags()
    if tags:
        # An untagged HEAD must not make the repository advertise a stale
        # addon.xml version; keep serving the latest release instead.
        return tags[0][0]
    return package.manifest_info(PLUGIN_DIR)[1]


def shipped_versions(explicit=None):
    """[(version, tag or None)] newest first, at most ``MAX_VERSIONS``."""
    current = resolve_version(explicit)
    if explicit:
        return [(current, None)]
    head = head_tag_version()
    versions = [
        (version, None if version == head else tag)
        for version, tag in release_tags()[:MAX_VERSIONS]
    ]
    if not versions or versions[0][0] != current:
        versions.insert(0, (current, None))
        versions = versions[:MAX_VERSIONS]
    return versions


def manifest_root(addon_dir):
    return ET.parse(os.path.join(addon_dir, "addon.xml")).getroot()


def plugin_manifest(version, tag):
    """addon.xml of one release, with the version baked into the archive."""
    if tag:
        content = release.git("show", "%s:%s/addon.xml" % (tag, PLUGIN_PATH))
        root = ET.fromstring(content)
    else:
        root = copy.deepcopy(manifest_root(PLUGIN_DIR))
    root.set("version", version)
    return root


def export_tag(tag, destination):
    """Write the add-on tree of *tag* into *destination*."""
    archive = subprocess.run(
        ("git", "archive", "--format=tar", tag, PLUGIN_PATH),
        cwd=ROOT,
        capture_output=True,
        check=False,
    )
    if archive.returncode != 0:
        raise SystemExit(
            "git archive %s failed: %s"
            % (tag, archive.stderr.decode("utf-8", "replace").strip())
        )
    with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as tar:
        try:
            tar.extractall(destination, filter="data")
        except TypeError:  # Python < 3.12
            tar.extractall(destination)


def addons_xml(plugin_entries):
    root = ET.Element("addons")
    for entry in plugin_entries:
        root.append(entry)
    root.append(copy.deepcopy(manifest_root(REPO_ADDON_DIR)))
    body = ET.tostring(root, encoding="unicode")
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        + body
        + "\n"
    ).encode("utf-8")


def plugin_file_links(versions, plugin_id):
    return "\n".join(
        '<li><a href="%(id)s/%(id)s-%(version)s.zip">%(id)s-%(version)s.zip</a></li>'
        % {"id": plugin_id, "version": version}
        for version in versions
    )


def index_html(plugin_version, plugin_versions, plugin_id, repo_id, repo_version):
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
%(plugin_files)s
</ul>
<p>Source: https://github.com/gyenchev/xploretv-pvr</p>
<p>Repository add-on: <code>%(repo)s %(repo_version)s</code></p>
</body>
</html>
""" % {
        "repo": repo_id,
        "plugin_version": plugin_version,
        "plugin_files": plugin_file_links(plugin_versions, plugin_id),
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


def build(output_dir, explicit_version=None):
    versions = shipped_versions(explicit_version)
    current = versions[0][0]
    if not release.VERSION_RE.match(current):
        raise SystemExit("invalid version %r; expected X.Y.Z" % current)

    site_dir = os.path.abspath(output_dir)
    repo_dir = os.path.join(site_dir, "repo")
    if os.path.isdir(site_dir):
        shutil.rmtree(site_dir)
    os.makedirs(repo_dir)

    plugin_id, _ = package.manifest_info(PLUGIN_DIR)
    repo_id, repo_version = package.manifest_info(REPO_ADDON_DIR)

    manifests = []
    plugin_files = 0
    for version, tag in versions:
        plugin_zip = os.path.join(
            repo_dir, plugin_id, "%s-%s.zip" % (plugin_id, version)
        )
        if tag:
            with tempfile.TemporaryDirectory() as tmp:
                export_tag(tag, tmp)
                plugin_files += package.build_zip(
                    plugin_zip, os.path.join(tmp, PLUGIN_PATH), version
                )
        else:
            plugin_files += package.build_zip(plugin_zip, PLUGIN_DIR, version)
        manifests.append(plugin_manifest(version, tag))

    repo_zip = os.path.join(
        repo_dir, repo_id, "%s-%s.zip" % (repo_id, repo_version)
    )
    repo_files = package.build_zip(repo_zip, REPO_ADDON_DIR)
    shutil.copyfile(repo_zip, os.path.join(repo_dir, "%s.zip" % repo_id))

    data = addons_xml(manifests)
    with open(os.path.join(repo_dir, "addons.xml"), "wb") as handle:
        handle.write(data)
    digest = hashlib.md5(data).hexdigest()
    with open(
        os.path.join(repo_dir, "addons.xml.md5"), "w", encoding="ascii"
    ) as handle:
        handle.write(digest + "\n")

    page = index_html(
        current, [version for version, _ in versions], plugin_id, repo_id, repo_version
    )
    with open(os.path.join(repo_dir, "index.html"), "w", encoding="utf-8") as handle:
        handle.write(page)
    with open(os.path.join(site_dir, "index.html"), "w", encoding="utf-8") as handle:
        handle.write(root_index_html())
    open(os.path.join(site_dir, ".nojekyll"), "w").close()

    print("site      %s" % site_dir)
    print("plugin    %s %s (%d files)" % (plugin_id, current, plugin_files))
    print("versions  %s" % ", ".join(version for version, _ in versions))
    print("repo      %s %s (%d files)" % (repo_id, repo_version, repo_files))
    print("addons    %s" % os.path.join(repo_dir, "addons.xml"))
    print("md5       %s" % digest)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--version",
        default=None,
        help="single version to build from the working tree "
        "(default: the last %d releases)" % MAX_VERSIONS,
    )
    parser.add_argument(
        "--output-dir",
        default=os.path.join(ROOT, "build", "pages"),
        help="directory for the Pages artifact (default: build/pages)",
    )
    args = parser.parse_args(argv)

    build(args.output_dir, args.version)
    return 0


if __name__ == "__main__":
    sys.exit(main())
