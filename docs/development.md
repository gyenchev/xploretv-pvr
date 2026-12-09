# Development and releases

This repository contains the Kodi add-on plus the tools used to develop and
package it. User-facing documentation lives in
[`plugin.video.a1xploretv/README.md`](../plugin.video.a1xploretv/README.md).
The reverse-engineered A1 API reference is in
[`a1-xploretv-api.md`](a1-xploretv-api.md).

## Repository layout

| Path | Purpose |
|---|---|
| `plugin.video.a1xploretv/` | The Kodi add-on (plugin + service + settings). |
| `docs/a1-xploretv-api.md` | A1 REST/GraphQL API reference. |
| `docs/development.md` | This file. |
| `tools/generate.py` | Generate M3U/EPG outside Kodi. |
| `tools/regroup.py` | Recompute channel groups from an existing EPG. |
| `tools/package.py` | Build an installable add-on zip. |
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
| `A1_USERNAME` / `A1_PASSWORD` | empty | A1 account. |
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

### `tools/release.py`

Builds the same zip, generates release notes from every commit since the
previous version tag, then creates the tag, the GitHub release and the asset
upload through the GitHub API. The version comes from `addon.xml`. If that
version is already released, the script bumps it (`patch` by default), commits
the manifest change and pushes it before tagging.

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
python3 - <<'PY'
import xml.etree.ElementTree as ET
ET.parse("plugin.video.a1xploretv/resources/settings.xml")
ET.parse("plugin.video.a1xploretv/addon.xml")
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
Actions, using the repository's built-in `GITHUB_TOKEN`.

1. Push `main` and make sure the working tree is clean.
2. Open **Actions → Release add-on → Run workflow**.
   - `bump` selects `patch` (default), `minor` or `major`. It is used only when
     the version in `addon.xml` is already released.
   - `dry_run` builds the zip and prints the release notes without publishing.
   - `draft`, `prerelease` and `overwrite` are optional.
3. If the current version is unreleased it is used as-is. Otherwise the
   workflow bumps `addon.xml`, commits `Release X.Y.Z`, pushes it to `main`,
   then creates the `vX.Y.Z` tag and release. Every commit since the previous
   tag is listed in the release notes, and the zip is uploaded as an asset.
4. Pull `main` afterwards to get the version-bump commit.

The same steps work locally:

```bash
python3 tools/release.py --dry-run
GITHUB_TOKEN=... python3 tools/release.py
```

To redo a release, run the workflow with `overwrite=true`. It does not bump the
version; it deletes the existing tag and release for the current `addon.xml`
version and recreates them.

## Notes

- Keep A1 traffic low. The generator fetches the channel list once and the
  guide once per channel per EPG window; it does not poll per programme.
- Do not add VOD, recordings, reminders or other A1 features to this add-on.
  Its scope is live TV, catch-up and EPG.
- Generated files (`playlist.m3u`, `epg.xml`, `state.json`) and `.env` are
  git-ignored. Never commit credentials, session tokens, device state or
  release archives.
- Device registration is effectively permanent. Reuse
  `A1_DEV_PROFILE` instead of creating new devices during testing.
