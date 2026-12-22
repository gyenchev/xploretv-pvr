> [Български](README.md) · [English](README.en.md) · [Srpski](README.sr.md)

# A1 Xplore TV for Kodi PVR

> **Not an official A1 add-on.** This is an unofficial project, developed with
> AI assistance. All content, channel and programme rights remain with A1
> Bulgaria. The add-on does not provide or redistribute content; you need your
> own A1 Xplore TV subscription for the operator you select.

Unofficial Kodi add-on that turns an **A1 Xplore TV GO / Xplore TV**
subscription (Bulgaria, Serbia, Croatia, Slovenia, North Macedonia or Austria)
or an **A1 Xplore TV Smart TV** subscription (Bulgaria or Croatia) into a
normal PVR source through **PVR IPTV Simple Client**.

I created this add-on for my personal use. It is published as-is, without
support or warranty, in case it is useful to others.

The add-on:

- logs in to the A1 Xplore TV API with a dedicated device registration;
- generates `playlist.m3u` and `epg.xml` in its Kodi profile;
- resolves live and catch-up playback through `plugin://` URLs, keeping
  Widevine DASH playback inside Kodi's `inputstream.adaptive`;
- writes the IPTV Simple Client instance settings;
- refreshes playlist and EPG from a background service.

Scope: **live TV, catch-up/timeshift and EPG only**. There is no VOD, cloud
recording, reminders or favourites support.

## Install

### From the Kodi repository

The easiest way is to add the repository as a source in File manager:

1. In Kodi: **Settings → File manager → Add source**.
2. Enter `https://gyenchev.github.io/repo/` and name it `Gyenchev`.
3. Open **Add-ons → Install from zip file → Gyenchev →
   `repository.gyenchev.zip`**.
4. Open **Add-ons → Install from repository → Gyenchev Repository →
   Video add-ons** and install **A1 Xplore TV PVR**. Updates arrive through this
   repository, which keeps the last five releases so **Versions** in the add-on
   information dialog can install older ones.

You can also download [`repository.gyenchev.zip`](https://gyenchev.github.io/repo/repository.gyenchev.zip)
and install it with **Add-ons → Install from zip file**.

After installing the add-on:

1. Open the add-on settings and enter your A1 username and password.
2. Run the add-on and choose **Generate playlist & EPG now**.
3. Choose **Configure IPTV Simple Client**. It creates a dedicated
   `A1 Xplore TV` instance, enables PVR IPTV Simple Client and reloads it.
4. Restart Kodi only if the channels or the guide do not appear.

### From the release zip

1. Download `plugin.video.a1xploretv-<version>.zip` from the
   [releases page](https://github.com/gyenchev/xploretv-pvr/releases), or
   build it locally with `python3 tools/package.py`.
2. In Kodi: **Add-ons → Install from zip file**.
3. Open the add-on settings and enter your A1 username and password.
4. Run the add-on and choose **Generate playlist & EPG now**.
5. Choose **Configure IPTV Simple Client**. It creates a dedicated
   `A1 Xplore TV` instance, enables PVR IPTV Simple Client and reloads it.
6. Restart Kodi only if the channels or the guide do not appear.

See the [add-on user guide](plugin.video.a1xploretv/README.en.md) for every setting.

## Documentation

| Document | Contents |
|---|---|
| [Add-on user guide](plugin.video.a1xploretv/README.en.md) | Installation, every setting, playback behaviour, troubleshooting and limitations. |
| [A1 API reference](docs/a1-xploretv-api.en.md) | Reverse-engineered REST/GraphQL endpoints, authentication, queries and playback sessions. |
| [Development and releases](docs/development.en.md) | Local setup, tools, validation, packaging and release checklist. |
| [Documentation index](docs/README.en.md) | Short index of all documents. |

## Repository layout

| Path | Purpose |
|---|---|
| `plugin.video.a1xploretv/` | The Kodi add-on (plugin, service, settings, user guide). |
| `repository.gyenchev/` | Kodi repository add-on that can host multiple add-ons. |
| `docs/` | API reference, development guide and documentation index. |
| `tools/` | Development scripts: generate, regroup, package, repository. |
| `requirements.txt` | Python dependencies for the development tools. |
| `.env.example` | Template for local development credentials. |
| `dist/` | Generated release archives (git-ignored). |

## Requirements

- Kodi 21 (Omega), matching your platform;
- `pvr.iptvsimple` for your platform;
- `inputstream.adaptive` for your platform;
- `script.module.inputstreamhelper` for Widevine CDM installation;
- Python `requests` for the add-on and development tools;
- a valid A1 Xplore TV GO / Xplore TV account for your operator, or an
  A1 Xplore TV Smart TV account for the `bg-tv` / `hr-tv` operators.

Supported operators are selected in the add-on settings: `bg` / `bg-tv`
(Bulgaria), `rs` (Serbia), `hr` / `hr-tv` (Croatia), `si` (Slovenia), `mk`
(North Macedonia), `at` (Austria). The `-tv` variants use the Smart TV service.

Only **A1 Xplore TV GO** in Bulgaria and **Xplore TV** in Serbia are currently
tested. Other operators are based on reverse engineering and have not been
verified with live accounts.

The add-on registers one A1 device on first run and reuses it afterwards. A1
limits the number of devices per household, so do not delete the device unless
you intend to re-register.

## Development

```bash
cp .env.example .env
# edit .env with your A1 credentials (never commit .env)
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
```

Common commands:

```bash
python3 tools/generate.py                 # generate M3U/EPG outside Kodi
python3 tools/regroup.py                  # rebuild groups from an existing EPG
python3 tools/package.py                  # build dist/plugin.video.a1xploretv-<version>.zip
```

The add-on itself reads credentials from Kodi settings, not from `.env`.
`.env` is only used by the development tools. See
[`docs/development.en.md`](docs/development.en.md) for the full workflow.

## Security

`.env`, operator state files (`state*.json`), generated playlists and release
archives are git-ignored. Do not commit credentials,
session tokens or device state.

## Contributors

- [@pedja19213962](https://github.com/pedja19213962) — Serbian A1 Xplore TV
  support and Serbian translation.

## License

Licensed under the **GNU General Public License v3.0 or later**. See
[LICENSE](LICENSE).

A1 Xplore TV content, logos and trademarks remain the property of A1.
