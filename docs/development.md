> [Български](development.md) · [English](development.en.md) · [Srpski](development.sr.md)

# Разработка и releases

Това хранилище съдържа добавката за Kodi и инструментите, използвани за нейната
разработка и пакетиране. Документацията за потребители се намира в
[`plugin.video.a1xploretv/README.md`](../plugin.video.a1xploretv/README.md).
Справочникът за реверсивно инженерствания A1 API е в
[`a1-xploretv-api.md`](a1-xploretv-api.md).

## Структура на хранилището

| Път | Предназначение |
|---|---|
| `plugin.video.a1xploretv/` | Добавката за Kodi (плъгин + услуга + настройки). |
| `repository.gyenchev/` | Добавка за хранилище на Kodi, публикувана на GitHub Pages; може да хоства няколко добавки. |
| `docs/a1-xploretv-api.md` | Справочник за A1 REST/GraphQL API. |
| `docs/development.md` | Този файл. |
| `tools/generate.py` | Генериране на M3U/EPG извън Kodi. |
| `tools/regroup.py` | Преизчисляване на групите канали от съществуваща електронна програма. |
| `tools/package.py` | Създаване на инсталируем zip архив на добавката. |
| `tools/repo.py` | Създаване на дървото на хранилището за Kodi за GitHub Pages. |
| `tools/i18n.py` | Проверка на преводите срещу използваните в кода текстове. |
| `tests/` | Модулни тестове със стандартната библиотека за операторите и EPG изхода. |
| `requirements.txt` | Python зависимости за инструментите за разработка. |
| `.env.example` | Шаблон за среда за разработка. |
| `dist/` | Генерирани release архиви (игнорирани от git). |

## Настройка

```bash
cp .env.example .env
# редактирайте .env с данните си за A1; никога не commit-вайте .env
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
```

Самата добавка чете данните за достъп от настройките на Kodi. `.env` се използва
само от инструментите в `tools/`.

По подразбиране инструментите пазят собственото си състояние в `.dev_state/` в
корена на хранилището. За да използвате повторно регистрацията на устройство и
сесията от реална инсталация на Kodi, задайте `A1_DEV_PROFILE` към профила на
добавката:

```bash
export A1_DEV_PROFILE="$HOME/Library/Application Support/Kodi/userdata/addon_data/plugin.video.a1xploretv"
```

Повторното използване на профила избягва регистрирането на още едно устройство и
достигането на лимита за устройства на A1.

## Конфигурация

Всички настройки на добавката могат да бъдат заменени с environment variables
при стартиране на инструментите за разработка. Вижте `.env.example` за пълния
списък. Най-полезните са:

| Променлива | По подразбиране | Предназначение |
|---|---|---|
| `A1_OPERATOR` | `bg` | A1 оператор: `bg`, `bg-tv`, `rs`, `hr`, `hr-tv`, `si`, `mk`, `at`. |
| `A1_USERNAME` / `A1_PASSWORD` | празно | Акаунт за A1 Xplore TV GO / Xplore TV за избрания оператор или за A1 Xplore TV Smart TV за `bg-tv` / `hr-tv`. |
| `A1_DEV_PROFILE` | `.dev_state/` | Повторно използване на профил на добавката в Kodi. |
| `A1_CHANNEL_FILTER` | празно | A1 channel ID-та, разделени със запетая. |
| `A1_EPG_PAST_DAYS` / `A1_EPG_FUTURE_DAYS` | `7` / `2` | Прозорец на електронната програма. |
| `A1_INCLUDE_RADIO` | `false` | Включване на радиоканали. |
| `A1_INCLUDE_UNSUBSCRIBED` | `false` | Включване на канали без абонамент. |
| `A1_ALLOW_ADULT` | `false` | Включване на съдържание за възрастни. |
| `A1_GROUP_BY_GENRE` | `true` | Групиране на каналите по съдържание от електронната програма. |
| `A1_GROUP_BROAD` | `true` | Използване на широки групи. |
| `A1_GROUP_MIN_SHARE` | `35` | Праг за доминиращо време в ефир. |
| `A1_REQUEST_DELAY_MS` | `100` | Пауза между заявките за електронна програма. |
| `A1_CATCHUP_TRIM_PREROLL` | `true` | Стартиране на архива от началото на предаването. |
| `A1_LOGO_WHITE` | `true` | Заявка за бели лога на каналите; `false` използва черните на A1. |

Към момента са тествани само **A1 Xplore TV GO** в България и **Xplore TV** в
Сърбия. Останалите оператори са базирани на реверсивно инженерство и не са проверени с
реални акаунти.

## Локализация

Текстовете на добавката са в `plugin.video.a1xploretv/resources/language/`:
`resource.language.en_gb` е основата и резервният вариант,
`resource.language.bg_bg` е българският превод, а `resource.language.sr_rs` е
сръбският превод. Kodi избира езика от езика на интерфейса си, така че
български Kodi показва български менюта и настройки, сръбски Kodi показва
сръбски, а всяка друга комбинация — английски.

В кода текст се взима с `localized(<id>)` от `lib/i18n.py`. Извън Kodi
(инструментите в `tools/`) същата функция връща английския текст.

| Диапазон | Съдържание |
|---|---|
| `30000–30099` | Настройки (`resources/settings.xml`). |
| `30100–30199` | Меню и диалози. |
| `30200–30299` | Групи на каналите в PVR. |
| `30300–30399` | Грешки, показвани в диалог. |

`python3 tools/i18n.py` проверява, че всяко използвано ID съществува във всички
езикови файлове; CI изпълнява същата проверка. За нов език копирайте
`resource.language.en_gb` като `resource.language.<lang>` и преведете
стойностите на `msgstr`.

## Инструменти

### `tools/generate.py`

Генерира `playlist.m3u` и `epg.xml` без Kodi, използвайки същия генератор като
добавката.

```bash
python3 tools/generate.py
python3 tools/generate.py --channels 231 --past-days 0 --future-days 0
```

Полезни флагове:

- `--channels` — A1 channel ID-та, разделени със запетая.
- `--past-days` / `--future-days` — заместване на прозореца на електронната
  програма.
- `--refresh-hours` — използва се само за записване на интервала за обновяване.

### `tools/regroup.py`

Преизчислява стойностите на `group-title` в съществуващ M3U от съществуващ
XMLTV файл. Не извиква A1.

```bash
python3 tools/regroup.py
python3 tools/regroup.py --m3u /path/to/playlist.m3u --epg /path/to/epg.xml
```

Полезни флагове:

- `--raw` — използване на суровите A1 жанрове вместо широките групи.
- `--min-share` — минимален дял на доминиращото време в ефир.
- `--fallback-group` — група, използвана, когато не може да бъде избрана друга.
- `--operator` — A1 оператор, чиито правила за групи важат (`bg` има известните правила; останалите оператори използват общо групиране).

### `tools/package.py`

Създава инсталируемия zip. ID-то и версията на добавката се четат от
`plugin.video.a1xploretv/addon.xml`; остатъците от разработка (`__pycache__`,
`.pyc`, `.DS_Store`, вложени zip файлове и логове) се изключват автоматично.

```bash
python3 tools/package.py
# built  dist/plugin.video.a1xploretv-0.1.0.zip
# files  ...
# size   ...
# sha256 ...
```

Zip файлът съдържа `plugin.video.a1xploretv/` в корена си — това е структурата,
която Kodi очаква за **Инсталиране от zip файл**.

### `tools/repo.py`

Създава хранилището за Kodi, което се сервира от
`https://gyenchev.github.io/repo/`: `addons.xml`, `addons.xml.md5`,
версионираните zip архиви на добавката и начална страница. Сервира последните
пет `v*` release-а, за да може диалогът **Versions** в Kodi да инсталира
по-стари версии. Tag-ът на HEAD се билдва от работното дърво, по-старите
release-и се експортират от съответните си tag-ове; при HEAD без tag
хранилището продължава да сервира последния release, вместо евентуално
остарялата версия от `addon.xml`. Добавката за хранилище има собствена версия в
`repository.gyenchev/addon.xml`.

```bash
python3 tools/repo.py
# site      .../build/pages
# plugin    plugin.video.a1xploretv 0.1.2 (74 files)
# versions  0.1.2, 0.1.1, 0.1.0
# repo      repository.gyenchev 1.0.0 (3 files)
```

`build/pages` е дървото на сайта. Workflow-ът **Kodi repository** го публикува
към потребителския сайт `gyenchev.github.io` чрез SSH deploy key, съхранен като
secret `USER_SITE_DEPLOY_KEY`, така че потребителите инсталират от
`https://gyenchev.github.io/repo/`. Заменете версията или output директорията с
`--version` и `--output-dir`.

Kodi проверява индекса на хранилището веднъж на 24 часа по подразбиране. GitHub
Pages не може да изпрати заглавката `X-Kodi-Recheck-After`, която скъсява този
интервал, така че нов release се появява при следващата планирана проверка на
клиента или веднага чрез **Check for updates** в мениджъра на добавки.

### `tools/release.py`

Създава същия zip, генерира release notes от всеки commit след предишния tag,
след което поставя tag на текущия commit и създава GitHub release с прикачен zip.
Версията е следващата patch/minor/major след последния `v*` tag; преди първия tag
се използва версията от `addon.xml`. Манифестът в zip файла се patch-ва към
release версията, а `main` никога не се променя.

```bash
python3 tools/release.py --dry-run   # build и показване на notes, без публикуване
GITHUB_TOKEN=... python3 tools/release.py [--bump patch|minor|major] \
    [--draft] [--prerelease] [--overwrite]
```

`GITHUB_TOKEN` се нуждае от `contents: write` за хранилището. Публикуването
отказва да замени съществуващ tag или release, освен ако не е зададено
`--overwrite`. Workflow-ът в `.github/workflows/release.yml` извиква този скрипт.

## Валидация

Преди commit:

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

Преди release също:

1. Генерирайте с един канал и проверете изхода M3U/EPG.
2. Създайте zip и инспектирайте съдържанието му:

   ```bash
   unzip -l dist/plugin.video.a1xploretv-<version>.zip
   ```

   Първият запис трябва да е `plugin.video.a1xploretv/` и не трябва да има cache
   файлове.
3. Инсталирайте zip файла на чист профил на Kodi, когато е възможно.

## Списък за проверка преди release

Releases се създават и публикуват от workflow-а **Release add-on** в GitHub
Actions, използвайки вградения `GITHUB_TOKEN` на хранилището. `main` изисква
pull request и позволява само squash merges, така че промените първо влизат там;
release workflow-ът само поставя tag на получения commit.

1. Слейте промените в `main` чрез squashed pull request.
2. Отворете **Actions → Release add-on → Run workflow**.
   - `bump` избира `patch` (по подразбиране), `minor` или `major` спрямо
     последния `v*` tag.
   - `dry_run` създава zip файла и показва release notes, без да поставя tag.
   - `draft`, `prerelease` и `overwrite` са по избор.
3. Workflow-ът поставя tag на текущия `main` commit, създава release `vX.Y.Z`,
   изброява всеки commit след предишния tag и качва zip файла. Към `main` не се
   push-ва commit, така че след това не е нужен pull. Същото изпълнение след това
   създава хранилището за Kodi и го публикува на
   `https://gyenchev.github.io/repo/`.
4. Ако `HEAD` вече има tag, workflow-ът отпечатва „nothing to release“ и
   завършва успешно. Изпълнете **Actions → Kodi repository → Run workflow**, за да
   пресъздадете сайта на Pages от последния tag.

Първият release използва версията от `addon.xml` (в момента `0.1.0`). След това
последният tag е източникът на истината; `addon.xml` е само fallback за ново
хранилище. Манифестът в zip файла се patch-ва към release версията по време на
build.

Същите стъпки работят и локално:

```bash
python3 tools/release.py --dry-run
GITHUB_TOKEN=... python3 tools/release.py
```

За повторно release изпълнете workflow-а с `overwrite=true`. Той използва отново
tag-а на `HEAD` и заменя неговия release и asset.

## Бележки

- Поддържайте ниски нивата на трафик към A1. Генераторът изтегля списъка с
  канали веднъж и електронната програма веднъж на канал за всеки прозорец; не
  прави заявки за всяко предаване.
- Не добавяйте VOD, записи, напомняния или други функции на A1 към тази добавка.
  Обхватът ѝ е телевизия на живо, архив и електронна програма.
- Генерираните файлове (`playlist.m3u`, `epg.xml`, `state*.json`) и `.env` са
  игнорирани от git. Никога не commit-вайте данни за достъп, токени за сесии,
  състояние на устройство или release архиви.
- Регистрацията на устройство е на практика постоянна. Използвайте повторно
  `A1_DEV_PROFILE` вместо да създавате нови устройства при тестване.
