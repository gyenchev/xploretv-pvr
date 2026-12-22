> [Български](README.md) · [English](README.en.md) · [Srpski](README.sr.md)

# A1 Xplore TV PVR for Kodi

Unofficial Kodi add-on that turns an **A1 Xplore TV GO / Xplore TV**
subscription (Bulgaria, Serbia, Croatia, Slovenia, North Macedonia or Austria)
or an **A1 Xplore TV Smart TV** subscription (Bulgaria or Croatia) into a
normal Kodi PVR source. The `bg-tv` and `hr-tv` operators use the Smart TV
service; the other operators use the GO/mobile service.

Only **A1 Xplore TV GO** in Bulgaria and **Xplore TV** in Serbia are currently
tested. Other operators are based on reverse engineering and have not been
verified with live accounts.

It does **not** replace Kodi's player and it does **not** re-encode anything. It
logs in to A1, generates an M3U playlist and an XMLTV guide, lets **PVR IPTV
Simple Client** import them, and resolves each live or catch-up stream through
Kodi's `inputstream.adaptive` with Widevine DRM.

> This is not an official A1 add-on. It is developed with AI assistance. All
> content rights remain with A1.

## Contents

1. [What it does](#what-it-does)
2. [How it works](#how-it-works)
3. [Requirements](#requirements)
4. [Installation](#installation)
5. [First run and device registration](#first-run-and-device-registration)
6. [The add-on menu](#the-add-on-menu)
7. [Settings reference](#settings-reference)
8. [Generated files](#generated-files)
9. [Playlist and EPG format](#playlist-and-epg-format)
10. [Channel grouping](#channel-grouping)
11. [Playback behaviour](#playback-behaviour)
12. [IPTV Simple Client configuration](#iptv-simple-client-configuration)
13. [Background service](#background-service)
14. [Logs and troubleshooting](#logs-and-troubleshooting)
15. [Known limitations](#known-limitations)
16. [Development](#development)

## What it does

- Logs in with an A1 username and password.
- Registers (once) a dedicated device in the A1 household.
- Downloads the channel list, channel logos and up to 7 days of EPG.
- Writes a local `playlist.m3u` and `epg.xml`.
- Configures PVR IPTV Simple Client to read those files.
- Provides live TV, channel logos, channel numbers and PVR channel groups.
- Provides EPG catch-up for past programmes (about 7 days).
- Keeps the A1 playback session alive while Kodi is playing.
- Refreshes playlist and EPG in the background.

It deliberately does **not** implement VOD, cloud recordings, reminders,
favourites, continue-watching or any other A1 feature. It is a TV/PVR bridge.

## How it works

```
A1 Xplore TV API
      │  login, channel list, EPG, playback session
      ▼
plugin.video.a1xploretv
      │  writes
      ├──────────────► playlist.m3u ──────┐
      ├──────────────► epg.xml ───────────┤
      │                                   ▼
      │                        PVR IPTV Simple Client
      │                                   │
      │                                   ▼
      │                              Kodi PVR / Guide
      │
      └── plugin://plugin.video.a1xploretv/play?...
                │
                ▼
        inputstream.adaptive + Widevine
                │
                ▼
           A1 DASH stream
```

- Every channel in the M3U points at a `plugin://` URL, not at a raw A1 stream.
- When Kodi starts a channel or a catch-up programme, the add-on asks A1 for a
  fresh playback session and returns the DASH manifest URL to Kodi.
- `inputstream.adaptive` parses the manifest, obtains the Widevine licence and
  plays the stream.
- Catch-up works because every EPG programme carries a `catchup-id`; IPTV
  Simple substitutes it into the `catchup-source` template.

This design keeps A1 credentials and session tokens inside the add-on and keeps
the PVR database free of expiring stream URLs.

## Requirements

| Component | Notes |
|---|---|
| Kodi 21 (Omega) | Developed and tested on Kodi 21.3, macOS arm64 |
| `pvr.iptvsimple` | Must match the Kodi version and CPU architecture |
| `inputstream.adaptive` | Must match the Kodi version and CPU architecture |
| `script.module.inputstreamhelper` | Used for Widevine when no local CDM is found |
| `script.module.requests` | Used by the add-on |
| Widevine CDM | Installed by inputstreamhelper, or copied manually |
| A1 Xplore TV account | A1 Xplore TV GO / Xplore TV account for your operator, or A1 Xplore TV Smart TV account for `bg-tv` / `hr-tv`. |

A1 streams are Widevine-protected DASH. Without a working Widevine CDM the
channels and EPG will appear in Kodi, but playback will fail.

## Installation

The easiest route is to add the repository as a source in File manager:

1. In Kodi: **Settings → File manager → Add source**.
2. Enter `https://gyenchev.github.io/repo/` and name it `Gyenchev`.
3. Open **Add-ons → Install from zip file → Gyenchev →
   `repository.gyenchev.zip`**.
4. Open **Add-ons → Install from repository → Gyenchev Repository →
   Video add-ons** and install **A1 Xplore TV PVR**.

You can also download [`repository.gyenchev.zip`](https://gyenchev.github.io/repo/repository.gyenchev.zip)
and install it with **Add-ons → Install from zip file**.

After installing the add-on:

1. Open the add-on settings and enter the A1 username and password.
2. Make sure **PVR IPTV Simple Client** is installed
   (**Add-ons → Install from repository → PVR clients**).
3. Run the add-on and choose **Generate playlist & EPG now**.
4. Choose **Configure IPTV Simple Client**. The add-on creates a dedicated
   `A1 Xplore TV` instance, enables PVR IPTV Simple Client and reloads it.
5. Restart Kodi only if the channels or the guide do not appear.

To install from a release zip instead, build the archive with
`python3 tools/package.py` (or zip the `plugin.video.a1xploretv` folder
manually; the zip must contain that folder at its root) and use **Add-ons →
Install from zip file**.

The add-on registers one device on first use. The same device is reused on
later runs.

## First run and device registration

On the first successful login the add-on:

1. asks A1 to create a device with the configured `device_name`;
2. if `device_name` is empty, uses `KodiPVR (<hostname>)`, falling back to
   `KodiPVR (<IP address>)` when no hostname is available;
3. stores the returned device ID in the active operator's state file
   (`state*.json`, for example `state.json` for `bg` or `state-bg-tv.json` for
   `bg-tv`);
4. logs in with that device ID.

`device_type` is sent only during registration. It defaults to `LINUX` and does
not need to be changed. For the Smart TV operators `bg-tv` and `hr-tv`, an
empty value or `LINUX` uses `SMART_TV_ANDROID_TV`. Changing `device_name` or
`device_type` later has no effect on the already-registered device.

A1 limits the number of devices per household. Do not
delete the Kodi device in A1 unless you intend to register a new one. If the
device is removed, Kodi will register a new device on the next run and may hit
the device limit.

The **Show account / device status** menu shows the current device, user,
profile, channel list, session expiry, last generation time and generated file
paths. Useful values:

- `Device` — the A1 device ID used by this add-on.
- `User` / `Profile` — the A1 household and profile.
- `Channel list` — the A1 channel list ID.
- `Session expires` — when the current A1 session token expires.
- `Last generated` — last successful M3U/EPG refresh.
- `Channels` / `Programmes` — counts from the last generation.

## The add-on menu

| Menu item | What it does |
|---|---|
| **Generate playlist & EPG now** | Logs in, fetches channels and EPG, writes `playlist.m3u` and `epg.xml`, and optionally configures IPTV Simple. Shows progress and a summary. |
| **Configure IPTV Simple Client** | Writes the IPTV Simple instance settings to point at the generated files. Does not download anything from A1. |
| **Show account / device status** | Shows device, user, profile, session, last generation and file paths. |
| **Recreate session** | Drops the cached session token, logs in again and re-registers the device if A1 no longer knows it. Use it after the session was invalidated or the device was removed in the A1 app. |
| **Open settings** | Opens the add-on settings dialog. |

Generation can take a while with the full lineup and 7 days of EPG. A progress
dialog is shown. Do not start playback while generating; the background service
also skips generation while the player is active.

## Settings reference

### Account

| Setting | Default | What it does |
|---|---|---|
| `operator` | `bg` | A1 operator: `bg` = Bulgaria GO, `bg-tv` = Bulgaria Smart TV, `rs` = Serbia, `hr` = Croatia GO, `hr-tv` = Croatia Smart TV, `si` = Slovenia, `mk` = North Macedonia, `at` = Austria. Each operator keeps its own device registration and session state. |
| `username` | empty | A1 account e-mail for the selected operator. Used for login. |
| `password` | empty | A1 account password. Stored by Kodi in the add-on settings. |
| `device_name` | empty | Name shown for this device in A1 device management. Empty uses `KodiPVR (<hostname>)`, or `KodiPVR (<IP address>)` when no hostname is available. Only used when a new device is registered. |
| `device_type` | `LINUX` | Device type sent during registration. Only used once. Leave it as `LINUX` unless you know that another type is required. For `bg-tv` / `hr-tv`, empty or `LINUX` uses `SMART_TV_ANDROID_TV`. |

### Expert

Enable **Show expert settings** to choose the user-agent presets. By default the add-on uses the app user agent for the selected subscription type: `android_phone` with a `Zappware-User-Agent` header for GO/mobile operators, and `SMART_TV_ANDROID_TV/9` for Smart TV operators.

| Setting | Default | What it does |
|---|---|---|
| `expert_mode` | off | Shows the expert settings. |
| `user_agent_go` | `android_phone` | User-agent preset for GO/mobile operators: `android_phone`, `android_tablet` or `kodi`. |
| `user_agent_tv` | `SMART_TV_ANDROID_TV/9` | User-agent preset for Smart TV operators: `SMART_TV_ANDROID_TV/9` or `kodi`. |

### Channels

| Setting | Default | What it does |
|---|---|---|
| `include_unsubscribed` | off | Include channels that A1 marks as not subscribed / unsupported. Off by default. Enabling it may add channels that cannot be played and increases EPG traffic. |
| `include_radio` | off | Include A1 radio channels when A1 returns any. Off by default. |
| `allow_adult` | off | Include adult-rated channels and programmes. Off by default. When off, channels with `parentalRating.adult` and programmes with an adult rating are filtered out. |
| `logo_white` | on | Request white channel logos, which are visible on Kodi's dark skins. Off requests A1's black logos, which suit light skins. |
| `group_by_genre` | on | Put channels into PVR groups based on their EPG content. Off means every channel uses `group_title`. |
| `group_broad` | on | Collapse A1's many fine-grained genres into broad groups: Общи, Новини, Спорт, Филми, Детски, Музика, Документални, Забавление. Off uses the raw A1 genre names. Only shown when grouping is on. |
| `group_min_share` | `35` | In broad mode, the minimum percentage of a channel's past-week airtime that the leading group must have. Below it the channel goes to `Общи`. Range 0–100. Only shown when grouping is on. |
| `group_title` | `A1 Xplore TV` | Fallback PVR group name when grouping is disabled or no group can be chosen. |
| `channel_filter` | empty | Comma-separated A1 channel IDs to include, for example `231,154,165`. Empty means all allowed channels. Useful for testing and for keeping the add-on to one channel while debugging. |

### Guide & catch-up

| Setting | Default | What it does |
|---|---|---|
| `auto_generate` | on | Allow the background service to regenerate playlist and EPG automatically. If off, only the menu item generates files. |
| `refresh_hours` | `12` | Minimum hours between automatic refreshes. The service checks every 30 seconds but only regenerates when this interval has passed. Only shown when automatic generation is on. |
| `epg_past_days` | `7` | How many days of past EPG to request and write. This is the main catch-up window. Maximum 7. |
| `epg_future_days` | `2` | How many days of future EPG to request and write. Maximum 2. |
| `catchup_days` | `7` | Catch-up window advertised in the M3U and written to IPTV Simple. Should not exceed `epg_past_days`. Live rewind itself is limited to A1's 1-hour stream buffer. |
| `request_delay_ms` | `100` | Delay in milliseconds between per-channel EPG requests. Raise it if A1 starts throttling; lower it to generate faster. The add-on already fetches one request per channel per EPG window, not one per programme. |

### Playback

| Setting | Default | What it does |
|---|---|---|
| `max_bandwidth` | `0` | Maximum video bitrate in bit/s passed to `inputstream.adaptive`. `0` means automatic. Example: `5000000` caps playback at about 5 Mbit/s. |
| `stop_previous_session` | on | Before starting a new stream, stop the add-on's previous A1 playback session. A1 allows only one concurrent playback session, so this avoids `0x02000704` errors. |
| `heartbeat` | on | Send the A1 playback heartbeat while Kodi is playing. Off means the add-on only releases the session after playback stops; some accounts may end the stream earlier. |
| `catchup_trim_preroll` | on | Start catch-up playback at the programme start instead of at the beginning of A1's recording. On makes consecutive catch-up programmes join seamlessly. Off starts at A1's recording start, which is usually 5 minutes before the programme. |

### IPTV Simple Client

| Setting | Default | What it does |
|---|---|---|
| `auto_configure_iptvsimple` | on | Automatically create/update the dedicated `A1 Xplore TV` IPTV Simple instance after every generation. If off, use the **Configure IPTV Simple Client** menu item. |
| `m3u_path_display` | read-only | Path of the generated M3U file. |
| `epg_path_display` | read-only | Path of the generated XMLTV file. |

## Generated files

Everything is stored in the add-on profile:

| Platform | Directory |
|---|---|
| macOS | `~/Library/Application Support/Kodi/userdata/addon_data/plugin.video.a1xploretv/` |
| Linux | `~/.kodi/userdata/addon_data/plugin.video.a1xploretv/` |
| Windows | `%APPDATA%\Kodi\userdata\addon_data\plugin.video.a1xploretv\` |

| File | Purpose |
|---|---|
| `playlist.m3u` | Channel list, logos, channel numbers, groups and catch-up templates. |
| `epg.xml` | XMLTV guide with channel names, icons and programme metadata. |
| `state*.json` | One state file per operator (for example `state.json` for `bg`, `state-rs.json` for `rs`, `state-bg-tv.json` for `bg-tv`). Contains device ID, session token, A1 login cookies, profile/channel-list IDs, playback session and generation counters. Treat them as sensitive. |
| `generate.lock` | Prevents two generations from running at the same time. Stale locks older than one hour are removed automatically. |

The add-on creates its own IPTV Simple instance named `A1 Xplore TV`, usually
`userdata/addon_data/pvr.iptvsimple/instance-settings-<n>.xml`. Existing
instances are left untouched, so another provider's playlist keeps working. An
existing A1 instance file is backed up as `.a1.bak` before it is updated.

## Playlist and EPG format

The M3U is standard extended M3U:

- `tvg-id` is `a1-<A1 channel id>`, for example `a1-231`.
- `tvg-chno` is A1's default channel number.
- `tvg-name` and the display name are the A1 channel titles.
- `tvg-logo` is the A1 logo URL.
- `group-title` is the computed PVR group.
- `catchup="vod"`, `catchup-source` and `catchup-days` are written only for
  channels where A1 reports catch-up for at least one programme.
- Radio channels, when enabled, carry `radio="true"`.

The catch-up source template is:

```text
plugin://plugin.video.a1xploretv/play?event_id={catchup-id}
```

Every XMLTV programme that A1 marks as catch-up capable gets a `catchup-id`
attribute with the A1 event ID. IPTV Simple substitutes it into the template
when the user plays a past programme from the guide.

Channels where no programme is catch-up capable (for example DM Sat) get no
catch-up attributes in the M3U and no `catchup-id` in the XMLTV. IPTV Simple
then stops offering old programmes that A1 would refuse to play.

XMLTV times are written in UTC with an explicit `+0000` offset. Channel icons
come from A1. Programme entries include title, sub-title, description, genre,
icon, episode/season, year, rating, directors and actors when A1 provides them.

## Channel grouping

A1 does not expose a channel category. The add-on derives groups from the last
week of EPG airtime:

1. Map each programme genre to a broad bucket.
2. Sum programme **duration**, not the number of programmes. A 3-hour documentary
   block counts more than several short news bulletins.
3. Ignore advertising, teleshopping and sales-programme genres.
4. If the leading bucket has at least `group_min_share` percent of the channel's
   airtime, use it. Otherwise use `Общи` (General).
5. Apply a small override table for known general-interest, kids, music and
   motorsport channels whose content mix would otherwise be misleading.

Resulting groups:

`Общи`, `Новини`, `Спорт`, `Филми`, `Детски`, `Музика`, `Документални`,
`Забавление`.

Adult channels are excluded before grouping and do not create a group.

`tools/regroup.py` can rebuild `group-title` values from an existing `epg.xml`
without calling A1. It uses the same algorithm as the add-on.

## Playback behaviour

### Live TV

1. IPTV Simple calls
   `plugin://plugin.video.a1xploretv/play?channel_id=<id>`.
2. The add-on stops its previous A1 session if `stop_previous_session` is on.
3. It calls A1 `playChannel` and gets a Widevine DASH manifest URL.
4. Kodi plays it with `inputstream.adaptive`.
5. The background service sends the A1 heartbeat and releases the session when
   playback stops.

Live pause and rewind are limited by A1's DASH `timeShiftBufferDepth`, which is
`PT1H0S` (about 59 usable minutes). This is a server-side limit. No add-on or
Kodi setting can extend it. Use EPG catch-up for older programmes.

### Catch-up

1. IPTV Simple calls
   `plugin://plugin.video.a1xploretv/play?event_id=<A1 event id>`.
2. The add-on calls A1 `catchupEvent`.
3. A1 returns a static, seekable DASH recording for that single programme.
4. Kodi plays it with `inputstream.adaptive`; seeking inside the recording works.

A1 records each EPG event separately and pads the start by
`startOverTVBeforeTime` (normally 5 minutes). With `catchup_trim_preroll` on,
the add-on sets a Kodi resume point at the programme start, so:

- selecting a programme starts at the programme, not 5 minutes early;
- Kodi's **Play next programme automatically** can move from one catch-up
  programme to the next without replaying the previous programme's tail;
- the join is continuous to within one DASH segment (a fraction of a second).

A1 bounds the recording with `streamStart` and `streamEnd`; `streamEnd` is
normally the EPG event end. If a live programme overruns its EPG slot, the
overrun would be part of the next event's recording, not the selected
programme. A1 does not provide a single continuous channel timeline for
catch-up.

Kodi's **PVR & Live TV → Playback → Play next programme automatically** setting
controls whether Kodi starts the next EPG item when a catch-up recording ends.

### DRM and CDM

The add-on sets the Widevine licence URL on the ListItem:

- Kodi 21+: `inputstream.adaptive.drm_legacy`.
- Older Kodi: `inputstream.adaptive.license_type` / `license_key`.

On macOS, if `special://home/cdm/libwidevinecdm.dylib` exists, the add-on skips
the inputstreamhelper check. Otherwise it asks inputstreamhelper to check or
install the CDM. The tested setup uses the arm64 Widevine CDM from Chrome.

### Session handling

- A1 allows one concurrent playback session.
- Starting a new stream stops the add-on's own previous session.
- If A1 still reports `0x02000704` (`errHhConcSessLimit`), the add-on stops its
  recorded session and retries once.
- If another device is playing, stop it in the A1 app or wait for it to finish.
- Expired session tokens are refreshed automatically. Missing A1 devices trigger
  a new registration.

## IPTV Simple Client configuration

**Configure IPTV Simple Client** creates or updates the dedicated
`A1 Xplore TV` instance and writes:

- instance name `A1 Xplore TV`, enabled;
- M3U and EPG as local files (`m3uPathType=0`, `epgPathType=0`);
- M3U and EPG caching disabled;
- channel numbering from A1 (`startNum=1`, `numberByOrder=false`);
- logos read from the EPG where possible;
- catch-up enabled, with the configured `catchup_days`;
- catch-up only for finished programmes disabled;
- IPTV Simple timeshift disabled (Kodi's ffmpegdirect timeshift cannot play
  Widevine DASH; live seeking is handled by inputstream.adaptive);
- media/VOD disabled;
- EPG time shift `0` and time-shift override off.

It also configures catch-up (`catchupEnabled=true`, `catchupDays` from the
add-on setting, standard M3U `catchup-source` attributes) and deliberately
disables IPTV Simple's own timeshift. Live pause/rewind comes from
`inputstream.adaptive` and A1's one-hour DASH buffer; IPTV Simple timeshift uses
ffmpegdirect, which cannot play Widevine DASH.

The add-on enables PVR IPTV Simple Client and reloads it after writing the
instance. A full Kodi restart is normally not required. If channels do not
appear, restart Kodi once.

## Background service

`service.py` runs while Kodi runs.

- Every 30 seconds it checks whether a refresh is due.
- A refresh runs only when `auto_generate` is on, credentials are set, no video
  is playing and `refresh_hours` has passed since the last successful run.
- A lock file prevents overlapping generations.
- After generation it re-applies the IPTV Simple settings when
  `auto_configure_iptvsimple` is on.
- While playback is active it sends the A1 heartbeat at A1's requested interval.
- After playback stops it waits about 90 seconds (to allow stream switching),
  then releases the A1 session.
- If three consecutive heartbeats fail, it releases the session.
- When Kodi shuts down it stops the A1 playback session.

Generation and heartbeat calls are the only automatic A1 traffic. There is no
per-programme polling.

## Logs and troubleshooting

All add-on messages are prefixed with `[A1 PVR]` in `kodi.log`.

| Platform | Log file |
|---|---|
| macOS | `~/Library/Logs/kodi.log` |
| Linux | `~/.kodi/temp/kodi.log` |
| Windows | `%APPDATA%\Kodi\kodi.log` |

### No channels appear

- Check the username and password in the add-on settings.
- Run **Generate playlist & EPG now** and read the error dialog.
- Check `channel_filter`; an unknown ID filters everything out.
- Check `include_unsubscribed` if you expect unsubscribed channels.
- Check `allow_adult` if you expect adult channels.
- Make sure PVR IPTV Simple Client is installed. Auto-configure enables and
  reloads it, but an existing `A1 Xplore TV` instance may need a Kodi restart.
- If you also have another IPTV Simple instance, both will load. Disable the
  other instance if you do not want its channels.

### Channels appear but the guide is empty

- Run generation again.
- Check that `epg.xml` exists at the path shown in the status dialog.
- Run **Configure IPTV Simple Client** and restart Kodi.
- Check the IPTV Simple log lines in `kodi.log` for
  `LoadEpgEntries` / `LoadChannelEpgs`.
- Very large guides take a few seconds to import.

### Playback fails or shows a black screen

- Check that `inputstream.adaptive` is installed and matches your Kodi version
  and CPU architecture.
- Check the Widevine CDM. On macOS the expected path is
  `~/Library/Application Support/Kodi/cdm/libwidevinecdm.dylib`.
- Try `inputstreamhelper`'s own **Check inputstream** / **Install Widevine**
  actions.
- Look for `[A1 PVR] playback failed` and `inputstream.adaptive` errors in the
  log.

### `0x02000704` / concurrent session limit

Another A1 stream is already active. Stop playback in the A1 app or on the other
device. The add-on stops its own previous session and retries once, but it
cannot stop an unrelated device's session.

### Device not found / registration errors

A1 may have removed the device, or the household may have reached its device
limit. Check the device list in the A1 app. The add-on registers a new device
automatically when A1 reports `errClDevNotFound` or `errHoushNotEnabled`.

### Live rewind stops after about an hour

That is A1's `timeShiftBufferDepth="PT1H0S"`, not a Kodi bug. Use catch-up from
the EPG for older content.

### Catch-up is not offered for a programme

A1 marks catch-up per programme with `catchupTV` / `restartTV` entitlements. If
A1 does not offer it, the add-on does not add a `catchup-id` and IPTV Simple
cannot start it. Catch-up is typically available for about 7 days.

If A1 reports no catch-up at all for a channel, the add-on also omits the
channel-level catch-up attributes. Regenerate the playlist and guide after
updating the add-on; channels such as DM Sat will then only offer live playback.

### A catch-up programme jumps to the next recording

Kodi has reached the end of A1's recording for that event. This is normal. Enable
`catchup_trim_preroll` to start each programme at its own start, and check
Kodi's **Play next programme automatically** setting if you do not want the next
EPG item to start.

### `Radio` setting does nothing

A1 may not return radio channels for every subscription. The setting is
implemented and only adds channels when A1 provides them.

## Known limitations

- Live rewind is limited to A1's one-hour time-shift buffer.
- Catch-up is limited to A1's catch-up window (about 7 days) and to
  programmes A1 marks as catch-up capable.
- Catch-up is per EPG event. There is no continuous multi-day channel timeline.
- A1 allows one concurrent playback session.
- The add-on does not implement VOD, recordings, reminders, favourites or
  continue-watching.
- The tested setup is Kodi 21.3 on macOS arm64. Other platforms need matching
  `pvr.iptvsimple`, `inputstream.adaptive` and Widevine builds.
- Device registration is effectively permanent. Changing `device_name` or
  `device_type` does not rename an existing device.

## Development

The add-on can be exercised outside Kodi:

```bash
cp .env.example .env
# edit .env with A1 credentials; never commit .env
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
```

Useful tools:

| Tool | Purpose |
|---|---|
| `tools/generate.py` | Generate M3U/EPG outside Kodi. |
| `tools/regroup.py` | Rebuild channel groups from an existing `epg.xml` without A1 calls. |
| `tools/package.py` | Build `dist/plugin.video.a1xploretv-<version>.zip` for installation. |
| `docs/a1-xploretv-api.md` | Reverse-engineered A1 REST/GraphQL API reference. |

The add-on itself reads credentials from Kodi settings. `.env` is only used by
the development tools. See [`docs/development.md`](../docs/development.md) for
the full setup, validation and release process.

### Repository layout

| Path | Purpose |
|---|---|
| `plugin.video.a1xploretv/default.py` | Plugin entry point, menu and playback resolution. |
| `plugin.video.a1xploretv/service.py` | Background refresh and playback heartbeat. |
| `plugin.video.a1xploretv/lib/a1.py` | A1 auth, device registration, GraphQL and playback client. |
| `plugin.video.a1xploretv/lib/generator.py` | M3U/XMLTV generation, filters and grouping. |
| `plugin.video.a1xploretv/lib/iptvsimple.py` | IPTV Simple instance settings. |
| `plugin.video.a1xploretv/lib/config.py` | Settings defaults and environment mapping. |
| `plugin.video.a1xploretv/lib/state.py` | Persistent device/session/playback state. |
| `plugin.video.a1xploretv/resources/queries/` | GraphQL queries. |
| `plugin.video.a1xploretv/resources/settings.xml` | Kodi settings UI. |
| `docs/a1-xploretv-api.md` | A1 API documentation. |
| `docs/development.md` | Development, validation and release guide. |
| `tools/` | Development and maintenance scripts. |

## Security and privacy

- Credentials are stored in Kodi's add-on settings.
- Operator state files (`state*.json`) contain a device ID, session token, A1 login cookies and playback session. Treat them as sensitive.
- The add-on talks only to A1 endpoints and does not send data elsewhere.
- Generated files contain channel names, programme metadata and stream URLs
  with short-lived tokens.
- `.env`, operator state files (`state*.json`) and generated playlists are
  git-ignored in this repository.
