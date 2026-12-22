> [Български](a1-xploretv-api.md) · [English](a1-xploretv-api.en.md) · [Srpski](a1-xploretv-api.sr.md)

# Справочник за API на A1 Xplore TV

Създаден чрез реверсивно инженерство на услугата A1 Xplore TV GO / Xplore TV и проверен с реални заявки
към продукционната услуга. Този документ описва услугата A1; бележките по
реализацията описват как неофициалната добавка в това хранилище я използва.

## Накратко

* **Удостоверяване** = две REST крайни точки (`Login`, `CheckToken`) на порт 8843, параметрите се подават в query string.
  Обвързаното с устройство влизане връща `user_id` + `token`; UUID, генериран от клиента, е идентификаторът на устройството.
* **Всичко останало** = една GraphQL крайна точка на порт 8443, удостоверявана с три хедъра:
  `SDSEVO_USER_ID`, `SDSEVO_DEVICE_ID`, `SDSEVO_SESSION_ID`.
* **Първоначално зареждане** = `me.household.profiles.items[0].id` → `profileId`; `initialChannelList.id` →
  идентификатор на списъка с канали (`59-6`).
* **Възпроизвеждане** = мутация (`playChannel` / `catchupEvent`) връща краткоживущ DASH MPD URL плюс
  идентификатор на сесия; заявките за лиценз към Widevine отиват към прокси, адресирано чрез `base64(device_id)`.
* **Не е реализирано в тази добавка:** възпроизвеждане на VOD, записи, напомняния, любими и работа с PIN.
  API операциите за тези функции са документирани само за пълнота.

---

## 1. Хостове / крайни точки

| Предназначение | Метод | URL |
|---|---|---|
| Влизане / проверка на токен (REST фасада) | `POST` / `GET` | `https://web.a1xploretv.bg:8843/ext_dev_facade/auth/{Login,CheckToken}` |
| GraphQL за съдържание | `POST` | `https://web.a1xploretv.bg:8443/sdsmiddleware/Mtel/graphql/4.0` |
| Heartbeat при възпроизвеждане | `GET` | `https://web.a1xploretv.bg:8843/ext_dev_facade/assetMgmt/MediaSessionHB?...` |
| Прокси за лицензи Widevine | `POST` | `https://wvps.a1xploretv.bg:8063/?deviceId=<base64(uuid)>` |

Всички хостове използват TLS. Услугата е middleware „SDS Evolution“ на Zappware (`sdsmiddleware-Mtel`,
сървърен хедър `Comms-Server/1.0`).

> **Други оператори:** същият API се използва от другите услуги A1 Xplore TV с различни хостове и пътища на middleware:
>
> | Оператор | Хост за auth / heartbeat | Път на GraphQL middleware | Widevine прокси |
> |---|---|---|---|
> | `bg` | `web.a1xploretv.bg` | `Mtel` | `wvps.a1xploretv.bg:8063` |
> | `rs` | `web.xploretv.rs` | `A1_Serbia` | `wvps.a1xploretv.bg:8063` |
> | `hr` | `sdsottprod.a1.hr` | `Vipnet` | `vipottvmxdrmwv.vip.hr` |
> | `si` | `web.xploretv.si` | `A1_Slovenia` | `wvps.a1xploretv.bg:8063` |
> | `mk` | `xploretv.mk` | `A1_Macedonia` | `vipottvmxdrmwv.vip.hr` |
> | `at` | `sdsevowebott.xploretv.at` | `A1` | `widevine.xploretv.at:8063` |
>
> **A1 Xplore TV Smart TV (`bg-tv`, `hr-tv`):** същият auth и GraphQL API се използва на хостовете `stvweb`:
> `stvweb.a1xploretv.bg` (път `Mtel`, Widevine `wvps.a1xploretv.bg:8063`) и
> `stvweb.a1xploretv.hr` (път `Vipnet`, Widevine `vipottvmxdrmwv.vip.hr`). Smart TV входът добавя `refr=true` за
> влизане с устройство и `refr=false` за регистрация, регистрира с тип устройство `SMART_TV_ANDROID_TV`,
> изпраща `Zappware-User-Agent: SMART_TV_ANDROID_TV/9` и използва `restartEvent` за start-over
> възпроизвеждане в допълнение към `catchupEvent`.

> **Статус на проверка:** към момента са тествани само **A1 Xplore TV GO** в
> България и **Xplore TV** в Сърбия. Останалите оператори са базирани на
> реверсивно инженерство и не са проверени с реални акаунти.

---

## 2. Идентичности и запазено състояние

| Стойност | Откъде идва | Пример / формат |
|---|---|---|
| `username` / `password` | настройки на добавката (`.env` за инструментите за разработка) | имейл + парола |
| `device_id` | **UUID v4, генериран от клиента** | `00000000-0000-4000-8000-000000000000` |
| `user_id` | отговор на `Login` | `1000001` (цяло число, но се използва като низ) |
| `session_id` | поле `token` в отговора на `Login` | непрозрачен низ, подобен на base64, съдържащ `\|` и `=` |
| `profile_id` | `getSetupSteps` → `me.household.profiles.items[0].id` | `100000` |
| `playback_session_id` | информация за възпроизвеждане от `playChannel` / `catchupEvent` | `EXAMPLE_SESSION_ID` |

Тази добавка ги запазва във файла за състояние на активния оператор (по един
`state*.json` файл за оператор, например `state.json` за `bg` и `state-rs.json`
за `rs`) в профилната директория на Kodi:
`user_id`, `session_id`, `device_id`, `profile_id`, `channel_list_id`, `timeout`,
`playback_session_id`, `playback_kind`, `playback_start_offset` и `auth_cookies`.

`timeout` се пази като **абсолютна Unix епоха в секунди**, в която сесията трябва да бъде обновена
(`now + sessionTimeout` от `keepSessionAlive`).

Настройките, свързани с API, са `username`, `password`, `device_name`, `device_type`,
`max_bandwidth` и `allow_adult`. Вижте
[`plugin.video.a1xploretv/README.md`](../plugin.video.a1xploretv/README.md) за
пълния справочник на настройките.

---

## 3. Процес на удостоверяване (REST фасада)

### 3.1 Влизане

```
POST https://web.a1xploretv.bg:8843/ext_dev_facade/auth/Login?devId=<uuid>&user=<email>&pwd=<password>&rqT=true
Content-Type: application/json
(empty body)
```

**Всички параметри се подават в query string, а не в тялото.** Тялото е празно. `rqT=true` заявява
токен. По време на регистрация на устройство `devId` може да е празен низ.

`Login` също задава HTTP бисквитка:

```
Set-Cookie: webfw-1-auth=<token-like-value>; Path=/; Max-Age=1800
```

Успех (`HTTP 200`):

```json
{
  "device_id": "00000000-0000-4000-8000-000000000000",
  "user_id": 1000001,
  "exp_period": 1800000,
  "token": "<opaque-token-with-base64-characters-and-pipes>"
}
```

`exp_period` е в милисекунди (1 800 000 = 30 min). Върнатият `token` е
`SDSEVO_SESSION_ID`, използван за GraphQL.

Неуспехът също е **HTTP 200** с JSON обект за грешка:

```json
{
  "error_code": "errClDevNotFound",
  "category": "DeviceManagement",
  "message": "ClientDevice not found."
}
```

Известни стойности на `error_code`, използвани от добавката:

| `error_code` | Значение / обработка |
|---|---|
| `errClDevNotFound` | UUID на устройството е неизвестен → регистрирайте устройството |
| `errHoushNotEnabled` | домакинството/устройството не е активирано → регистрирайте устройството |
| `errExpiredSecToken` | токенът е изтекъл → влезте отново |
| `errSecTokenCustom` | токенът е невалиден → влезте отново |

### 3.2 Регистрация на устройство

1. `Login?devId=<new-uuid>...` → `errClDevNotFound`.
2. `Login?devId=...` **с празен `devId`** → връща `token` в *режим на регистрация* + `user_id`
   (`device_id` е `""`).
3. Извикайте GraphQL `createDevice` с токена за регистрация.
4. Ако отговорът съдържа `reauthenticate: true` (както се наблюдава), извикайте `logout`, след което отново `Login`
   с истинския `devId=<uuid>`, за да получите токен, обвързан с устройството. Ако е `false`, добавката запазва
   токена в режим на регистрация.

`createDevice` (GraphQL):

```graphql
mutation createDevice($input: CreateDeviceInput!) {
  createDevice(input: $input) { success reauthenticate }
}
```

Променливи:

```json
{
  "input": {
    "clientGeneratedDeviceId": "00000000-0000-4000-8000-000000000000",
    "deviceType": "LINUX",
    "name": "KodiPVR (living-room-kodi)"
  }
}
```

`CreateDeviceInput` (схема): `clientGeneratedDeviceId: String!`, `deviceType: DeviceType!`,
`name: String!`, `languageId: ID` (незадължително).
`DeviceType` включва `LINUX`, `ANDROID_STB`, `ANDROID_PHONE`, `IOS_PHONE`, `MACOS`, `WINDOWS_PC`, …
`name` идва от настройката `device_name` на добавката; когато е празна,
добавката генерира `KodiPVR (<hostname>)` или `KodiPVR (<IP address>)`.
`deviceType` идва от `device_type` (по подразбиране `LINUX`).

Отговор:

```json
{ "data": { "createDevice": { "success": true, "reauthenticate": true,
  "__typename": "CreateDevicePayload" } } }
```

По-късно устройството може да бъде изтрито с `deleteDevice(input: {id})`; резултатът е
`{ household { id maxNumberOfUnmanagedDevices } }`. Наблюдаван лимит за домакинството:
`maxNumberOfUnmanagedDevices: 5`.

### 3.3 Проверка на токен

```
GET https://web.a1xploretv.bg:8843/ext_dev_facade/auth/CheckToken?devId=<uuid>&token=<urlencoded-token>&apply=true
Content-Type: application/json
```

Токенът **трябва да е URL-кодиран** (съдържа `|`, `+`, `/`, `=`). Добавката използва
`urllib.parse.urlencode`, така че това се обработва автоматично.

Успех:

```json
{ "status": "OK" }
```

Неуспехът връща стандартния обект `{ "error_code", "category", "message" }`.
Добавката извиква това само когато `now > timeout`; при четирите кода за грешка по-горе тя се удостоверява наново.

### 3.4 Поддържане на сесията активна

`keepSessionAlive` е GraphQL мутация без променливи:

```graphql
mutation keepAlive { keepSessionAlive { sessionTimeout } }
```

```json
{ "data": { "keepSessionAlive": { "sessionTimeout": 810 } } }
```

`sessionTimeout` е в секунди. Добавката запазва `now + sessionTimeout` и извиква
`keepSessionAlive` само когато това време е изтекло. `CheckToken` и `keepSessionAlive` се използват и двете в
едно изпълнение: първо `CheckToken`, после `keepSessionAlive`, ако запазеният таймаут е изтекъл.

### 3.5 Изход

```graphql
mutation logout { logout }
```

```json
{ "data": { "logout": true } }
```

Забележка: при нашия тест вече издаден токен продължи да работи кратко след `logout`; считайте живота
на токена за контролиран от сървъра.

---

## 4. GraphQL обвивка

```
POST https://web.a1xploretv.bg:8443/sdsmiddleware/Mtel/graphql/4.0
Content-Type: application/json
Accept: application/json
SDSEVO_USER_ID: <user_id>
SDSEVO_DEVICE_ID: <device UUID>
SDSEVO_SESSION_ID: <token>
```

Тяло:

```json
{ "query": "...graphql document...", "variables": { } }
```

Трите хедъра `SDSEVO_*` са **задължителни**. Без тях:

```
HTTP 401
{"data":null,"errors":[{"errorCode":"0x01000001",
  "message":"КОД: 0000 -> Неочаквана грешка.",
  "debugMessage":"No device id was supplied for authentication against the SDS Evolution backend."}]}
```

Грешките на GraphQL/сесията обикновено идват с **HTTP 200** и масив `errors`:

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

Грешките при валидация (`0x01010002`) включват `locations` и `debugMessage` от вида на
`Validation error of type FieldUndefined: Field 'success' in type 'DeleteDevicePayload' is undefined`.
Добавката не проверява HTTP статуса; тя парсва JSON и предизвиква изключение с `errors[0].message`.

Отговорите следват формата в стил Relay: всеки възел обикновено носи `__typename`, `id`, `expiry`
(интерфейс `Cacheable`). Списъците са връзки (connections) с `edges { cursor node }`, `pageInfo`, `totalCount`.

Всички стойности Date/DateTime са ISO-8601 низове в UTC (`2026-11-19T19:00:00Z`), с изключение на `expiry`, който
обикновено е `YYYY-MM-DD`. Тази добавка записва времената в XMLTV в UTC; Kodi ги показва
в локалната часова зона.

---

## 5. Справочник на операциите

Всяка операция за съдържание по-долу е изпълнена успешно срещу продукционната среда.

### 5.1 Първоначално зареждане: профил / домакинство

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

Променливи: няма.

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

Добавката просто взема **първия** профил (`items[0].id`) и го използва навсякъде като `profileId`.

### 5.2 Първоначален списък с канали

`resources/queries/getInitialChannelLists.graphql`

```graphql
query getInitialChannelLists { initialChannelList { id expiry } }
```

```json
{ "data": { "initialChannelList": { "id": "59-6", "expiry": "2026-11-19T21:11:02Z" } } }
```

Добавката се връща към твърдо зададено `"59-6"`. Този идентификатор е необходим за `channelList` и `liveTV`.

### 5.3 Списък с канали за телевизия на живо

`liveTV.graphql` (не е включен в пакета)

Променливи:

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

Ключова част от документа:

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

`nowPlayingEventFragment` добавя `title start end blackout startOverTVBeforeTime
startOverTVAfterTime`, `thumbnail {url}`, `parentalRating {title description rank adult}`,
`backgroundImage {url}`, `entitlements` и `metadata` (полета title/originalTitle/short/full description,
genre, seriesInfo, episodeInfo, actors, directors, ratings).

Реален отговор (съкратен):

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

### 5.4 Пълен списък с канали (за телевизионната програма)

`resources/queries/channelList.graphql`

Променливи: като при `liveTV`, но `firstChannels: 1000`, `after: null`. Документът заявява
`logo` с `width/height/flavour` и `currentEvent`, плюс същия `nowPlayingEventFragment`.

Формата на отговора е идентична с тази на `liveTV` (`data.channelList.channels.edges[].node`).

### 5.5 Електронна програма (EPG) за един канал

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

Заявката дава псевдоним `events` на `eventBlocks` и връща **списък от каталожни блокове**:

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

`timeslotDurations: [86400]` означава един 24-часов блок. Върнатият блок започва от
следващата пълна граница на EPG (например 20:00Z, когато е заявено в 19:11Z). Тази добавка
изравнява всички върнати блокове по ред и премахва дублиращите се идентификатори на събития.

Съкратен отговор:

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

За архив (минали дни) добавката извиква същата заявка с
`startDate = utcnow() - days` и увеличава `days` за записа „<<“.

### 5.6 Стартиране на възпроизвеждане на живо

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

Променливи:

```json
{ "input": { "channelId": "231", "replaceSessionId": null } }
```

`PlayChannelInput`: `channelId: ID!`, `replaceSessionId: ID`, `streamingNetworkIpAddress: String`.

Реален отговор:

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

Пълният интерфейс `PlaybackInfo` също предоставя `deliveryKind`
(`DASH`/`HLS`/`MULTICAST`/`HTTP`/…), `playbackRestrictions {message}` и `rtspHeaders`;
тази добавка не ги заявява. Заявката за heartbeat включва `adId=59` (непрозрачен
идентификатор от бекенда). Фоновата услуга изпраща heartbeat на интервала,
върнат от A1, докато Kodi възпроизвежда.

Heartbeat крайна точка се удостоверява с бисквитките от `Login` и
`playChannel` (`webfw-1-auth` и `BearerToken`), а не само с `SDSEVO_*`
заглавки. Добавката пази тези бисквитки във файла за състояние на активния
оператор, за да може отделният процес на фоновата услуга да изпраща heartbeat.

### 5.7 Стартиране на възпроизвеждане от архив / отначало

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

Променливи:

```json
{ "input": { "eventId": "27680230", "replaceSessionId": null } }
```

`CatchupEventInput`: `eventId: ID!`, `replaceSessionId: ID`, `streamingNetworkIpAddress: String`.

Реален отговор:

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

`streamStart`/`streamEnd` очертават действителния наличен прозорец на записа. Добавката
използва `startOverTVBeforeTime`, за да отреже предварително добавеното начало (pre-roll), и `streamStart`/`streamEnd`, за
да изчисли общата продължителност за точката за продължаване в Kodi. `startOverTVAfterTime` се
игнорира.

### 5.8 Спиране на възпроизвеждането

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

Тази добавка извиква това (като игнорира грешки) преди стартиране на нов поток, когато
`stop_previous_session` е включена, както и при спиране на възпроизвеждането или изход от Kodi, използвайки
`playback_session_id`, запазен във файла за състояние на активния оператор.

### 5.9 Моята библиотека / любими / продължаване на гледането

`myLibrary.graphql` (не е включен в пакета)

Най-горно ниво:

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

Примерни променливи:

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

Реален (съкратен) отговор:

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

Клиент, който консумира този отговор, обхожда
`myLibrary.folders.edges[].node.firstItems.edges[].node`, приема, че всеки възел е
`Event` с `channel`, `start`, `end`, `eventMetadata`, и може да го възпроизведе чрез `catchupEvent`.
`ContentItem` е **union** (`Event | NetworkRecording | Series | Channel | ChannelProduct |
VODFolder | VODAsset | VODProduct | VODSeries | ProductBundle`), така че другите типове папки биха изисквали
отделна обработка. Самият `getFolderById.graphql` обработва само `VODFolder`, `VODAsset`,
`VODProduct`, `VODSeries`, `Series`, `NetworkRecording` и `Event`.

Бележки от реалния отговор:

* Връзката за *списъка* с папки върна `totalCount: null`, докато вложеният `firstItems.totalCount` беше
  попълнен; `hasNextPage`/`endCursor` са надеждните сигнали за странициране. При `firstFolders: 5`
  началният списък отчете `hasNextPage: true`.
* `myLibrary.graphql` избира само `bookmark` и `recordings` под `personalInfo`, така че
  `favourited` **не** се връща там (връща се от резултатите на favourite/unfavourite).
* `eventMetadata` се избира за елементи `Event` в `myLibrary.graphql`, но не и в
  `getFolderById.graphql` — проверете фрагмента, преди да приемете кои полета съществуват.

### 5.10 Начални редове / VOD редове

`home.graphql` (не е включен в пакета)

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

Променливи:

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

Тази добавка не реализира разглеждане или възпроизвеждане на VOD. Операциите в този
раздел са документирани само за пълнота.

### 5.11 Съдържание на папка

`getFolderById.graphql` (не е включен в пакета)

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

Връща `data.contentFolder` с `id title kind refreshAt`, връзки `firstItems` / `lastItems`.
`node` е union `ContentItem`; заявката избира полета за всеки конкретен тип чрез inline фрагменти.
Реален пример за VODAsset:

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

За актив под наем/покупка `entitlements.items[]` би съдържал
`{ id, playbackAvailableUntil }`, което е точно това, което `playVODAsset` изисква.

### 5.12 Добавяне / премахване от любими

Тази добавка не реализира любими. API мутацията е:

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

Променливи:

```json
{
  "input": { "itemId": 27680230, "profileId": 100000, "itemKind": "EVENT" },
  "profileId": 100000
}
```

Отговор:

```json
{ "data": { "favouriteItem": { "item": {
  "__typename": "Event", "id": "27680230", "title": "100% будни",
  "personalEventInfo": { "favourited": true }
} } } }
```

`unfavouriteItem` / `UnfavouriteItemInput` има същата форма и връща `favourited: false`.
`FavouritableItemKind`: `EVENT`, `NETWORK_RECORDING`, `VOD_ASSET`, `VOD_PRODUCT`.

> `profileId` трябва да се подаде два пъти: вътре в `input` и като отделна променлива за вложения
> избор на `personalInfo`.

### 5.13 Други мутации, поддържани от схемата

GraphQL схемата на A1 е достъпна като пълен introspection дъмп в стил sgqlc. Коренът
на мутациите (`Nexx4Mutations`) има, наред с други:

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

Свързани форми на входните данни (всички идентификатори са от тип `ID`):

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

Двойката заявка/мутация `restartEvent` съществува, но **не се използва** от добавката; архивът и
повторното стартиране минават през `catchupEvent`.

Коренът на заявките (`Nexx4Queries`) предоставя:
`me`, `household`, `checkPincode`, `initialChannelList`, `channelLists`, `channelList`, `channel`,
`channels`, `recommendedReplayChannels`, `event`, `series`, `channelProducts`, `upsellProducts`,
`recordings`, `recording`, `recordingQuota`, `reminders`, `myLibrary`, `myLibraryHeader`,
`playChannel`, `restartEvent`, `catchupEvent`, `pauseLiveEvent`, `playRecording`, `genres`,
`recommendationRows`, `recommendationGrid`, `homeRows`, `homeHeader`, `searchRows`,
`vodRootContentFolderList`, `contentFolderList`, `contentFolder`, `vodFolder`, `vodAsset`,
`vodProduct`, `vodSeries`, `vodProducts`, `resourceBundles`, `searchKeywords`, `trendingSearches`,
`search`, `versionInfo`, `messages`.

---

## 6. Подробности за възпроизвеждането (DASH + Widevine)

Добавката никога не изгражда манифест сама; тя възпроизвежда `playbackInfo.url` точно както е върнат.
Този URL е **HTTPS DASH MPD** с краткоживущ токен в query string:

```
https://edg-http-ss12-1.a1xploretv.bg:443/session/<uuid>$h1.0$default/.../__op/drm-dash/__f/manifest.mpd?token=<token>
```

Конфигурация на Kodi/inputstream.adaptive (`do_play()` в `default.py`):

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

При архив предварително добавеното начало се отрязва с точка за продължаване в Kodi
(`InfoTagVideo.setResumePoint`), а не със свойство `StartOffset`. Kodi не
копира `StartOffset` от разрешен елемент на добавката.

И така, проксито за лицензи Widevine очаква:

* параметър `deviceId` в заявката = **base64 на генерирания от клиента UUID низ на устройството**
* тялото на заявката е суровото предизвикателство за лиценз (`R{SSM}`: сурова заявка / съобщение от сървъра)
* добавката не задава допълнителни хедъри.

Жизнен цикъл на сесията за възпроизвеждане в тази добавка:

1. Преди `playChannel` / `catchupEvent` спрете запазения `playback_session_id`, когато
   е включена `stop_previous_session` (грешките се игнорират).
2. Извикайте `playChannel` / `catchupEvent`.
3. Запазете `playbackInfo.sessionId`, URL-а/интервала за heartbeat, вида възпроизвеждане и
   `startOverTVBeforeTime` във файла за състояние на активния оператор.
4. Подайте URL-а на манифеста на Kodi чрез `xbmcplugin.setResolvedUrl`.
5. Докато Kodi възпроизвежда, фоновата услуга изпраща heartbeat на интервала,
   върнат от A1, с хедърите за удостоверяване, когато `includeAuthHeaders` е true.
6. Около 90 секунди след спиране на възпроизвеждането или при изход от Kodi услугата извиква
   `stopPlayback({sessionId})`. Три неуспешни heartbeat-а също освобождават сесията.

Ако A1 върне `0x02000704` (`errHhConcSessLimit`), добавката спира собствената си запазена
сесия и опитва отново веднъж. Тя не може да спре сесия на чуждо устройство.

### Начален сегмент при архив

A1 добавя padding към записа от архива с `startOverTVBeforeTime` (обикновено 300 секунди). Добавката
задава точка за продължаване в Kodi в началото на предаването, така че възпроизвеждането да започне от
предаването, а не от добавеното начало. Общата продължителност за точката за продължаване идва
от `streamStart`/`streamEnd`. Така последователните предавания от архива се съединяват в рамките на един
DASH сегмент, вместо да се възпроизвежда краят на предишното предаване.

---

## 7. Управляващ поток на добавката

### `default.py` (входна точка на добавката)

Приставката се извиква или за възпроизвеждане, или за своето меню:

1. Извлича `channel_id` или `event_id` от URL адреса на добавката.
2. Път за възпроизвеждане:
   * извиква `A1Client.catchup_event()` или `A1Client.play_channel()`;
   * `ensure_session()` използва отново запазената сесия, изпраща keep-alive, когато тя е
     на път да изтече, или влиза отново;
   * при `errClDevNotFound` / `errHoushNotEnabled` регистрира ново устройство и влиза;
   * изгражда `inputstream.adaptive` ListItem с URL-а за лиценз на Widevine и
     незадължителния `max_bandwidth`;
   * при архив задава точката за продължаване, която отрязва предварително добавеното начало;
   * връща елемента с `xbmcplugin.setResolvedUrl()`.
3. Път за менюто: генерира плейлист/EPG, конфигурира IPTV Simple, показва състоянието на акаунта или
   отваря настройките.

### `service.py` (фонова услуга)

На всеки 30 секунди:

* изпраща heartbeat за възпроизвеждане към A1, докато има активен плейър;
* освобождава сесията в A1 около 90 секунди след спиране на възпроизвеждането;
* генерира наново плейлиста и EPG, когато `auto_generate` е включен, не се възпроизвежда видео,
  изтекли са `refresh_hours` и никоя друга генерация не държи ключалката.

При изключване на Kodi тя спира сесията за възпроизвеждане в A1.

### `lib/generator.py` (плейлист и EPG)

1. Извлича списъка с канали (по страници) и идентификаторите на профила/списъка с канали.
2. Филтрира радиоканалите, каналите за възрастни и неабонираните канали според настройките.
3. Извлича електронната програма веднъж за всеки останал канал за конфигурирания минал/бъдещ период.
4. Изгражда M3U записи с шаблони за архив и XMLTV предавания с `catchup-id`.
5. Групира канали според ефирното време от изминалата седмица и записва файловете атомарно.

Филтрирането на съдържание използва флага `parentalRating.adult` на канала и рейтингите на
предаванията. Не се извършва проверка на PIN, въпреки че профилите може да имат `pincode`.

---

## 8. Бележки за грешки / гранични случаи

* REST грешките винаги използват `{ error_code, category, message }`; HTTP статусът остава `200`.
* GraphQL грешките използват `errorCode` (hex низ), локализиран `message` (на български), `debugMessage`,
  понякога `debugStack` и `locations` при грешки във валидацията.
* Добавката прихваща GraphQL грешките, като хвърля `errors[0].message`, с изключение на `stopPlayback`, където
  грешките се потискат.
* Неуспех на `getInitialChannelLists` тихо се връща към `59-6`; неуспех на `getSetupSteps` би хвърлил
  необработено изключение.
* Логатата/миниатюрите на каналите са CDN URL-и; оразмеряването на изображенията се извършва от сървъра чрез аргументи
  на заявката (`width`, `height`, `flavour: NORMAL|INVERTED`).
* Стойностите `expiry` в отговора са подсказки за кеша; добавката ги игнорира.
* Токените за сесия съдържат специални за URL символи и **трябва да са URL-кодирани**, когато се поставят в query
  низове (`Login`, `CheckToken`); тялото/хедърите не се нуждаят от кодиране.
* Проверени индикатори за живота на токена: `exp_period` 1 800 000 ms; keep-alive `sessionTimeout` 810 s.

---

## 9. Минимално възпроизвеждане (без добавка)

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

За Python клиент използвайте `plugin.video.a1xploretv/lib/a1.py`:

```python
from lib.a1 import A1Client

client = A1Client(settings, state)
channels = client.get_channels()
info = client.play_channel("231")
```

`A1Client` се грижи за влизането, keep-alive, хедърите `SDSEVO_*`, грешките на сесията и
регистрацията на устройство.

**Не** изпращайте `Content-Type: application/json` с празно тяло към `Login`; параметрите принадлежат
в query string.

---

## 10. Карта на изходния код

| Файл | Предназначение |
|---|---|
| `plugin.video.a1xploretv/default.py` | Входна точка на добавката, меню, разрешаване на възпроизвеждането и отрязване на предварително добавеното начало. |
| `plugin.video.a1xploretv/service.py` | Фоново обновяване на EPG и heartbeat при възпроизвеждане. |
| `plugin.video.a1xploretv/lib/a1.py` | Удостоверяване, регистрация на устройство, GraphQL клиент и сесии за възпроизвеждане. |
| `plugin.video.a1xploretv/lib/generator.py` | Генериране на M3U/XMLTV, филтри и групиране на канали. |
| `plugin.video.a1xploretv/lib/iptvsimple.py` | Настройки на инстанцията на IPTV Simple. |
| `plugin.video.a1xploretv/lib/config.py` | Стойности по подразбиране на настройките и съответствие с променливите на средата. |
| `plugin.video.a1xploretv/lib/state.py` | Трайно състояние на устройството/сесията/възпроизвеждането. |
| `plugin.video.a1xploretv/lib/util.py` | Помощни функции за съвместимост с Kodi и средата за разработка. |
| `plugin.video.a1xploretv/resources/queries/*.graphql` | GraphQL документи (вижте таблицата по-долу). |
| `plugin.video.a1xploretv/resources/settings.xml` | Настройки, видими за потребителя. |
| `plugin.video.a1xploretv/addon.xml` | Зависимости и метаданни на добавката. |
| `tools/generate.py` | Генератор на M3U/EPG за разработка. |
| `tools/regroup.py` | Офлайн прегрупиране на канали. |
| `tools/package.py` | Изграждане на zip за release. |

| GraphQL документ | Операция | Използван от |
|---|---|---|
| `createDevice.graphql` | mutation `createDevice` | регистрация на устройство |
| `logout.graphql` | mutation `logout` | повторно удостоверяване след регистрация |
| `keepAlive.graphql` | mutation `keepSessionAlive` | обновяване на сесията |
| `getSetupSteps.graphql` | query `me` → profiles | първоначално зареждане на профил |
| `getInitialChannelLists.graphql` | query `initialChannelList` | идентификатор на списъка с канали |
| `getInitialChannelList.graphql` | query `initialChannelList(profileId)` | идентификатор на списъка с канали за Smart TV |
| `channelList.graphql` | query `channelList` + EPG | извличане на канали и лога |
| `channelGuide.graphql` | query `channel.eventBlocks` | EPG за канал |
| `playChannel.graphql` | mutation `playChannel` | възпроизвеждане на живо |
| `catchupEvent.graphql` | mutation `catchupEvent` | възпроизвеждане от архив/отначало |
| `restartEvent.graphql` | mutation `restartEvent` | start-over възпроизвеждане за Smart TV |
| `stopPlayback.graphql` | mutation `stopPlayback` | почистване на сесия |

API предоставя също `liveTV`, `myLibrary`, `home`, разглеждане на папки и мутации за любими.
Те са документирани по-горе за пълнота, но не са включени в тази
добавка.
