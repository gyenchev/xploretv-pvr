> [Български](a1-xploretv-api.md) · [English](a1-xploretv-api.en.md) · [Srpski](a1-xploretv-api.sr.md)

# Referenca A1 Xplore TV API-ja

Reverzno inženjerisano iz A1 Xplore TV GO / Xplore TV servisa i verifikovano živim pozivima
prema produkcionom servisu. Ovaj dokument opisuje A1 servis; napomene o
implementaciji opisuju kako ga koristi nezvanični dodatak u ovom repozitorijumu.

## TL;DR

* **Auth** = dva REST endpointa (`Login`, `CheckToken`) na portu 8843, sa parametrima u query stringu.
  Prijava vezana za uređaj vraća `user_id` + `token`; UUID koji generiše klijent je ID uređaja.
* **Sve ostalo** = jedan GraphQL endpoint na portu 8443, autentifikovan pomoću tri zaglavlja:
  `SDSEVO_USER_ID`, `SDSEVO_DEVICE_ID`, `SDSEVO_SESSION_ID`.
* **Bootstrap** = `me.household.profiles.items[0].id` → `profileId`; `initialChannelList.id` →
  ID liste kanala (`59-6`).
* **Reprodukcija** = mutacija (`playChannel` / `catchupEvent`) vraća kratkotrajni DASH MPD URL plus
  ID sesije; zahtevi za Widevine licencom idu ka proxy-ju sa ključem `base64(device_id)`.
* **Nije implementirano u ovom dodatku:** VOD reprodukcija, snimci, podsetnici, omiljeni sadržaji i
  rukovanje PIN-om. API operacije za te funkcije dokumentovane su samo radi potpunosti.

---

## 1. Hostovi / endpointi

| Svrha | Metod | URL |
|---|---|---|
| Prijava / provera tokena (REST fasada) | `POST` / `GET` | `https://web.a1xploretv.bg:8843/ext_dev_facade/auth/{Login,CheckToken}` |
| Sadržajni GraphQL | `POST` | `https://web.a1xploretv.bg:8443/sdsmiddleware/Mtel/graphql/4.0` |
| Heartbeat reprodukcije | `GET` | `https://web.a1xploretv.bg:8843/ext_dev_facade/assetMgmt/MediaSessionHB?...` |
| Widevine licence proxy | `POST` | `https://wvps.a1xploretv.bg:8063/?deviceId=<base64(uuid)>` |

TLS se koristi na svim hostovima. Servis je Zappware "SDS Evolution" middleware (`sdsmiddleware-Mtel`,
server header `Comms-Server/1.0`).

> **Ostali operateri:** isti API koriste i druge A1 Xplore TV usluge sa različitim hostovima i middleware putanjama:
>
> | Operator | Host za auth / heartbeat | Putanja GraphQL middleware-a | Widevine proxy |
> |---|---|---|---|
> | `bg` | `web.a1xploretv.bg` | `Mtel` | `wvps.a1xploretv.bg:8063` |
> | `rs` | `web.xploretv.rs` | `A1_Serbia` | `wvps.a1xploretv.bg:8063` |
> | `hr` | `sdsottprod.a1.hr` | `Vipnet` | `vipottvmxdrmwv.vip.hr` |
> | `si` | `web.xploretv.si` | `A1_Slovenia` | `wvps.a1xploretv.bg:8063` |
> | `mk` | `xploretv.mk` | `A1_Macedonia` | `vipottvmxdrmwv.vip.hr` |
> | `at` | `sdsevowebott.xploretv.at` | `A1` | `widevine.xploretv.at:8063` |
>
> **A1 Xplore TV Smart TV (`bg-tv`, `hr-tv`):** isti auth i GraphQL API koristi se na `stvweb` hostovima:
> `stvweb.a1xploretv.bg` (putanja `Mtel`, Widevine `wvps.a1xploretv.bg:8063`) i
> `stvweb.a1xploretv.hr` (putanja `Vipnet`, Widevine `vipottvmxdrmwv.vip.hr`). Smart TV prijava dodaje
> `refr=true` za prijavu uređaja i `refr=false` za registraciju, registruje tip uređaja `SMART_TV_ANDROID_TV`,
> šalje `Zappware-User-Agent: SMART_TV_ANDROID_TV/9` i koristi `restartEvent` za start-over reprodukciju
> pored `catchupEvent`.

> **Status verifikacije:** trenutno su testirani samo **A1 Xplore TV GO** u
> Bugarskoj i **Xplore TV** u Srbiji. Ostali operateri su bazirani na reverznom
> inženjeringu i nisu provereni sa stvarnim nalozima.

---

## 2. Identiteti i sačuvano stanje

| Vrednost | Odakle dolazi | Primer / format |
|---|---|---|
| `username` / `password` | podešavanja dodatka (`.env` za razvojne alate) | e-mail + lozinka |
| `device_id` | **UUID v4 koji generiše klijent** | `00000000-0000-4000-8000-000000000000` |
| `user_id` | odgovor `Login` | `1000001` (ceo broj, ali se koristi kao string) |
| `session_id` | polje `token` u odgovoru `Login` | neprozirni base64-oliki string koji sadrži `\|` i `=` |
| `profile_id` | `getSetupSteps` → `me.household.profiles.items[0].id` | `100000` |
| `playback_session_id` | informacije o reprodukciji iz `playChannel` / `catchupEvent` | `EXAMPLE_SESSION_ID` |

Ovaj dodatak ih čuva u fajlu stanja aktivnog operatora (po jedan `state*.json`
fajl za operatora, na primer `state.json` za `bg` i `state-rs.json` za `rs`) u
svom Kodi direktorijumu profila:
`user_id`, `session_id`, `device_id`, `profile_id`, `channel_list_id`, `timeout`,
`playback_session_id`, `playback_kind`, `playback_start_offset` i `auth_cookies`.

`timeout` se čuva kao **apsolutna Unix epoch sekunda** u kojoj sesiju treba osvežiti
(`now + sessionTimeout` iz `keepSessionAlive`).

Podešavanja relevantna za API su `username`, `password`, `device_name`, `device_type`,
`max_bandwidth` i `allow_adult`. Pogledajte
[`plugin.video.a1xploretv/README.md`](../plugin.video.a1xploretv/README.sr.md) za
kompletan pregled podešavanja.

---

## 3. Tok autentifikacije (REST fasada)

### 3.1 Prijava

```
POST https://web.a1xploretv.bg:8843/ext_dev_facade/auth/Login?devId=<uuid>&user=<email>&pwd=<password>&rqT=true
Content-Type: application/json
(empty body)
```

**Svi parametri idu u query string, ne u telo zahteva.** Telo je prazno. `rqT=true` zahteva
token. `devId` može biti prazan string tokom registracije uređaja.

`Login` takođe postavlja HTTP kolačić:

```
Set-Cookie: webfw-1-auth=<token-like-value>; Path=/; Max-Age=1800
```

Uspeh (`HTTP 200`):

```json
{
  "device_id": "00000000-0000-4000-8000-000000000000",
  "user_id": 1000001,
  "exp_period": 1800000,
  "token": "<opaque-token-with-base64-characters-and-pipes>"
}
```

`exp_period` je u milisekundama (1 800 000 = 30 min). Vraćeni `token` je
`SDSEVO_SESSION_ID` koji se koristi za GraphQL.

Neuspeh je takođe **HTTP 200** sa JSON objektom greške:

```json
{
  "error_code": "errClDevNotFound",
  "category": "DeviceManagement",
  "message": "ClientDevice not found."
}
```

Poznate vrednosti `error_code` koje koristi dodatak:

| `error_code` | Značenje / rukovanje |
|---|---|
| `errClDevNotFound` | UUID uređaja nepoznat → registruj uređaj |
| `errHoushNotEnabled` | domaćinstvo/uređaj nije omogućen → registruj uređaj |
| `errExpiredSecToken` | token je istekao → prijavi se ponovo |
| `errSecTokenCustom` | token je nevažeći → prijavi se ponovo |

### 3.2 Registracija uređaja

1. `Login?devId=<new-uuid>...` → `errClDevNotFound`.
2. `Login?devId=...` **sa praznim `devId`** → vraća token u *režimu registracije* + `user_id`
   (`device_id` je `""`).
3. Pozovi GraphQL `createDevice` sa tokenom registracije.
4. Ako odgovor sadrži `reauthenticate: true` (kao što je uočeno), pozovi `logout`, zatim ponovo
   `Login` sa stvarnim `devId=<uuid>` da bi se dobio token vezan za uređaj. Ako je `false`, dodatak
   zadržava token u režimu registracije.

`createDevice` (GraphQL):

```graphql
mutation createDevice($input: CreateDeviceInput!) {
  createDevice(input: $input) { success reauthenticate }
}
```

Promenljive:

```json
{
  "input": {
    "clientGeneratedDeviceId": "00000000-0000-4000-8000-000000000000",
    "deviceType": "LINUX",
    "name": "KodiPVR (living-room-kodi)"
  }
}
```

`CreateDeviceInput` (šema): `clientGeneratedDeviceId: String!`, `deviceType: DeviceType!`,
`name: String!`, `languageId: ID` (opciono).
`DeviceType` uključuje `LINUX`, `ANDROID_STB`, `ANDROID_PHONE`, `IOS_PHONE`, `MACOS`, `WINDOWS_PC`, …
`name` dolazi iz podešavanja `device_name` dodatka; kada je prazno,
dodatak generiše `KodiPVR (<hostname>)` ili `KodiPVR (<IP address>)`.
`deviceType` dolazi iz `device_type` (podrazumevano `LINUX`).

Odgovor:

```json
{ "data": { "createDevice": { "success": true, "reauthenticate": true,
  "__typename": "CreateDevicePayload" } } }
```

Uređaj kasnije može biti obrisan pomoću `deleteDevice(input: {id})`; payload je
`{ household { id maxNumberOfUnmanagedDevices } }`. Uočeno ograničenje domaćinstva:
`maxNumberOfUnmanagedDevices: 5`.

### 3.3 Provera tokena

```
GET https://web.a1xploretv.bg:8843/ext_dev_facade/auth/CheckToken?devId=<uuid>&token=<urlencoded-token>&apply=true
Content-Type: application/json
```

Token **mora biti URL-encoded** (sadrži `|`, `+`, `/`, `=`). Dodatak koristi
`urllib.parse.urlencode`, pa se to rešava automatski.

Uspeh:

```json
{ "status": "OK" }
```

Neuspeh vraća standardni objekat `{ "error_code", "category", "message" }`.
Dodatak ovo poziva samo kada je `now > timeout`; na četiri gore navedena koda greške
ponovo se autentifikuje.

### 3.4 Održavanje sesije

`keepSessionAlive` je GraphQL mutacija bez promenljivih:

```graphql
mutation keepAlive { keepSessionAlive { sessionTimeout } }
```

```json
{ "data": { "keepSessionAlive": { "sessionTimeout": 810 } } }
```

`sessionTimeout` je u sekundama. Dodatak čuva `now + sessionTimeout` i poziva
`keepSessionAlive` samo kada je to vreme prošlo. `CheckToken` i `keepSessionAlive` se oba koriste
u istom pokretanju: prvo `CheckToken`, zatim `keepSessionAlive` ako je sačuvani timeout istekao.

### 3.5 Odjava

```graphql
mutation logout { logout }
```

```json
{ "data": { "logout": true } }
```

Napomena: u našem testu, već izdat token je još kratko radio nakon `logout`; životni vek
tokena treba tretirati kao da ga kontroliše server.

---

## 4. GraphQL koverta

```
POST https://web.a1xploretv.bg:8443/sdsmiddleware/Mtel/graphql/4.0
Content-Type: application/json
Accept: application/json
SDSEVO_USER_ID: <user_id>
SDSEVO_DEVICE_ID: <device UUID>
SDSEVO_SESSION_ID: <token>
```

Telo:

```json
{ "query": "...graphql document...", "variables": { } }
```

Tri `SDSEVO_*` zaglavlja su **obavezna**. Bez njih:

```
HTTP 401
{"data":null,"errors":[{"errorCode":"0x01000001",
  "message":"КОД: 0000 -> Неочаквана грешка.",
  "debugMessage":"No device id was supplied for authentication against the SDS Evolution backend."}]}
```

GraphQL/errors greške sesije obično dolaze sa **HTTP 200** i nizom `errors`:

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

Greške validacije (`0x01010002`) uključuju `locations` i `debugMessage` kao što je
`Validation error of type FieldUndefined: Field 'success' in type 'DeleteDevicePayload' is undefined`.
Dodatak ne proverava HTTP status; parsira JSON i podiže `errors[0].message`.

Odgovori koriste relay-oblik: svaki čvor obično nosi `__typename`, `id`, `expiry`
(`Cacheable` interfejs). Liste su konekcije sa `edges { cursor node }`, `pageInfo`, `totalCount`.

Sve Date/DateTime vrednosti su ISO-8601 UTC stringovi (`2026-11-19T19:00:00Z`), osim `expiry` koji je
obično `YYYY-MM-DD`. Ovaj dodatak upisuje XMLTV vremena u UTC; Kodi ih prikazuje
u lokalnoj vremenskoj zoni.

---

## 5. Pregled operacija

Svaka operacija sa sadržajem u nastavku uspešno je izvršena nad produkcijom.

### 5.1 Bootstrap: profil / domaćinstvo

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

Promenljive: nema.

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

Dodatak jednostavno uzima **prvi** profil (`items[0].id`) i koristi ga svuda kao `profileId`.

### 5.2 Početna lista kanala

`resources/queries/getInitialChannelLists.graphql`

```graphql
query getInitialChannelLists { initialChannelList { id expiry } }
```

```json
{ "data": { "initialChannelList": { "id": "59-6", "expiry": "2026-11-19T21:11:02Z" } } }
```

Dodatak se vraća na hardkodovano `"59-6"`. Ovaj ID je potreban za `channelList` i `liveTV`.

### 5.3 Lista kanala za TV uživo

`liveTV.graphql` (nije isporučen)

Promenljive:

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

Ključni deo dokumenta:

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

`nowPlayingEventFragment` dodaje `title start end blackout startOverTVBeforeTime
startOverTVAfterTime`, `thumbnail {url}`, `parentalRating {title description rank adult}`,
`backgroundImage {url}`, `entitlements` i `metadata` (naslov/originalni naslov/kratak/kompletan opis,
žanr, seriesInfo, episodeInfo, glumce, reditelje, ocene).

Skraćeni stvarni odgovor:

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

### 5.4 Kompletna lista kanala (za vodič)

`resources/queries/channelList.graphql`

Promenljive: kao kod `liveTV`, ali `firstChannels: 1000`, `after: null`. Dokument zahteva
`logo` sa `width/height/flavour` i `currentEvent` plus isti `nowPlayingEventFragment`.

Struktura odgovora je identična kao kod `liveTV` (`data.channelList.channels.edges[].node`).

### 5.5 EPG za jedan kanal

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

Upit daje alias `events` za `eventBlocks` i vraća **listu kataloških blokova**:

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

`timeslotDurations: [86400]` znači jedan blok od 24 sata. Vraćeni blok počinje na
sledećoj punoj EPG granici (na primer 20:00Z kada se traži u 19:11Z). Ovaj dodatak
spljoštava sve vraćene blokove po redosledu i uklanja duplikate ID-jeva događaja.

Skraćeni odgovor:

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

Za gledanje unazad (prethodni dani), dodatak poziva isti upit sa
`startDate = utcnow() - days` i povećava `days` za unos "<<".

### 5.6 Pokretanje reprodukcije uživo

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

Promenljive:

```json
{ "input": { "channelId": "231", "replaceSessionId": null } }
```

`PlayChannelInput`: `channelId: ID!`, `replaceSessionId: ID`, `streamingNetworkIpAddress: String`.

Stvarni odgovor:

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

Potpuni `PlaybackInfo` interfejs takođe izlaže `deliveryKind`
(`DASH`/`HLS`/`MULTICAST`/`HTTP`/…), `playbackRestrictions {message}` i `rtspHeaders`;
ovaj dodatak ih ne zahteva. Heartbeat upit uključuje `adId=59` (neprozirni
backend identifikator). Uslužni servis u pozadini šalje heartbeat u intervalu koji
vraća A1 dok Kodi reprodukuje sadržaj.

Heartbeat endpoint se autentifikuje kolačićima koje postavljaju `Login` i
`playChannel` (`webfw-1-auth` i `BearerToken`), a ne samo pomoću `SDSEVO_*`
zaglavlja. Dodatak čuva te kolačiće u fajlu stanja aktivnog operatora da bi
zasebni proces uslužnog servisa u pozadini mogao da šalje heartbeat.

### 5.7 Pokretanje reprodukcije unazad / od početka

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

Promenljive:

```json
{ "input": { "eventId": "27680230", "replaceSessionId": null } }
```

`CatchupEventInput`: `eventId: ID!`, `replaceSessionId: ID`, `streamingNetworkIpAddress: String`.

Stvarni odgovor:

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

`streamStart`/`streamEnd` ograničavaju stvarni dostupni prozor snimka. Dodatak
koristi `startOverTVBeforeTime` da skrati pre-roll i `streamStart`/`streamEnd` da
izračuna ukupno trajanje za Kodi tačku nastavka. `startOverTVAfterTime` se
ignoriše.

### 5.8 Zaustavljanje reprodukcije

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

Ovaj dodatak ovo poziva (zanemarujući greške) pre pokretanja novog strima kada
je `stop_previous_session` omogućen, i kada se reprodukcija zaustavi ili Kodi izađe, koristeći
`playback_session_id` sačuvan u fajlu stanja aktivnog operatora.

### 5.9 Moja biblioteka / omiljeni sadržaji / nastavak gledanja

`myLibrary.graphql` (nije isporučen)

Najviši nivo:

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

Primer promenljivih:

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

Stvarni (skraćeni) odgovor:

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

Klijent koji konzumira ovaj odgovor prolazi kroz
`myLibrary.folders.edges[].node.firstItems.edges[].node`, pretpostavlja da je svaki čvor
`Event` sa `channel`, `start`, `end`, `eventMetadata`, i može da ga reprodukuje pomoću `catchupEvent`.
`ContentItem` je **union** (`Event | NetworkRecording | Series | Channel | ChannelProduct |
VODFolder | VODAsset | VODProduct | VODSeries | ProductBundle`), pa bi drugi tipovi foldera zahtevali
posebno rukovanje. Sam `getFolderById.graphql` obrađuje samo `VODFolder`, `VODAsset`,
`VODProduct`, `VODSeries`, `Series`, `NetworkRecording` i `Event`.

Napomene iz živog odgovora:

* Konekcija za *listu* foldera vratila je `totalCount: null` dok je ugnježdeni `firstItems.totalCount` bio
  popunjen; `hasNextPage`/`endCursor` su pouzdani signali za paginaciju. Sa `firstFolders: 5`
  početna lista je prijavila `hasNextPage: true`.
* `myLibrary.graphql` bira samo `bookmark` i `recordings` unutar `personalInfo`, pa se
  `favourited` tamo **ne** vraća (vraćaju ga payloadi za označavanje/uklanjanje omiljenog).
* `eventMetadata` se bira za `Event` stavke u `myLibrary.graphql` ali ne u
  `getFolderById.graphql` — proverite fragment pre nego što pretpostavite koja polja postoje.

### 5.10 Početna strana / VOD redovi

`home.graphql` (nije isporučen)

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

Promenljive:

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

Ovaj dodatak ne implementira VOD pregledanje ni reprodukciju. Operacije u ovom
odeljku dokumentovane su samo radi potpunosti.

### 5.11 Sadržaj foldera

`getFolderById.graphql` (nije isporučen)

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

Vraća `data.contentFolder` sa `id title kind refreshAt`, konekcijama `firstItems` / `lastItems`.
`node` je `ContentItem` union; upit bira polja po konkretnom tipu pomoću inline fragmenata.
Stvarni primer VODAsset:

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

Za stavku za iznajmljivanje/kupovinu, `entitlements.items[]` bi sadržao
`{ id, playbackAvailableUntil }`, što je upravo ono što `playVODAsset` zahteva.

### 5.12 Omiljena stavka / uklanjanje iz omiljenih

Ovaj dodatak ne implementira omiljene stavke. API mutacija je:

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

Promenljive:

```json
{
  "input": { "itemId": 27680230, "profileId": 100000, "itemKind": "EVENT" },
  "profileId": 100000
}
```

Odgovor:

```json
{ "data": { "favouriteItem": { "item": {
  "__typename": "Event", "id": "27680230", "title": "100% будни",
  "personalEventInfo": { "favourited": true }
} } } }
```

`unfavouriteItem` / `UnfavouriteItemInput` ima isti oblik i vraća `favourited: false`.
`FavouritableItemKind`: `EVENT`, `NETWORK_RECORDING`, `VOD_ASSET`, `VOD_PRODUCT`.

> `profileId` mora biti prosleđen dva puta: unutar `input` i kao zasebna promenljiva za ugnježdene
> `personalInfo` selekcije.

### 5.13 Druge mutacije koje šema podržava

A1 GraphQL šema je izložena kao kompletan sgqlc-stil introspection dump. Koren mutacija
(`Nexx4Mutations`) ima, između ostalih:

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

Povezani oblici ulaza (svi ID-jevi su `ID`):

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

Par upita/mutacije `restartEvent` postoji, ali ga dodatak **ne koristi**; i gledanje unazad i
ponovno pokretanje idu preko `catchupEvent`.

Koren upita (`Nexx4Queries`) izlaže:
`me`, `household`, `checkPincode`, `initialChannelList`, `channelLists`, `channelList`, `channel`,
`channels`, `recommendedReplayChannels`, `event`, `series`, `channelProducts`, `upsellProducts`,
`recordings`, `recording`, `recordingQuota`, `reminders`, `myLibrary`, `myLibraryHeader`,
`playChannel`, `restartEvent`, `catchupEvent`, `pauseLiveEvent`, `playRecording`, `genres`,
`recommendationRows`, `recommendationGrid`, `homeRows`, `homeHeader`, `searchRows`,
`vodRootContentFolderList`, `contentFolderList`, `contentFolder`, `vodFolder`, `vodAsset`,
`vodProduct`, `vodSeries`, `vodProducts`, `resourceBundles`, `searchKeywords`, `trendingSearches`,
`search`, `versionInfo`, `messages`.

---

## 6. Detalji reprodukcije (DASH + Widevine)

Dodatak nikada ne gradi manifest samostalno; reprodukuje `playbackInfo.url` tačno onako kako je vraćen.
Taj URL je **HTTPS DASH MPD** sa kratkotrajnim tokenom u query stringu:

```
https://edg-http-ss12-1.a1xploretv.bg:443/session/<uuid>$h1.0$default/.../__op/drm-dash/__f/manifest.mpd?token=<token>
```

Konfiguracija Kodi/inputstream.adaptive (`do_play()` u `default.py`):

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

Za gledanje unazad, pre-roll se skraćuje Kodi tačkom nastavka
(`InfoTagVideo.setResumePoint`), a ne svojstvom `StartOffset`. Kodi ne kopira
`StartOffset` iz razrešene stavke dodatka.

Dakle, Widevine licence proxy očekuje:

* query parametar `deviceId` = **base64 UUID stringa uređaja koji generiše klijent**
* telo zahteva je sirov licence challenge (`R{SSM}`: sirov zahtev / poruka na strani servera)
* dodatak ne postavlja dodatna zaglavlja.

Životni ciklus sesije reprodukcije u ovom dodatku:

1. Pre `playChannel` / `catchupEvent`, zaustavi sačuvani `playback_session_id` kada je
   `stop_previous_session` omogućen (greške se ignorišu).
2. Pozovi `playChannel` / `catchupEvent`.
3. Sačuvaj `playbackInfo.sessionId`, URL/interval heartbeat-a, vrstu reprodukcije i
   `startOverTVBeforeTime` u fajlu stanja aktivnog operatora.
4. Predaj manifest URL Kodi-ju pomoću `xbmcplugin.setResolvedUrl`.
5. Dok Kodi reprodukuje sadržaj, uslužni servis u pozadini šalje heartbeat u intervalu
   koji vraća A1, sa zaglavljima autentifikacije kada je `includeAuthHeaders` true.
6. Otprilike 90 sekundi nakon što reprodukcija prestane, ili kada Kodi izađe, servis poziva
   `stopPlayback({sessionId})`. Tri neuspela heartbeat-a takođe oslobađaju sesiju.

Ako A1 vrati `0x02000704` (`errHhConcSessLimit`), dodatak zaustavlja sopstvenu evidentiranu
sesiju i pokušava još jednom. Ne može da zaustavi sesiju nepovezanog uređaja.

### Pre-roll kod gledanja unazad

A1 dopunjava snimak za gledanje unazad za `startOverTVBeforeTime` (obično 300 sekundi). Dodatak
postavlja Kodi tačku nastavka na početak programa tako da reprodukcija počne od
programa, a ne od dopunjenog početka. Ukupno trajanje za tačku nastavka dolazi
iz `streamStart`/`streamEnd`. Uzastopni programi za gledanje unazad tada se spajaju unutar jednog
DASH segmenta umesto da ponovo reprodukuju kraj prethodnog programa.

---

## 7. Tok kontrole dodatka

### `default.py` (ulazna tačka dodatka)

Dodatak se poziva ili za reprodukciju ili za svoj meni:

1. Parsiraj `channel_id` ili `event_id` iz URL-a dodatka.
2. Putanja reprodukcije:
   * pozovi `A1Client.catchup_event()` ili `A1Client.play_channel()`;
   * `ensure_session()` ponovo koristi sačuvanu sesiju, šalje keep-alive kada
     ona treba da istekne, ili se ponovo prijavljuje;
   * na `errClDevNotFound` / `errHoushNotEnabled`, registruje novi uređaj i prijavljuje se;
   * gradi `inputstream.adaptive` ListItem sa Widevine licence URL-om i
     opcionim `max_bandwidth`;
   * za gledanje unazad, postavlja tačku nastavka koja skraćuje pre-roll;
   * vraća stavku pomoću `xbmcplugin.setResolvedUrl()`.
3. Putanja menija: generiši plejlistu/EPG, konfiguriši IPTV Simple, prikaži status naloga ili
   otvori podešavanja.

### `service.py` (uslužni servis u pozadini)

Svakih 30 sekundi:

* šalje A1 heartbeat reprodukcije dok je plejer aktivan;
* oslobađa A1 sesiju otprilike 90 sekundi nakon što reprodukcija prestane;
* ponovo generiše plejlistu i EPG kada je `auto_generate` uključen, nijedan video se ne reprodukuje,
  prošlo je `refresh_hours` i nijedno drugo generisanje ne drži zaključavanje.

Pri gašenju Kodi-ja zaustavlja A1 sesiju reprodukcije.

### `lib/generator.py` (plejlista i EPG)

1. Dohvati listu kanala (paginirano) i ID-jeve profila/liste kanala.
2. Filtriraj radio, adult i nepretplaćene kanale u skladu sa podešavanjima.
3. Dohvati vodič jednom za svaki preostali kanal za konfigurisani prošli/budući prozor.
4. Gradi M3U unose sa šablonima za gledanje unazad i XMLTV programe sa `catchup-id`.
5. Grupiši kanale iz protekle nedelje emitovanja i upiši fajlove atomarno.

Filtriranje sadržaja koristi zastavicu `parentalRating.adult` kanala i ocene programa.
Ne obavlja se provera PIN-a iako profili mogu nositi `pincode`.

---

## 8. Napomene o greškama / rubnim slučajevima

* REST greške uvek koriste `{ error_code, category, message }`; HTTP status ostaje `200`.
* GraphQL greške koriste `errorCode` (hex string), lokalizovanu `message` (bugarski), `debugMessage`,
  ponekad `debugStack`, i `locations` za greške validacije.
* Dodatak hvata GraphQL greške podizanjem `errors[0].message`, osim za `stopPlayback`, gde se
  greške potiskuju.
* Neuspeh `getInitialChannelLists` tiho se vraća na `59-6`; neuspeh `getSetupSteps` bi bacio
  neobrađen izuzetak.
* Logotipi/thumbnail-i kanala su CDN URL-ovi; dimenzionisanje slika se radi na strani servera argumentima upita
  (`width`, `height`, `flavour: NORMAL|INVERTED`).
* Vrednosti `expiry` u odgovoru su hintovi za keš; dodatak ih ignoriše.
* Tokeni sesije sadrže URL-specijalne karaktere i **moraju biti URL-encoded** kada se stavljaju u query
  stringove (`Login`, `CheckToken`); telo/zaglavlja ne zahtevaju kodiranje.
* Verifikovani pokazatelji životnog veka tokena: `exp_period` 1 800 000 ms; keep-alive `sessionTimeout` 810 s.

---

## 9. Minimalna reprodukcija (bez dodatka)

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

Za Python klijenta, koristite `plugin.video.a1xploretv/lib/a1.py`:

```python
from lib.a1 import A1Client

client = A1Client(settings, state)
channels = client.get_channels()
info = client.play_channel("231")
```

`A1Client` rukuje prijavom, keep-alive-om, `SDSEVO_*` zaglavljima, greškama sesije i
registracijom uređaja.

**Nemojte** slati `Content-Type: application/json` sa praznim telom ka `Login`; parametri pripadaju
query stringu.

---

## 10. Mapa izvornog koda

| Fajl | Svrha |
|---|---|
| `plugin.video.a1xploretv/default.py` | Ulazna tačka dodatka, meni, razrešavanje reprodukcije i skraćivanje pre-rolla. |
| `plugin.video.a1xploretv/service.py` | Osvežavanje EPG-a u pozadini i heartbeat reprodukcije. |
| `plugin.video.a1xploretv/lib/a1.py` | Auth, registracija uređaja, GraphQL klijent i sesije reprodukcije. |
| `plugin.video.a1xploretv/lib/generator.py` | Generisanje M3U/XMLTV, filteri i grupisanje kanala. |
| `plugin.video.a1xploretv/lib/iptvsimple.py` | Podešavanja IPTV Simple instance. |
| `plugin.video.a1xploretv/lib/config.py` | Podrazumevane vrednosti podešavanja i mapiranje okruženja. |
| `plugin.video.a1xploretv/lib/state.py` | Trajno stanje uređaja/sesije/reprodukcije. |
| `plugin.video.a1xploretv/lib/util.py` | Pomoćnici za kompatibilnost Kodi-ja/razvoja. |
| `plugin.video.a1xploretv/resources/queries/*.graphql` | GraphQL dokumenti (pogledajte tabelu ispod). |
| `plugin.video.a1xploretv/resources/settings.xml` | Korisnička podešavanja. |
| `plugin.video.a1xploretv/addon.xml` | Zavisnosti i metapodaci dodatka. |
| `tools/generate.py` | Razvojni generator M3U/EPG. |
| `tools/regroup.py` | Offline ponovno grupisanje kanala. |
| `tools/package.py` | Graditelj zip paketa za izdanje. |

| GraphQL dokument | Operacija | Koristi ga |
|---|---|---|
| `createDevice.graphql` | mutacija `createDevice` | registracija uređaja |
| `logout.graphql` | mutacija `logout` | ponovna autentifikacija nakon registracije |
| `keepAlive.graphql` | mutacija `keepSessionAlive` | osvežavanje sesije |
| `getSetupSteps.graphql` | upit `me` → profili | bootstrap profila |
| `getInitialChannelLists.graphql` | upit `initialChannelList` | ID liste kanala |
| `getInitialChannelList.graphql` | upit `initialChannelList(profileId)` | ID liste kanala za Smart TV |
| `channelList.graphql` | upit `channelList` + EPG | dohvatanje kanala i logotipa |
| `channelGuide.graphql` | upit `channel.eventBlocks` | EPG po kanalu |
| `playChannel.graphql` | mutacija `playChannel` | reprodukcija uživo |
| `catchupEvent.graphql` | mutacija `catchupEvent` | reprodukcija unazad/od početka |
| `restartEvent.graphql` | mutacija `restartEvent` | start-over reprodukcija za Smart TV |
| `stopPlayback.graphql` | mutacija `stopPlayback` | čišćenje sesije |

API takođe izlaže `liveTV`, `myLibrary`, `home`, pregledanje foldera i mutacije
za omiljene stavke. One su gore dokumentovane radi potpunosti, ali nisu isporučene u ovom
dodatku.
