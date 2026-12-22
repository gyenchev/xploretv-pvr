> [Български](development.md) · [English](development.en.md) · [Srpski](development.sr.md)

# Development and releases

This repository contains the Kodi add-on plus the tools used to develop and
package it. User-facing documentation lives in
[`plugin.video.a1xploretv/README.en.md`](../plugin.video.a1xploretv/README.en.md).
The reverse-engineered A1 API reference is in
[`a1-xploretv-api.en.md`](a1-xploretv-api.en.md).

## Repository layout

| Path | Purpose |
|---|---|
| `plugin.video.a1xploretv/` | The Kodi add-on (plugin + service + settings). |
| `repository.gyenchev/` | Kodi repository add-on published on GitHub Pages; can host multiple add-ons. |
| `docs/a1-xploretv-api.en.md` | A1 REST/GraphQL API reference. |
| `docs/development.en.md` | This file. |
| `tools/generate.py` | Generate M3U/EPG outside Kodi. |
| `tools/regroup.py` | Recompute channel groups from an existing EPG. |
| `tools/package.py` | Build an installable add-on zip. |
| `tools/repo.py` | Build the Kodi repository tree for GitHub Pages. |
| `tools/i18n.py` | Check the translations against the strings the code uses. |
| `tests/` | Standard-library unit tests for operator config and EPG output. |
| `requirements.txt` | Python dependencies for development tools. |
| `.env.example` | Development environment template. |
| `dist/` | Generated release archives (git-ignored). |

## Setup

```bash
cp .env.example .env
# edit .env with your A1 credentials; never commit .env
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
```

The add-on itself reads credentials from Kodi settings. `.env` is only used by
the tools in `tools/`.

By default the tools keep their own state in `.dev_state/` in the repository
root. To reuse the device registration and session of a real Kodi installation,
set `A1_DEV_PROFILE` to that add-on profile:

```bash
export A1_DEV_PROFILE="$HOME/Library/Application Support/Kodi/userdata/addon_data/plugin.video.a1xploretv"
```

Reusing the profile avoids registering another device and hitting A1's device
limit.

## Configuration

All add-on settings can be overridden with environment variables when running
the development tools. See `.env.example` for the full list. The most useful
ones are:

| Variable | Default | Purpose |
|---|---|---|
| `A1_OPERATOR` | `bg` | A1 operator: `bg`, `bg-tv`, `rs`, `hr`, `hr-tv`, `si`, `mk`, `at`. |
| `A1_USERNAME` / `A1_PASSWORD` | empty | A1 Xplore TV GO / Xplore TV account for the selected operator, or A1 Xplore TV Smart TV account for `bg-tv` / `hr-tv`. |
| `A1_DEV_PROFILE` | `.dev_state/` | Reuse a Kodi add-on profile. |
| `A1_CHANNEL_FILTER` | empty | Comma-separated A1 channel IDs. |
| `A1_EPG_PAST_DAYS` / `A1_EPG_FUTURE_DAYS` | `7` / `2` | EPG window. |
| `A1_INCLUDE_RADIO` | `false` | Include radio channels. |
| `A1_INCLUDE_UNSUBSCRIBED` | `false` | Include unsubscribed channels. |
| `A1_ALLOW_ADULT` | `false` | Include adult-rated content. |
| `A1_GROUP_BY_GENRE` | `true` | Group channels by EPG content. |
| `A1_GROUP_BROAD` | `true` | Use broad groups. |
| `A1_GROUP_MIN_SHARE` | `35` | Dominant-airtime threshold. |
| `A1_REQUEST_DELAY_MS` | `100` | Delay between EPG requests. |
| `A1_CATCHUP_TRIM_PREROLL` | `true` | Start catch-up at programme start. |
| `A1_LOGO_WHITE` | `true` | Request white channel logos; `false` uses A1's black ones. |

Only **A1 Xplore TV GO** in Bulgaria and **Xplore TV** in Serbia are currently
tested. Other operators are based on reverse engineering and have not been verified with
live accounts.

## Localization

Add-on strings live in `plugin.video.a1xploretv/resources/language/`:
`resource.language.en_gb` is the base and the fallback, `resource.language.bg_bg`
is the Bulgarian translation and `resource.language.sr_rs` is the Serbian
translation. Kodi picks the language from its UI language, so Bulgarian Kodi
shows Bulgarian menus and settings, Serbian Kodi shows Serbian, and any other
language shows English.

Code reads strings with `localized(<id>)` from `lib/i18n.py`. Outside Kodi (the
tools in `tools/`) the same function returns the English text.

| Range | Content |
|---|---|
| `30000–30099` | Settings (`resources/settings.xml`). |
| `30100–30199` | Menu and dialogs. |
| `30200–30299` | PVR channel groups. |
| `30300–30399` | Errors shown in a dialog. |

`python3 tools/i18n.py` verifies that every used id exists in all language files;
CI runs the same check. To add a language, copy `resource.language.en_gb` to
`resource.language.<lang>` and translate the `msgstr` values.

## Tools

### `tools/generate.py`

Generates `playlist.m3u` and `epg.xml` without Kodi, using the same generator
as the add-on.

```bash
python3 tools/generate.py
python3 tools/generate.py --channels 231 --past-days 0 --future-days 0
```

Useful flags:

- `--channels` — comma-separated A1 channel IDs.
- `--past-days` / `--future-days` — override the EPG window.
- `--refresh-hours` — only used to record the refresh interval.

### `tools/regroup.py`

Recomputes `group-title` values in an existing M3U from an existing XMLTV file.
It does not call A1.

```bash
python3 tools/regroup.py
python3 tools/regroup.py --m3u /path/to/playlist.m3u --epg /path/to/epg.xml
```

Useful flags:

- `--raw` — use raw A1 genres instead of broad groups.
- `--min-share` — minimum dominant airtime share.
- `--fallback-group` — group used when no group can be chosen.
- `--operator` — A1 operator whose channel group overrides apply (`bg` has the known overrides; other operators use generic grouping).

### `tools/package.py`

Builds the installable zip. The add-on ID and version are read from
`plugin.video.a1xploretv/addon.xml`; development leftovers (`__pycache__`,
`.pyc`, `.DS_Store`, nested zips and logs) are excluded automatically.

```bash
python3 tools/package.py
# built  dist/plugin.video.a1xploretv-0.1.0.zip
# files  ...
# size   ...
# sha256 ...
```

The zip contains `plugin.video.a1xploretv/` at its root, which is the layout
Kodi expects for **Install from zip file**.

### `tools/repo.py`

Builds the Kodi repository that is served from
`https://gyenchev.github.io/repo/`: `addons.xml`, `addons.xml.md5`, the
versioned add-on zips and a landing page. It serves the last five `v*` releases
so Kodi's **Versions** dialog can install older builds. The tag at HEAD is built
from the working tree, older releases are exported from their tags; an untagged
HEAD keeps serving the latest release instead of the possibly stale `addon.xml`
version. The repository add-on has its own version in
`repository.gyenchev/addon.xml`.

```bash
python3 tools/repo.py
# site      .../build/pages
# plugin    plugin.video.a1xploretv 0.1.2 (74 files)
# versions  0.1.2, 0.1.1, 0.1.0
# repo      repository.gyenchev 1.0.0 (3 files)
```

`build/pages` is the site tree. The **Kodi repository** workflow publishes it
to the `gyenchev.github.io` user site over an SSH deploy key stored as the
`USER_SITE_DEPLOY_KEY` secret, so users install from
`https://gyenchev.github.io/repo/`. Override the version or output directory
with `--version` and `--output-dir`.

Kodi rechecks a repository index every 24 hours by default. GitHub Pages cannot
send the `X-Kodi-Recheck-After` header that shortens this, so a new release is
picked up at the client's next scheduled check, or immediately with **Check for
updates** in the add-on manager.

### `tools/release.py`

Builds the same zip, generates release notes from every commit since the
previous tag, then tags the current commit and creates the GitHub release with
the zip attached. The version is the next patch/minor/major after the latest
`v*` tag; before the first tag it falls back to the version in `addon.xml`. The
manifest inside the zip is patched to the release version, and `main` is never
modified.

```bash
python3 tools/release.py --dry-run   # build and print notes, publish nothing
GITHUB_TOKEN=... python3 tools/release.py [--bump patch|minor|major] \
    [--draft] [--prerelease] [--overwrite]
```

`GITHUB_TOKEN` needs `contents: write` on the repository. Publishing refuses to
replace an existing tag or release unless `--overwrite` is given. The workflow
in `.github/workflows/release.yml` calls this script.

## Validation

Before committing:

```bash
python3 -m py_compile plugin.video.a1xploretv/default.py \
    plugin.video.a1xploretv/service.py \
    plugin.video.a1xploretv/lib/*.py \
    tools/*.py
python3 -m unittest discover -s tests -v
python3 - <<'PY'
import xml.etree.ElementTree as ET
ET.parse("plugin.video.a1xploretv/resources/settings.xml")
ET.parse("plugin.video.a1xploretv/addon.xml")
ET.parse("repository.gyenchev/addon.xml")
print("XML OK")
PY
```

Before a release, also:

1. Generate with a single channel and check the M3U/EPG output.
2. Build the zip and inspect its contents:

   ```bash
   unzip -l dist/plugin.video.a1xploretv-<version>.zip
   ```

   The first entry must be `plugin.video.a1xploretv/` and no cache files may be
   present.
3. Install the zip on a clean Kodi profile when possible.

## Release checklist

Releases are built and published by the **Release add-on** workflow in GitHub
Actions, using the repository's built-in `GITHUB_TOKEN`. `main` requires a pull
request and only allows squash merges, so changes land first; the release
workflow only tags the resulting commit.

1. Merge the changes into `main` with a squashed pull request.
2. Open **Actions → Release add-on → Run workflow**.
   - `bump` selects `patch` (default), `minor` or `major`, relative to the
     latest `v*` tag.
   - `dry_run` builds the zip and prints the release notes without tagging.
   - `draft`, `prerelease` and `overwrite` are optional.
3. The workflow tags the current `main` commit, creates the `vX.Y.Z` release,
   lists every commit since the previous tag, and uploads the zip. No commit is
   pushed to `main`, so no pull is needed afterwards. The same run then builds
   the Kodi repository and publishes it to
   `https://gyenchev.github.io/repo/`.
4. If `HEAD` already has a tag, the workflow prints "nothing to release" and
   exits successfully. Run **Actions → Kodi repository → Run workflow** to
   rebuild the Pages site from the latest tag.

The first release uses the version in `addon.xml` (currently `0.1.0`). After
that, the latest tag is the source of truth; `addon.xml` is only the fallback
for a fresh repository. The zip's manifest is patched to the release version
during the build.

The same steps work locally:

```bash
python3 tools/release.py --dry-run
GITHUB_TOKEN=... python3 tools/release.py
```

To redo a release, run the workflow with `overwrite=true`. It reuses the tag at
`HEAD` and replaces its release and asset.

## Notes

- Keep A1 traffic low. The generator fetches the channel list once and the
  guide once per channel per EPG window; it does not poll per programme.
- Do not add VOD, recordings, reminders or other A1 features to this add-on.
  Its scope is live TV, catch-up and EPG.
- Generated files (`playlist.m3u`, `epg.xml`, `state*.json`) and `.env` are
  git-ignored. Never commit credentials, session tokens, device state or
  release archives.
- Device registration is effectively permanent. Reuse
  `A1_DEV_PROFILE` instead of creating new devices during testing.
