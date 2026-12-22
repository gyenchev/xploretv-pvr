> [Български](a1-xploretv-api.md) · [English](a1-xploretv-api.en.md) · [Srpski](a1-xploretv-api.sr.md)

# A1 Xplore TV API reference

Reverse-engineered from the A1 Xplore TV GO / Xplore TV service and verified by
live calls against the production service. This document describes the A1 service; the
implementation notes describe how the unofficial add-on in this repository uses
it.

## TL;DR

* **Auth** = two REST endpoints (`Login`, `CheckToken`) on port 8843, parameters in the query string.
  A device-bound login yields `user_id` + a `token`; the client-generated UUID is the device id.
* **Everything else** = one GraphQL endpoint on port 8443, authenticated by three headers:
  `SDSEVO_USER_ID`, `SDSEVO_DEVICE_ID`, `SDSEVO_SESSION_ID`.
* **Bootstrap** = `me.household.profiles.items[0].id` → `profileId`; `initialChannelList.id` →
  channel list id (`59-6`).
* **Playback** = a mutation (`playChannel` / `catchupEvent`) returns a short-lived DASH MPD URL plus a
  session id; Widevine license requests go to a proxy keyed by `base64(device_id)`.
* **Not implemented in this add-on:** VOD playback, recordings, reminders, favourites and PIN
  handling. The API operations for those features are documented for completeness only.

---

## 1. Hosts / endpoints

| Purpose | Method | URL |
|---|---|---|
| Login / token check (REST facade) | `POST` / `GET` | `https://web.a1xploretv.bg:8843/ext_dev_facade/auth/{Login,CheckToken}` |
| Content GraphQL | `POST` | `https://web.a1xploretv.bg:8443/sdsmiddleware/Mtel/graphql/4.0` |
| Playback heartbeat | `GET` | `https://web.a1xploretv.bg:8843/ext_dev_facade/assetMgmt/MediaSessionHB?...` |
| Widevine license proxy | `POST` | `https://wvps.a1xploretv.bg:8063/?deviceId=<base64(uuid)>` |

TLS is used on all hosts. The service is a Zappware "SDS Evolution" middleware (`sdsmiddleware-Mtel`,
server header `Comms-Server/1.0`).

> **Other operators:** the same API is used by the other A1 Xplore TV services with
> different hosts and middleware paths:
>
> | Operator | Auth / heartbeat host | GraphQL middleware path | Widevine proxy |
> |---|---|---|---|
> | `bg` | `web.a1xploretv.bg` | `Mtel` | `wvps.a1xploretv.bg:8063` |
> | `rs` | `web.xploretv.rs` | `A1_Serbia` | `wvps.a1xploretv.bg:8063` |
> | `hr` | `sdsottprod.a1.hr` | `Vipnet` | `vipottvmxdrmwv.vip.hr` |
> | `si` | `web.xploretv.si` | `A1_Slovenia` | `wvps.a1xploretv.bg:8063` |
> | `mk` | `xploretv.mk` | `A1_Macedonia` | `vipottvmxdrmwv.vip.hr` |
> | `at` | `sdsevowebott.xploretv.at` | `A1` | `widevine.xploretv.at:8063` |
>
> **A1 Xplore TV Smart TV (`bg-tv`, `hr-tv`):** the same auth and GraphQL API is
> used on the `stvweb` hosts: `stvweb.a1xploretv.bg` (path `Mtel`, Widevine
> `wvps.a1xploretv.bg:8063`) and `stvweb.a1xploretv.hr` (path `Vipnet`,
> Widevine `vipottvmxdrmwv.vip.hr`). Smart TV login adds `refr=true` for device
> login and `refr=false` for registration, registers with device type
> `SMART_TV_ANDROID_TV`, sends `Zappware-User-Agent: SMART_TV_ANDROID_TV/9`, and
> uses `restartEvent` for start-over playback in addition to `catchupEvent`.

> **Verification status:** only **A1 Xplore TV GO** in Bulgaria and **Xplore TV**
> in Serbia are currently tested. Other operators are based on reverse
> engineering and have not been verified with live accounts.

---

## 2. Identities & stored state

| Value | Where it comes from | Example / format |
|---|---|---|
| `username` / `password` | add-on settings (`.env` for development tools) | e-mail + password |
| `device_id` | **client generated UUID v4** | `00000000-0000-4000-8000-000000000000` |
| `user_id` | `Login` response | `1000001` (integer, but used as string) |
| `session_id` | `Login` response field `token` | opaque base64-ish string containing `\|` and `=` |
| `profile_id` | `getSetupSteps` → `me.household.profiles.items[0].id` | `100000` |
| `playback_session_id` | `playChannel` / `catchupEvent` playback info | `EXAMPLE_SESSION_ID` |

This add-on persists these in the active operator's state file (one
`state*.json` file per operator, e.g. `state.json` for `bg` and `state-rs.json`
for `rs`) in its Kodi profile directory:
`user_id`, `session_id`, `device_id`, `profile_id`, `channel_list_id`, `timeout`,
`playback_session_id`, `playback_kind`, `playback_start_offset` and `auth_cookies`.

`timeout` is stored as an **absolute Unix epoch second** at which the session should be refreshed
(`now + sessionTimeout` from `keepSessionAlive`).

The API-relevant settings are `username`, `password`, `device_name`, `device_type`,
`max_bandwidth` and `allow_adult`. See
[`plugin.video.a1xploretv/README.md`](../plugin.video.a1xploretv/README.en.md) for the
complete settings reference.

---

## 3. Authentication flow (REST facade)

### 3.1 Login

```
POST https://web.a1xploretv.bg:8843/ext_dev_facade/auth/Login?devId=<uuid>&user=<email>&pwd=<password>&rqT=true
Content-Type: application/json
(empty body)
```

**All parameters go in the query string, not the body.** The body is empty. `rqT=true` requests a
token. `devId` may be an empty string during device registration.

`Login` also sets an HTTP cookie:

```
Set-Cookie: webfw-1-auth=<token-like-value>; Path=/; Max-Age=1800
```

Success (`HTTP 200`):

```json
{
  "device_id": "00000000-0000-4000-8000-000000000000",
  "user_id": 1000001,
  "exp_period": 1800000,
  "token": "<opaque-token-with-base64-characters-and-pipes>"
}
```

`exp_period` is in milliseconds (1 800 000 = 30 min). The returned `token` is the
`SDSEVO_SESSION_ID` used for GraphQL.

Failure is also **HTTP 200** with a JSON error object:

```json
{
  "error_code": "errClDevNotFound",
  "category": "DeviceManagement",
  "message": "ClientDevice not found."
}
```

Known `error_code` values used by the add-on:

| `error_code` | Meaning / handling |
|---|---|
| `errClDevNotFound` | device UUID unknown → register the device |
| `errHoushNotEnabled` | household/device not enabled → register the device |
| `errExpiredSecToken` | token expired → login again |
| `errSecTokenCustom` | token invalid → login again |

### 3.2 Device registration

1. `Login?devId=<new-uuid>...` → `errClDevNotFound`.
2. `Login?devId=...` **with empty `devId`** → returns a *registration-mode* `token` + `user_id`
   (`device_id` is `""`).
3. Call GraphQL `createDevice` with the registration token.
4. If the response contains `reauthenticate: true` (as observed), call `logout`, then `Login` again
   with the real `devId=<uuid>` to obtain a device-bound token. If it is `false`, the add-on keeps
   the registration-mode token.

`createDevice` (GraphQL):

```graphql
mutation createDevice($input: CreateDeviceInput!) {
  createDevice(input: $input) { success reauthenticate }
}
```

Variables:

```json
{
  "input": {
    "clientGeneratedDeviceId": "00000000-0000-4000-8000-000000000000",
    "deviceType": "LINUX",
    "name": "KodiPVR (living-room-kodi)"
  }
}
```

`CreateDeviceInput` (schema): `clientGeneratedDeviceId: String!`, `deviceType: DeviceType!`,
`name: String!`, `languageId: ID` (optional).
`DeviceType` includes `LINUX`, `ANDROID_STB`, `ANDROID_PHONE`, `IOS_PHONE`, `MACOS`, `WINDOWS_PC`, …
`name` comes from the add-on's `device_name` setting; when it is empty the
add-on generates `KodiPVR (<hostname>)` or `KodiPVR (<IP address>)`.
`deviceType` comes from `device_type` (default `LINUX`).

Response:

```json
{ "data": { "createDevice": { "success": true, "reauthenticate": true,
  "__typename": "CreateDevicePayload" } } }
```

The device can later be deleted with `deleteDevice(input: {id})`; the payload is
`{ household { id maxNumberOfUnmanagedDevices } }`. Observed household limit:
`maxNumberOfUnmanagedDevices: 5`.

### 3.3 Token check

```
GET https://web.a1xploretv.bg:8843/ext_dev_facade/auth/CheckToken?devId=<uuid>&token=<urlencoded-token>&apply=true
Content-Type: application/json
```

The token **must be URL-encoded** (it contains `|`, `+`, `/`, `=`). The add-on uses
`urllib.parse.urlencode`, so this is handled automatically.

Success:

```json
{ "status": "OK" }
```

Failure returns the standard `{ "error_code", "category", "message" }` object.
The add-on calls this only when `now > timeout`; on the four error codes above it re-authenticates.

### 3.4 Session keep-alive

`keepSessionAlive` is a GraphQL mutation with no variables:

```graphql
mutation keepAlive { keepSessionAlive { sessionTimeout } }
```

```json
{ "data": { "keepSessionAlive": { "sessionTimeout": 810 } } }
```

`sessionTimeout` is in seconds. The add-on stores `now + sessionTimeout` and only calls
`keepSessionAlive` when that time has passed. `CheckToken` and `keepSessionAlive` are both used in
the same run: `CheckToken` first, then `keepSessionAlive` if the stored timeout has passed.

### 3.5 Logout

```graphql
mutation logout { logout }
```

```json
{ "data": { "logout": true } }
```

Note: in our test, an already issued token still worked briefly after `logout`; treat token
lifetime as server-controlled.

---

## 4. GraphQL envelope

```
POST https://web.a1xploretv.bg:8443/sdsmiddleware/Mtel/graphql/4.0
Content-Type: application/json
Accept: application/json
SDSEVO_USER_ID: <user_id>
SDSEVO_DEVICE_ID: <device UUID>
SDSEVO_SESSION_ID: <token>
```

Body:

```json
{ "query": "...graphql document...", "variables": { } }
```

The three `SDSEVO_*` headers are **mandatory**. Without them:

```
HTTP 401
{"data":null,"errors":[{"errorCode":"0x01000001",
  "message":"КОД: 0000 -> Неочаквана грешка.",
  "debugMessage":"No device id was supplied for authentication against the SDS Evolution backend."}]}
```

GraphQL/session errors normally come back with **HTTP 200** and an `errors` array:

```json
{
  "data": null,
  "errors": [{
    "errorCode": "0x02000000",
    "message": "КОД: 2000 -> Невалидна сесия. ИД на сесията не съществува на платформата.",
    "debugMessage": "The passed SDS Evo session token is not valid.",
    "debugStack": "..."
  }]
}
```

Validation errors (`0x01010002`) include `locations` and a `debugMessage` such as
`Validation error of type FieldUndefined: Field 'success' in type 'DeleteDevicePayload' is undefined`.
The add-on does not check HTTP status; it parses JSON and raises `errors[0].message`.

Responses use a relay-style shape: every node normally carries `__typename`, `id`, `expiry`
(`Cacheable` interface). Lists are connections with `edges { cursor node }`, `pageInfo`, `totalCount`.

All Date/DateTime values are ISO-8601 UTC strings (`2026-11-19T19:00:00Z`), except `expiry` which is
usually `YYYY-MM-DD`. This add-on writes XMLTV times in UTC; Kodi displays them
in the local timezone.

---

## 5. Operation reference

Every content operation below was executed successfully against production.

### 5.1 Bootstrap: profile / household

`resources/queries/getSetupSteps.graphql`

```graphql
query getSetupSteps {
  me {
    id
    household {
      id
      profiles { id items { id name kind protection pincode } }
      maxNumberOfUnmanagedDevices
    }
  }
}
```

Variables: none.

```json
{
  "data": { "me": {
    "id": "1000001",
    "household": {
      "id": "1417505",
      "profiles": { "id": "SDSMWTYPE-ProfileCatalog-1417505", "items": [
        { "id": "100000", "name": "Main", "kind": "FAMILY",
          "protection": "NONE", "pincode": "0000", "__typename": "Profile" }
      ]},
      "maxNumberOfUnmanagedDevices": 5
    }
  }}
}
```

The add-on simply takes the **first** profile (`items[0].id`) and uses it everywhere as `profileId`.

### 5.2 Initial channel list

`resources/queries/getInitialChannelLists.graphql`

```graphql
query getInitialChannelLists { initialChannelList { id expiry } }
```

```json
{ "data": { "initialChannelList": { "id": "59-6", "expiry": "2026-11-19T21:11:02Z" } } }
```

The add-on falls back to hard-coded `"59-6"`. This id is required by `channelList` and `liveTV`.

### 5.3 Live TV channel list

`liveTV.graphql` (not shipped)

Variables:

```json
{
  "channelListId": "59-6",
  "channelAfterCursor": null,
  "currentTime": "2026-11-19T19:11:21.000Z",
  "logoWidth": 76, "logoHeight": 28,
  "thumbnailHeight": 280,
  "backgroundHeight": 780, "backgroundWidth": 1920,
  "shortDescriptionMaxLength": 0
}
```

Key part of the document:

```graphql
query liveTV($channelListId: ID!, $currentTime: Date!, ...) {
  channelList(id: $channelListId) {
    name
    channels(after: $channelAfterCursor) {
      totalCount
      pageInfo { hasNextPage endCursor }
      edges {
        cursor
        node {
          id title
          userInfo { subscribed }
          logo(width: $logoWidth, height: $logoHeight) { url }
          currentEvent: eventsAt(time: $currentTime, previous: 0, following: 0) {
            itemCount
            items { ...nowPlayingEventFragment }
          }
        }
      }
    }
  }
}
```

`nowPlayingEventFragment` adds `title start end blackout startOverTVBeforeTime
startOverTVAfterTime`, `thumbnail {url}`, `parentalRating {title description rank adult}`,
`backgroundImage {url}`, `entitlements` and `metadata` (title/originalTitle/short/full description,
genre, seriesInfo, episodeInfo, actors, directors, ratings).

Trimmed real response:

```json
{
  "data": { "channelList": {
    "name": "…",
    "channels": {
      "pageInfo": { "hasNextPage": false, "endCursor": null },
      "edges": [{
        "cursor": "aW5kZXg6MA==",
        "node": {
          "id": "231",
          "title": "BNT1 HD",
          "userInfo": { "subscribed": true },
          "logo": { "url": "https://cdn.a1xploretv.bg/.../90x33_channel/....png" },
          "currentEvent": { "itemCount": 1, "items": [{
            "id": "27689290",
            "title": "България от край до край",
            "start": "2026-11-19T19:00:00Z", "end": "2026-11-19T20:00:00Z",
            "blackout": false,
            "startOverTVBeforeTime": 300, "startOverTVAfterTime": 0,
            "thumbnail": { "url": "https://cdn.a1xploretv.bg/.../c6e8..._thumb.jpg" },
            "parentalRating": { "title": "0+", "rank": 0, "adult": false },
            "eventEntitlements": {
              "pauseLiveTV": true, "restartTV": true, "catchupTV": true,
              "catchupTVAvailableUntil": "2026-11-26T17:55:00Z",
              "networkRecording": true,
              "networkRecordingPlannableUntil": "2026-11-26T19:00:00Z"
            },
            "eventMetadata": { "title": "...", "genre": {"title":"Социално предаване"}, "...": "..." }
          }]}
        }
      }]
    }
  }}
}
```

### 5.4 Full channel list (for the guide)

`resources/queries/channelList.graphql`

Variables: like `liveTV`, but `firstChannels: 1000`, `after: null`. The document requests
`logo` with `width/height/flavour` and `currentEvent` plus the same `nowPlayingEventFragment`.

Response shape is identical to `liveTV` (`data.channelList.channels.edges[].node`).

### 5.5 EPG for one channel

`resources/queries/channelGuide.graphql`

```json
{
  "channelId": "231",
  "channelLogoFlavour": "NORMAL",
  "channelLogoHeight": 41,
  "channelLogoWidth": 112,
  "startDate": "2026-11-19T19:11:33.655248Z",
  "thumbnailHeight": 280,
  "timeslotDurations": [86400],
  "shortDescriptionMaxLength": 0,
  "backgroundHeight": 780,
  "backgroundWidth": 1920
}
```

The query aliases `eventBlocks` as `events` and returns **a list of catalog blocks**:

```graphql
channel(id: $channelId) {
  title
  userInfo { subscribed }
  logo(width: $channelLogoWidth, height: $channelLogoHeight, flavour: $channelLogoFlavour) { url }
  events: eventBlocks(start: $startDate, blockDurations: $timeslotDurations) {
    itemCount
    items {
      id title start end
      parentalRating { rank adult }
      thumbnail(height: $thumbnailHeight) { url }
      backgroundImage(...) { url }
      eventEntitlements: entitlements { restartTV catchupTV catchupTVAvailableUntil }
      eventMetadata: metadata { ... }
    }
  }
}
```

`timeslotDurations: [86400]` means one 24-hour block. The returned block starts at
the next full EPG boundary (for example 20:00Z when asked at 19:11Z). This add-on
flattens all returned blocks in order and de-duplicates event IDs.

Trimmed response:

```json
{
  "data": { "channel": {
    "id": "231", "title": "BNT1 HD",
    "userInfo": { "subscribed": true },
    "events": [{
      "items": [{
        "id": "27689291",
        "title": "Шетланд",
        "start": "2026-11-19T20:00:00Z", "end": "2026-11-19T21:00:00Z",
        "parentalRating": { "rank": 0, "adult": false },
        "thumbnail": { "url": "https://cdn.a1xploretv.bg/.../a78e..._thumb.jpg" },
        "backgroundImage": { "url": "https://cdn.a1xploretv.bg/.../a78e..._backgd.jpg" },
        "eventEntitlements": {
          "restartTV": true, "catchupTV": true,
          "catchupTVAvailableUntil": "2026-11-26T18:55:00Z"
        },
        "eventMetadata": {
          "title": "Шетланд", "originalTitle": "Shetland",
          "country": "GB", "year": 2022,
          "genre": { "title": "Криминален" },
          "seriesInfo": { "title": "Шетланд" },
          "episodeInfo": { "number": 3, "season": 7 },
          "actors": ["..."], "directors": ["..."],
          "ratings": [{ "value": 80, "name": "media-press" }]
        }
      }]
    }]
  }}
}
```

For catch-up (past days), the add-on calls the same query with
`startDate = utcnow() - days` and increments `days` for the "<<" entry.

### 5.6 Start live playback

`resources/queries/playChannel.graphql`

```graphql
mutation playChannel($input: PlayChannelInput!) {
  playChannel(input: $input) {
    playbackInfo {
      sessionId url
      channel { id kind }
      heartbeat {
        ... on HttpHeartbeat { url interval includeAuthHeaders }
      }
    }
  }
}
```

Variables:

```json
{ "input": { "channelId": "231", "replaceSessionId": null } }
```

`PlayChannelInput`: `channelId: ID!`, `replaceSessionId: ID`, `streamingNetworkIpAddress: String`.

Real response:

```json
{
  "data": { "playChannel": { "playbackInfo": {
    "sessionId": "EXAMPLE_SESSION_ID",
    "url": "https://edg-http-ss12-1.a1xploretv.bg:443/session/<uuid>$h1.0$default/.../__op/drm-dash/__f/manifest.mpd?token=<token>",
    "channel": { "id": "231", "kind": "TV" },
    "heartbeat": {
      "url": "https://web.a1xploretv.bg:8843/ext_dev_facade/assetMgmt/MediaSessionHB?devId=<device>&uId=<user>&pId=<profile>&adId=59&sId=<session>",
      "interval": 240,
      "includeAuthHeaders": true
    }
  }}}
}
```

The full `PlaybackInfo` interface also exposes `deliveryKind`
(`DASH`/`HLS`/`MULTICAST`/`HTTP`/…), `playbackRestrictions {message}` and `rtspHeaders`;
this add-on does not request them. The heartbeat query includes `adId=59` (an opaque
backend identifier). The background service sends the heartbeat at the interval
returned by A1 while Kodi is playing.

The heartbeat endpoint authenticates with the cookies set by `Login` and
`playChannel` (`webfw-1-auth` and `BearerToken`), not with the `SDSEVO_*`
headers alone. The plugin stores those cookies in the active operator's state
file so the separate background service process can send the heartbeat.

### 5.7 Start catch-up / restart playback

`resources/queries/catchupEvent.graphql`

```graphql
mutation catchupEvent($input: CatchupEventInput!) {
  catchupEvent(input: $input) {
    playbackInfo {
      url streamStart streamEnd sessionId
      event { id startOverTVBeforeTime startOverTVAfterTime channel { id } }
      heartbeat { ... on HttpHeartbeat { url interval includeAuthHeaders } }
    }
  }
}
```

Variables:

```json
{ "input": { "eventId": "27680230", "replaceSessionId": null } }
```

`CatchupEventInput`: `eventId: ID!`, `replaceSessionId: ID`, `streamingNetworkIpAddress: String`.

Real response:

```json
{
  "data": { "catchupEvent": { "playbackInfo": {
    "sessionId": "EXAMPLE_SESSION_ID_2",
    "url": "https://edg-http-ss22-2.a1xploretv.bg:443/session/<uuid>.../__op/drm-dash/__f/manifest.mpd?token=<token>",
    "streamStart": "2026-11-18T22:45:00Z",
    "streamEnd": "2026-11-19T00:25:00Z",
    "event": {
      "id": "27680230",
      "startOverTVBeforeTime": 300,
      "startOverTVAfterTime": 0,
      "channel": { "id": "231" }
    },
    "heartbeat": {
      "url": "https://web.a1xploretv.bg:8843/ext_dev_facade/assetMgmt/MediaSessionHB?...&sId=EXAMPLE_SESSION_ID_2",
      "interval": 240, "includeAuthHeaders": true
    }
  }}}
}
```

`streamStart`/`streamEnd` delimit the actual available recording window. The add-on
uses `startOverTVBeforeTime` to trim the pre-roll and `streamStart`/`streamEnd` to
compute the total duration for the Kodi resume point. `startOverTVAfterTime` is
ignored.

### 5.8 Stop playback

`resources/queries/stopPlayback.graphql`

```graphql
mutation stopPlayback($input: StopPlaybackInput!) {
  stopPlayback(input: $input) { success }
}
```

```json
{ "input": { "sessionId": "EXAMPLE_SESSION_ID" } }
```

```json
{ "data": { "stopPlayback": { "success": true } } }
```

This add-on calls this (ignoring errors) before starting a new stream when
`stop_previous_session` is enabled, and when playback stops or Kodi exits, using the
`playback_session_id` stored in the active operator's state file.

### 5.9 My Library / favourites / continue watching

`myLibrary.graphql` (not shipped)

Top-level:

```graphql
query myLibrary($profileId: ID!, $onlyDisplayAdultContent: Boolean!, ...) {
  myLibrary(profileId: $profileId, onlyDisplayAdultContent: $onlyDisplayAdultContent) {
    folders(first: $firstFolders, after: $foldersAfterCursor) {
      totalCount
      pageInfo { hasNextPage hasPreviousPage startCursor endCursor }
      edges { cursor node {
        id title kind refreshAt
        firstItems: items(first: $firstItems, after: $itemsAfterCursor) {
          totalCount pageInfo {...} edges { cursor node { ...ContentItemFragment } }
        }
        lastItems: items(last: $lastItems, before: $itemsBeforeCursor) { ... }
      }}
    }
  }
  myLibraryHeader(profileId: $profileId, onlyDisplayAdultContent: $onlyDisplayAdultContent) {
    items(first: 1000, after: null) { edges { node { ... } } }
  }
  recordingQuota { allowed used kind }
}
```

Example variables:

```json
{
  "profileId": 100000,
  "firstFolders": 20, "foldersAfterCursor": null,
  "firstItems": 30, "itemsAfterCursor": null,
  "lastItems": 15, "itemsBeforeCursor": null,
  "onlyDisplayAdultContent": false,
  "thumbnailHeight": 280,
  "backgroundHeight": 780, "backgroundWidth": 1920,
  "channelLogoWidth": 112, "channelLogoHeight": 41,
  "channelLogoFlavour": "INVERTED"
}
```

Real (trimmed) response:

```json
{
  "data": {
    "myLibrary": {
      "folders": {
        "edges": [{
          "node": {
            "id": "SDSMWCAT-15342803-SDSMWA-false",
            "title": "Продължи гледането",
            "kind": "CONTINUE_WATCHING",
            "firstItems": { "totalCount": 1, "edges": [{ "node": {
              "__typename": "Event", "id": "27689064",
              "title": "Игри на волята: България",
              "start": "2026-11-19T17:57:00Z", "end": "2026-11-19T20:00:00Z",
              "parentalRating": { "adult": false },
              "eventEntitlements": { "catchupTV": true, "restartTV": true },
              "personalEventInfo": {
                "bookmark": { "position": 337 }, "recordings": [] },
              "channel": { "id": "154", "title": "NOVA HD" }
            }}] }
          }
        }]
      }
    },
    "recordingQuota": {
      "id": "SDSMWTYPE-Quota-RECORDING", "allowed": 36000, "used": 0, "kind": "DURATION"
    }
  }
}
```

A client consuming this response iterates
`myLibrary.folders.edges[].node.firstItems.edges[].node`, assumes each node is an
`Event` with `channel`, `start`, `end`, `eventMetadata`, and can play it via `catchupEvent`.
`ContentItem` is a **union** (`Event | NetworkRecording | Series | Channel | ChannelProduct |
VODFolder | VODAsset | VODProduct | VODSeries | ProductBundle`), so other folder types would need
separate handling. `getFolderById.graphql` itself only handles `VODFolder`, `VODAsset`,
`VODProduct`, `VODSeries`, `Series`, `NetworkRecording` and `Event`.

Notes from the live response:

* The folder *list* connection returned `totalCount: null` while nested `firstItems.totalCount` was
  populated; `hasNextPage`/`endCursor` are the reliable pagination signals. With `firstFolders: 5`
  the home list reported `hasNextPage: true`.
* `myLibrary.graphql` selects only `bookmark` and `recordings` under `personalInfo`, so
  `favourited` is **not** returned there (it is returned by the favourite/unfavourite payloads).
* `eventMetadata` is selected for `Event` items in `myLibrary.graphql` but not in
  `getFolderById.graphql` — check the fragment before assuming which fields exist.

### 5.10 Home / VOD rows

`home.graphql` (not shipped)

```graphql
query home($profileId: ID!, $firstFolders: Int!, $foldersAfterCursor: String) {
  homeRows(profileId: $profileId) {
    folders(first: $firstFolders, after: $foldersAfterCursor) {
      pageInfo { ... } totalCount
      edges { cursor node { id title kind refreshAt } }
    }
  }
}
```

Variables:

```json
{ "profileId": 100000, "firstFolders": 5, "foldersAfterCursor": null }
```

```json
{ "data": { "homeRows": { "folders": { "edges": [
  { "node": { "id": "SDSMWCAT-15342803-SDSMWA-false", "title": "Продължи гледането", "kind": "CONTINUE_WATCHING", "refreshAt": null } },
  { "node": { "id": "SDSMWCAT-15343214-SDSMWA-false", "title": "Топ 10 филми и сериали ", "kind": "RECOMMENDATION", "refreshAt": null } },
  { "node": { "id": "SDSMWCAT-15342842-SDSMWA-false", "title": "Препоръчани филми", "kind": "VOD", "refreshAt": null } }
] } } } }
```

`ContentFolderKind`: `CONTINUE_WATCHING`, `FAVOURITES`, `PURCHASES`, `RECOMMENDATION`,
`RECORDINGS`, `REMINDERS`, `VOD`, `EPG`, `SEARCH`.

This add-on does not implement VOD browsing or playback. The operations in this
section are documented for completeness only.

### 5.11 Folder contents

`getFolderById.graphql` (not shipped)

```json
{
  "profileId": 100000,
  "id": "SDSMWCAT-15342842-SDSMWA-false",
  "firstItems": 100, "itemsAfterCursor": null,
  "lastItems": 0, "itemsBeforeCursor": null,
  "thumbnailHeight": 280,
  "channelLogoWidth": 112, "channelLogoHeight": 41, "channelLogoFlavour": "INVERTED",
  "backgroundHeight": 780, "backgroundWidth": 1920
}
```

Returns `data.contentFolder` with `id title kind refreshAt`, `firstItems` / `lastItems` connections.
`node` is a `ContentItem` union; the query selects fields per concrete type with inline fragments.
Real VODAsset example:

```json
{
  "__typename": "VODAsset",
  "id": "27588782",
  "title": "Пес патрул: Дино филмът",
  "duration": 5311,
  "thumbnail": { "url": "https://cdn.a1xploretv.bg/.../189x280_voditem_5_thumb_portrait/....jpg" },
  "backgroundImage": { "url": "https://cdn.a1xploretv.bg/.../1252x704_voditem_backg/....jpg" },
  "parentalRating": { "title": "12+", "rank": 12, "adult": false },
  "metadata": { "seriesInfo": null, "episodeInfo": null },
  "entitlements": { "itemCount": 0, "items": [] },
  "personalInfo": { "bookmark": null }
}
```

For a rental/purchase asset, `entitlements.items[]` would contain
`{ id, playbackAvailableUntil }`, which is exactly what `playVODAsset` needs.

### 5.12 Favourite / unfavourite

This add-on does not implement favourites. The API mutation is:

```graphql
mutation favouriteItem($input: FavouriteItemInput!, $profileId: ID!) {
  favouriteItem(input: $input) {
    item {
      ... on Event {
        id title
        personalEventInfo: personalInfo(profileId: $profileId) { favourited }
      }
    }
  }
}
```

Variables:

```json
{
  "input": { "itemId": 27680230, "profileId": 100000, "itemKind": "EVENT" },
  "profileId": 100000
}
```

Response:

```json
{ "data": { "favouriteItem": { "item": {
  "__typename": "Event", "id": "27680230", "title": "100% будни",
  "personalEventInfo": { "favourited": true }
} } } }
```

`unfavouriteItem` / `UnfavouriteItemInput` has the same shape and returns `favourited: false`.
`FavouritableItemKind`: `EVENT`, `NETWORK_RECORDING`, `VOD_ASSET`, `VOD_PRODUCT`.

> `profileId` must be passed twice: inside `input` and as a separate variable for the nested
> `personalInfo` selection.

### 5.13 Other mutations supported by the schema

The A1 GraphQL schema is exposed as a full sgqlc-style introspection dump. The
mutation root (`Nexx4Mutations`) has, among others:

`playChannel`, `restartEvent`, `catchupEvent`, `pauseLiveChannel`, `playPPVEvent`,
`playRecording`, `playVODAsset`, `playTrailer`, `stopPlayback`, `sendPlaybackHeartbeat`,
`createDevice`, `deleteDevice`, `changeDeviceName`, `changeDeviceEnablementPolicy`,
`changeChannelPreferences`, `createChannelList`, `setChannelListChannels`, `addChannel`,
`removeChannel`, `changeInitialChannelList`, `blockChannel`, `unblockChannel`,
`setEventBookmark`, `deleteEventBookmark`, `favouriteItem`, `unfavouriteItem`, `setReminder`,
`changeReminder`, `cancelReminder`, `createNetworkRecording`, `changeNetworkRecording`,
`deleteRecording`, `createNetworkSeriesRecording`, `cancelSeasonOfNetworkSeriesRecording`,
`cancelNetworkSeriesRecording`, `deleteEpisodesOfNetworkSeriesRecording`,
`purchaseChannelProduct`, `purchaseUpsellProduct`, `purchaseVODProduct`,
`startVODTransaction`, `completeVODTransaction`, `cancelVODTransaction`,
`startAndCompletePPVTransaction`, `setRecordingBookmark`, `deleteRecordingBookmark`,
`setVODBookmark`, `deleteVODBookmark`, `keepSessionAlive`, `logout`.

Related input shapes (all ids are `ID`):

```graphql
input PlayRecordingInput   { recordingId: ID!  replaceSessionId: ID  streamingNetworkIpAddress: String }
input PlayVODAssetInput    { vodAssetId: ID!   vodAssetEntitlementId: ID!  replaceSessionId: ID  streamingNetworkIpAddress: String }
input PlayPPVEventInput    { eventId: ID!      replaceSessionId: ID  streamingNetworkIpAddress: String }
input PauseLiveChannelInput{ channelId: ID!  eventId: ID  pausedAt: Date!  replaceSessionId: ID  streamingNetworkIpAddress: String }
input StopPlaybackInput    { sessionId: ID!  streamingNetworkIpAddress: String }
input FavouriteItemInput   { profileId: ID!  itemId: ID!  itemKind: FavouritableItemKind! }
input CreateNetworkRecordingInput { profileId: ID!  eventId: ID! }
input DeleteRecordingInput { profileId: ID!  recordingId: ID! }
input SetVODBookmarkInput  { profileId: ID!  vodAssetId: ID!  position: Int!  audio: String  subtitle: String }
```

The `restartEvent` query/mutation pair exists but is **not used** by the add-on; catch-up and
restart both go through `catchupEvent`.

The query root (`Nexx4Queries`) exposes:
`me`, `household`, `checkPincode`, `initialChannelList`, `channelLists`, `channelList`, `channel`,
`channels`, `recommendedReplayChannels`, `event`, `series`, `channelProducts`, `upsellProducts`,
`recordings`, `recording`, `recordingQuota`, `reminders`, `myLibrary`, `myLibraryHeader`,
`playChannel`, `restartEvent`, `catchupEvent`, `pauseLiveEvent`, `playRecording`, `genres`,
`recommendationRows`, `recommendationGrid`, `homeRows`, `homeHeader`, `searchRows`,
`vodRootContentFolderList`, `contentFolderList`, `contentFolder`, `vodFolder`, `vodAsset`,
`vodProduct`, `vodSeries`, `vodProducts`, `resourceBundles`, `searchKeywords`, `trendingSearches`,
`search`, `versionInfo`, `messages`.

---

## 6. Playback details (DASH + Widevine)

The add-on never builds a manifest itself; it plays the `playbackInfo.url` exactly as returned.
That URL is an **HTTPS DASH MPD** with a short-lived token in the query string:

```
https://edg-http-ss12-1.a1xploretv.bg:443/session/<uuid>$h1.0$default/.../__op/drm-dash/__f/manifest.mpd?token=<token>
```

Kodi/inputstream.adaptive configuration (`do_play()` in `default.py`):

```python
li.setMimeType('application/dash+xml')
li.setProperty('inputstream', 'inputstream.adaptive')
li.setProperty('inputstream.adaptive.manifest_type', 'mpd')
li.setProperty('inputstream.adaptive.max_bandwidth', max_bandwidth)   # optional setting
device_hash = base64.b64encode(device_id.encode()).decode()
license_url = 'https://wvps.a1xploretv.bg:8063/?deviceId=' + device_hash

# Kodi 21+
li.setProperty('inputstream.adaptive.drm_legacy',
               'com.widevine.alpha|%s|' % license_url)

# Kodi 20 and older
li.setProperty('inputstream.adaptive.license_type', 'com.widevine.alpha')
li.setProperty('inputstream.adaptive.license_key', license_url + '||R{SSM}|')
```

For catch-up, the pre-roll is trimmed with a Kodi resume point
(`InfoTagVideo.setResumePoint`), not with a `StartOffset` property. Kodi does not
copy `StartOffset` from a resolved plugin item.

So the Widevine license proxy expects:

* query parameter `deviceId` = **base64 of the client-generated device UUID string**
* request body is the raw license challenge (`R{SSM}`: raw request / server-side message)
* no extra headers are set by the add-on.

Playback session lifecycle in this add-on:

1. Before `playChannel` / `catchupEvent`, stop the stored `playback_session_id` when
   `stop_previous_session` is enabled (errors ignored).
2. Call `playChannel` / `catchupEvent`.
3. Store `playbackInfo.sessionId`, the heartbeat URL/interval, the playback kind and
   `startOverTVBeforeTime` in the active operator's state file.
4. Hand the manifest URL to Kodi via `xbmcplugin.setResolvedUrl`.
5. While Kodi is playing, the background service sends the heartbeat at the interval
   returned by A1, with the authentication headers when `includeAuthHeaders` is true.
6. About 90 seconds after playback stops, or when Kodi exits, the service calls
   `stopPlayback({sessionId})`. Three failed heartbeats also release the session.

If A1 returns `0x02000704` (`errHhConcSessLimit`), the add-on stops its own recorded
session and retries once. It cannot stop an unrelated device's session.

### Catch-up pre-roll

A1 pads a catch-up recording by `startOverTVBeforeTime` (normally 300 seconds). The
add-on sets a Kodi resume point at the programme start so playback begins at the
programme, not at the padded start. The total duration for the resume point comes
from `streamStart`/`streamEnd`. Consecutive catch-up programmes then join within one
DASH segment instead of replaying the previous programme's tail.

---

## 7. Add-on control flow

### `default.py` (plugin entry point)

The plugin is invoked either for playback or for its menu:

1. Parse `channel_id` or `event_id` from the plugin URL.
2. Playback path:
   * call `A1Client.catchup_event()` or `A1Client.play_channel()`;
   * `ensure_session()` reuses the stored session, sends a keep-alive when it is
     about to expire, or logs in again;
   * on `errClDevNotFound` / `errHoushNotEnabled`, register a new device and log in;
   * build an `inputstream.adaptive` ListItem with the Widevine licence URL and
     optional `max_bandwidth`;
   * for catch-up, set the resume point that trims the pre-roll;
   * return the item with `xbmcplugin.setResolvedUrl()`.
3. Menu path: generate playlist/EPG, configure IPTV Simple, show account status, or
   open settings.

### `service.py` (background service)

Every 30 seconds:

* send the A1 playback heartbeat while a player is active;
* release the A1 session about 90 seconds after playback stops;
* regenerate playlist and EPG when `auto_generate` is on, no video is playing,
  `refresh_hours` has passed and no other generation holds the lock.

On Kodi shutdown it stops the A1 playback session.

### `lib/generator.py` (playlist and EPG)

1. Fetch the channel list (paged) and the profile/channel-list IDs.
2. Filter radio, adult and unsubscribed channels according to settings.
3. Fetch the guide once per remaining channel for the configured past/future window.
4. Build M3U entries with catch-up templates and XMLTV programmes with `catchup-id`.
5. Group channels from the past week of airtime and write the files atomically.

Content filtering uses the channel `parentalRating.adult` flag and programme ratings.
No PIN check is performed even though profiles may carry a `pincode`.

---

## 8. Error / edge-case notes

* REST errors always use `{ error_code, category, message }`; HTTP status stays `200`.
* GraphQL errors use `errorCode` (hex string), localized `message` (Bulgarian), `debugMessage`,
  sometimes `debugStack`, and `locations` for validation errors.
* The add-on catches GraphQL errors by raising `errors[0].message`, except for `stopPlayback`, where
  errors are suppressed.
* `getInitialChannelLists` failure silently falls back to `59-6`; `getSetupSteps` failure would throw
  an unhandled exception.
* Channel logos/thumbnails are CDN URLs; image sizing is done server-side by query arguments
  (`width`, `height`, `flavour: NORMAL|INVERTED`).
* `expiry` values in the response are cache hints; the add-on ignores them.
* Session tokens contain URL-special characters and **must be URL-encoded** when placed in query
  strings (`Login`, `CheckToken`); body/headers do not need encoding.
* Verified token lifetime indicators: `exp_period` 1 800 000 ms; keep-alive `sessionTimeout` 810 s.

---

## 9. Minimal reproduction (without add-on)

```bash
# 0. Variables
AUTH=https://web.a1xploretv.bg:8843/ext_dev_facade/auth
GQL=https://web.a1xploretv.bg:8443/sdsmiddleware/Mtel/graphql/4.0
DEV=$(uuidgen | tr A-Z a-z)

# 1. Register a device (first login fails with errClDevNotFound)
curl -s -X POST -H 'Content-Type: application/json' \
  "$AUTH/Login?devId=$DEV&user=$A1_USER&pwd=$A1_PASS&rqT=true"
curl -s -X POST -H 'Content-Type: application/json' \
  "$AUTH/Login?devId=&user=$A1_USER&pwd=$A1_PASS&rqT=true"    # → token, user_id

# 2. createDevice with SDSEVO_USER_ID / SDSEVO_DEVICE_ID / SDSEVO_SESSION_ID headers
#    then logout and Login with devId=$DEV to get the device-bound token.

# 3. Any content query
curl -s -X POST "$GQL" \
  -H "SDSEVO_USER_ID: $USER_ID" -H "SDSEVO_DEVICE_ID: $DEV" \
  -H "SDSEVO_SESSION_ID: $TOKEN" \
  -H 'Content-Type: application/json' -H 'Accept: application/json' \
  -d '{"query":"{ me { id household { id profiles { items { id name kind } } } } }"}'
```

For a Python client, use `plugin.video.a1xploretv/lib/a1.py`:

```python
from lib.a1 import A1Client

client = A1Client(settings, state)
channels = client.get_channels()
info = client.play_channel("231")
```

`A1Client` handles login, keep-alive, the `SDSEVO_*` headers, session errors and
device registration.

Do **not** send `Content-Type: application/json` with an empty body to `Login`; the parameters belong
in the query string.

---

## 10. Source map

| File | Purpose |
|---|---|
| `plugin.video.a1xploretv/default.py` | Plugin entry point, menu, playback resolution and pre-roll trimming. |
| `plugin.video.a1xploretv/service.py` | Background EPG refresh and playback heartbeat. |
| `plugin.video.a1xploretv/lib/a1.py` | Auth, device registration, GraphQL client and playback sessions. |
| `plugin.video.a1xploretv/lib/generator.py` | M3U/XMLTV generation, filters and channel grouping. |
| `plugin.video.a1xploretv/lib/iptvsimple.py` | IPTV Simple instance settings. |
| `plugin.video.a1xploretv/lib/config.py` | Settings defaults and environment mapping. |
| `plugin.video.a1xploretv/lib/state.py` | Persistent device/session/playback state. |
| `plugin.video.a1xploretv/lib/util.py` | Kodi/development compatibility helpers. |
| `plugin.video.a1xploretv/resources/queries/*.graphql` | GraphQL documents (see table below). |
| `plugin.video.a1xploretv/resources/settings.xml` | User-facing settings. |
| `plugin.video.a1xploretv/addon.xml` | Dependencies and add-on metadata. |
| `tools/generate.py` | Development M3U/EPG generator. |
| `tools/regroup.py` | Offline channel regrouping. |
| `tools/package.py` | Release zip builder. |

| GraphQL document | Operation | Used by |
|---|---|---|
| `createDevice.graphql` | mutation `createDevice` | device registration |
| `logout.graphql` | mutation `logout` | re-auth after registration |
| `keepAlive.graphql` | mutation `keepSessionAlive` | session refresh |
| `getSetupSteps.graphql` | query `me` → profiles | profile bootstrap |
| `getInitialChannelLists.graphql` | query `initialChannelList` | channel list id |
| `getInitialChannelList.graphql` | query `initialChannelList(profileId)` | Smart TV channel list id |
| `channelList.graphql` | query `channelList` + EPG | channel and logo fetch |
| `channelGuide.graphql` | query `channel.eventBlocks` | EPG per channel |
| `playChannel.graphql` | mutation `playChannel` | live playback |
| `catchupEvent.graphql` | mutation `catchupEvent` | catch-up/restart playback |
| `restartEvent.graphql` | mutation `restartEvent` | Smart TV start-over playback |
| `stopPlayback.graphql` | mutation `stopPlayback` | session cleanup |

The API also exposes `liveTV`, `myLibrary`, `home`, folder browsing and favourite
mutations. They are documented above for completeness but are not shipped in this
add-on.
