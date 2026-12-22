#!/usr/bin/env python3
"""Build the add-on archive and publish a GitHub release.

The release version is the next patch/minor/major after the latest reachable
stable ``v*`` tag, or the version in ``plugin.video.a1xploretv/addon.xml`` for
the first release. The workflow tags the current commit and never commits to
``main``; the manifest inside the zip is patched to the release version. The
release body lists every commit added since the previous tag. Pre-releases use
a ``v<version>-pre`` tag and are ignored by the Kodi repository builder.

In GitHub Actions most arguments come from the workflow environment:

    GITHUB_TOKEN        built-in job token
    GITHUB_API_URL      https://api.github.com
    GITHUB_REPOSITORY   e.g. gyenchev/xploretv-pvr
    GITHUB_SERVER_URL   https://github.com

Local use:

    python3 tools/release.py --dry-run
    GITHUB_TOKEN=... python3 tools/release.py
"""
import argparse
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS_DIR)
sys.path.insert(0, TOOLS_DIR)

import package  # noqa: E402  (local helper next to this file)

DEFAULT_API_URL = "https://api.github.com"
DEFAULT_UPLOAD_URL = "https://uploads.github.com"
DEFAULT_REPOSITORY = "gyenchev/xploretv-pvr"
DEFAULT_SERVER_URL = "https://github.com"


class ApiError(RuntimeError):
    pass


def git(*args, check=True):
    result = subprocess.run(
        ("git",) + args,
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    if check and result.returncode != 0:
        raise SystemExit("git %s failed: %s" % (" ".join(args), result.stderr.strip()))
    return result.stdout.strip()


VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")
MANIFEST_PATH = os.path.join(ROOT, "plugin.video.a1xploretv", "addon.xml")


def bump_version(version, part):
    if not VERSION_RE.match(version):
        raise SystemExit("cannot bump non-numeric version %r in addon.xml" % version)
    major, minor, patch = (int(item) for item in version.split("."))
    if part == "major":
        return "%d.0.0" % (major + 1)
    if part == "minor":
        return "%d.%d.0" % (major, minor + 1)
    if part == "patch":
        return "%d.%d.%d" % (major, minor, patch + 1)
    raise SystemExit("unknown bump part %r" % part)


def read_manifest():
    with open(MANIFEST_PATH, encoding="utf-8") as handle:
        return handle.read()


def write_manifest(content):
    temporary = MANIFEST_PATH + ".tmp"
    with open(temporary, "w", encoding="utf-8") as handle:
        handle.write(content)
    os.replace(temporary, MANIFEST_PATH)


def set_manifest_version(version):
    content = read_manifest()
    updated, count = re.subn(
        r'(<addon\b[^>]*\bversion=")[^"]+(")',
        r"\g<1>%s\g<2>" % version,
        content,
        count=1,
    )
    if count != 1:
        raise SystemExit("could not find the version attribute in addon.xml")
    write_manifest(updated)


def is_ancestor(tag):
    result = subprocess.run(
        ("git", "merge-base", "--is-ancestor", tag, "HEAD"),
        cwd=ROOT,
        capture_output=True,
        check=False,
    )
    return result.returncode == 0


def stable_tags():
    """Stable version tags only (prerelease tags end in ``-pre``)."""
    output = git("tag", "--list", "v*", "--sort=-v:refname")
    return [
        line.strip()
        for line in output.splitlines()
        if line.strip() and VERSION_RE.match(line.strip().lstrip("v"))
    ]


def previous_tag(tag):
    """Latest reachable stable version tag that is not the tag being released."""
    for candidate in stable_tags():
        if candidate != tag and is_ancestor(candidate):
            return candidate
    return None


def latest_tag():
    """Highest stable version tag reachable from HEAD."""
    for candidate in stable_tags():
        if is_ancestor(candidate):
            return candidate
    return None


def tag_at_head(tag):
    return git("rev-parse", "%s^{commit}" % tag) == git("rev-parse", "HEAD")


def commits_since(previous):
    """Return [(short_sha, subject, author)] for commits added to the release."""
    revision = "%s..HEAD" % previous if previous else "HEAD"
    output = git("log", "--pretty=format:%h%x1f%s%x1f%an", revision)
    commits = []
    for line in output.splitlines():
        parts = line.split("\x1f")
        if len(parts) == 3:
            commits.append(tuple(parts))
    return commits


def release_body(version, tag, previous, commits, asset_name, digest, repo_url):
    lines = [
        "Unofficial Kodi PVR add-on for A1 Xplore TV. Content rights remain "
        "with A1 Bulgaria.",
        "",
        "## Changes since %s" % previous if previous else "## Changes",
        "",
    ]
    if commits:
        for sha, subject, author in commits:
            lines.append("- `%s` %s — %s" % (sha, subject, author))
    else:
        lines.append("- No commits since the previous release.")
    lines.append("")
    if previous and repo_url:
        lines.append(
            "**Full changelog:** %s/compare/%s...%s"
            % (repo_url.rstrip("/"), previous, tag)
        )
        lines.append("")
    lines += [
        "## Install",
        "",
        "1. Install `%s` with **Add-ons → Install from zip file**." % asset_name,
        "2. Open the add-on settings and enter your A1 account.",
        "3. Run **Generate playlist & EPG now**, then **Configure IPTV Simple Client**.",
        "",
        "Requires Kodi 21, `pvr.iptvsimple`, `inputstream.adaptive`, a working "
        "Widevine CDM and an A1 Xplore TV subscription.",
        "",
        "## Package",
        "",
        "| File | SHA-256 |",
        "| --- | --- |",
        "| `%s` | `%s` |" % (asset_name, digest),
    ]
    return "\n".join(lines) + "\n"


def api(api_url, auth, method, path, payload=None):
    url = api_url.rstrip("/") + path
    headers = {
        "Authorization": auth,
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            body = response.read()
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace").strip()
        raise ApiError("%s %s failed: HTTP %s %s" % (method, path, exc.code, detail))
    if not body:
        return None
    return json.loads(body.decode("utf-8"))


def _not_found(exc):
    return "HTTP 404" in str(exc) or "HTTP 422" in str(exc)


def get_release(api_url, auth, repository, tag):
    try:
        return api(
            api_url,
            auth,
            "GET",
            "/repos/%s/releases/tags/%s" % (repository, urllib.parse.quote(tag)),
        )
    except ApiError as exc:
        if _not_found(exc):
            return None
        raise


def get_tag(api_url, auth, repository, tag):
    try:
        return api(
            api_url,
            auth,
            "GET",
            "/repos/%s/git/ref/tags/%s" % (repository, urllib.parse.quote(tag)),
        )
    except ApiError as exc:
        if _not_found(exc):
            return None
        raise


def delete_release(api_url, auth, repository, release_id):
    api(api_url, auth, "DELETE", "/repos/%s/releases/%d" % (repository, release_id))


def delete_tag(api_url, auth, repository, tag):
    api(
        api_url,
        auth,
        "DELETE",
        "/repos/%s/git/refs/tags/%s" % (repository, urllib.parse.quote(tag)),
    )


def create_release(api_url, auth, repository, payload):
    return api(api_url, auth, "POST", "/repos/%s/releases" % repository, payload)


def upload_asset(upload_url, auth, repository, release_id, path):
    filename = os.path.basename(path)
    with open(path, "rb") as handle:
        content = handle.read()
    url = "%s/repos/%s/releases/%d/assets?name=%s" % (
        upload_url.rstrip("/"),
        repository,
        release_id,
        urllib.parse.quote(filename),
    )
    request = urllib.request.Request(
        url,
        data=content,
        headers={
            "Authorization": auth,
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/zip",
            "X-GitHub-Api-Version": "2022-11-28",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=300) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace").strip()
        raise ApiError("asset upload failed: HTTP %s %s" % (exc.code, detail))


def write_summary(text):
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not path:
        return
    try:
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(text + "\n")
    except OSError:
        pass


def write_output(**values):
    path = os.environ.get("GITHUB_OUTPUT")
    if not path:
        return
    try:
        with open(path, "a", encoding="utf-8") as handle:
            for key, value in values.items():
                handle.write("%s=%s\n" % (key, value))
    except OSError:
        pass


def as_bool(value):
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--api-url",
        default=os.environ.get("GITHUB_API_URL") or DEFAULT_API_URL,
        help="GitHub API base URL (default: $GITHUB_API_URL or %s)" % DEFAULT_API_URL,
    )
    parser.add_argument(
        "--repository",
        default=os.environ.get("GITHUB_REPOSITORY") or DEFAULT_REPOSITORY,
        help="owner/repo (default: $GITHUB_REPOSITORY or %s)" % DEFAULT_REPOSITORY,
    )
    parser.add_argument(
        "--repo-url",
        default=None,
        help="HTML URL of the repository, used for the changelog link",
    )
    parser.add_argument(
        "--token",
        default=os.environ.get("GITHUB_TOKEN"),
        help="API token (default: $GITHUB_TOKEN)",
    )
    parser.add_argument(
        "--output-dir",
        default=os.path.join(ROOT, "dist"),
        help="directory for the zip (default: dist/)",
    )
    parser.add_argument(
        "--draft",
        nargs="?",
        const=True,
        default=False,
        type=as_bool,
        help="create the release as a draft (default: false)",
    )
    parser.add_argument(
        "--prerelease",
        nargs="?",
        const=True,
        default=False,
        type=as_bool,
        help="mark the release as a pre-release (default: false)",
    )
    parser.add_argument(
        "--overwrite",
        nargs="?",
        const=True,
        default=False,
        type=as_bool,
        help="replace the release for the tag at HEAD",
    )
    parser.add_argument(
        "--bump",
        choices=("patch", "minor", "major"),
        default="patch",
        help="version bump relative to the latest v* tag (default: patch)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="build the archive and print the release body without calling the API",
    )
    return parser.parse_args(argv)


def print_summary(current_version, version, bump, tag, previous, commits,
                  target, asset_path, file_count, size, digest):
    note = ""
    if version != current_version:
        note = " (%s bump from %s)" % (bump, current_version)
    print("current   %s" % current_version)
    print("version   %s%s" % (version, note))
    print("tag       %s" % tag)
    print("previous  %s" % (previous or "(none)"))
    print("commits   %d" % len(commits))
    print("target    %s" % target)
    print("archive   %s" % asset_path)
    print("files     %d" % file_count)
    print("size      %d bytes (%.1f KiB)" % (size, size / 1024.0))
    print("sha256    %s" % digest)


def main(argv=None):
    args = parse_args(argv)

    repository = args.repository
    repo_url = args.repo_url
    if not repo_url:
        server_url = os.environ.get("GITHUB_SERVER_URL") or DEFAULT_SERVER_URL
        repo_url = "%s/%s" % (server_url.rstrip("/"), repository)

    addon_id, addon_version = package.manifest_info()
    latest = latest_tag()
    base_version = latest[1:] if latest else addon_version

    if args.overwrite:
        if not latest or not tag_at_head(latest):
            raise SystemExit("--overwrite needs an existing tag at HEAD")
        version = base_version
    elif latest is None:
        version = addon_version
    elif tag_at_head(latest):
        print("nothing to release: %s already points at HEAD" % latest)
        return 0
    else:
        version = bump_version(base_version, args.bump)

    tag = "v%s%s" % (version, "-pre" if args.prerelease else "")
    auth = None
    existing = None
    if not args.dry_run:
        if not args.token:
            raise SystemExit(
                "no API token: set GITHUB_TOKEN (or pass --token) to publish the release"
            )
        auth = "Bearer %s" % args.token
        existing = get_release(args.api_url, auth, repository, tag)
        remote_tag = get_tag(args.api_url, auth, repository, tag)
        if (existing is not None or remote_tag is not None) and not args.overwrite:
            raise SystemExit(
                "tag %s already exists; pass --overwrite to replace it, "
                "or choose a larger --bump" % tag
            )

    original_manifest = read_manifest()
    set_manifest_version(version)
    try:
        asset_name = "%s-%s.zip" % (addon_id, version)
        asset_path = os.path.join(args.output_dir, asset_name)
        file_count = package.build_zip(asset_path)
        digest = package.sha256(asset_path)
        size = os.path.getsize(asset_path)
        previous = previous_tag(tag)
        target = git("rev-parse", "HEAD")

        if args.dry_run:
            commits = commits_since(previous)
            body = release_body(
                version, tag, previous, commits, asset_name, digest, repo_url
            )
            print_summary(
                base_version, version, args.bump, tag, previous, commits,
                target, asset_path, file_count, size, digest,
            )
            print("\n--- release body ---\n")
            print(body)
            print(
                "(dry run: addon.xml restored to %s; nothing tagged or published)"
                % addon_version
            )
            return 0
    finally:
        if args.dry_run:
            write_manifest(original_manifest)

    if existing is not None:
        print("deleting existing release %s" % existing.get("id"))
        delete_release(args.api_url, auth, repository, existing["id"])
    # Deleting a release leaves the tag in place, so remove it separately.
    if get_tag(args.api_url, auth, repository, tag) is not None:
        print("deleting existing tag %s" % tag)
        delete_tag(args.api_url, auth, repository, tag)

    # Tags are the version source of truth; main is never modified.
    git("tag", "-f", tag, target)
    git("push", "--force", "origin", "refs/tags/%s" % tag)
    print("tagged    %s at %s" % (tag, target))

    commits = commits_since(previous)
    body = release_body(
        version, tag, previous, commits, asset_name, digest, repo_url
    )
    print_summary(
        base_version, version, args.bump, tag, previous, commits,
        target, asset_path, file_count, size, digest,
    )

    release = create_release(
        args.api_url,
        auth,
        repository,
        {
            "tag_name": tag,
            "target_commitish": target,
            "name": "A1 Xplore TV PVR %s" % version,
            "body": body,
            "draft": bool(args.draft),
            "prerelease": bool(args.prerelease),
        },
    )
    print("created release %s" % release.get("html_url", release.get("id")))

    try:
        asset = upload_asset(
            DEFAULT_UPLOAD_URL, auth, repository, release["id"], asset_path
        )
    except ApiError as exc:
        raise SystemExit(
            "%s\nrelease exists at %s; upload %s manually"
            % (exc, release.get("html_url", tag), asset_path)
        )

    print(
        "uploaded %s (%d bytes)"
        % (asset.get("name", asset_name), asset.get("size", size))
    )
    print("release   %s" % release.get("html_url", tag))
    write_output(released="true", version=version, tag=tag)
    write_summary(
        "### Released A1 Xplore TV PVR %s\n\n"
        "- Tag: `%s`\n- Archive: `%s`\n- SHA-256: `%s`\n- Release: %s"
        % (version, tag, asset_name, digest, release.get("html_url", tag))
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
