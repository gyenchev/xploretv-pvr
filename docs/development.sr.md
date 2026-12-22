> [Български](development.md) · [English](development.en.md) · [Srpski](development.sr.md)

# Razvoj i izdanja

Ovaj repozitorijum sadrži Kodi dodatak i alate koji se koriste za njegov razvoj
i pakovanje. Korisnička dokumentacija se nalazi u
[`plugin.video.a1xploretv/README.sr.md`](../plugin.video.a1xploretv/README.sr.md).
Reverzno inženjerisana A1 API referenca se nalazi u
[`a1-xploretv-api.sr.md`](a1-xploretv-api.sr.md).

## Struktura repozitorijuma

| Putanja | Namena |
|---|---|
| `plugin.video.a1xploretv/` | Kodi dodatak (plugin + servis + podešavanja). |
| `repository.gyenchev/` | Kodi repozitorijum dodatak objavljen na GitHub Pages; može da hostuje više dodataka. |
| `docs/a1-xploretv-api.sr.md` | A1 REST/GraphQL API referenca. |
| `docs/development.sr.md` | Ovaj fajl. |
| `tools/generate.py` | Generiše M3U/EPG izvan Kodi-ja. |
| `tools/regroup.py` | Ponovo računa grupe kanala iz postojećeg EPG-a. |
| `tools/package.py` | Pravi instalabilni zip dodatka. |
| `tools/repo.py` | Pravi stablo Kodi repozitorijuma za GitHub Pages. |
| `tools/i18n.py` | Proverava prevode u odnosu na stringove koje kod koristi. |
| `tests/` | Jedinični testovi standardne biblioteke za operatere i EPG izlaz. |
| `requirements.txt` | Python zavisnosti za razvojne alate. |
| `.env.example` | Šablon razvojnog okruženja. |
| `dist/` | Generisani release arhivi (ignorisani od strane git-a). |

## Podešavanje

```bash
cp .env.example .env
# uredite .env svojim A1 akreditivima; nikada ne komitujte .env
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
```

Sam dodatak čita akreditive iz Kodi podešavanja. `.env` koriste samo alati u
`tools/`.

Podrazumevano alati čuvaju svoje stanje u `.dev_state/` u korenu repozitorijuma.
Da biste ponovo koristili registraciju uređaja i sesiju stvarne Kodi instalacije,
postavite `A1_DEV_PROFILE` na taj profil dodatka:

```bash
export A1_DEV_PROFILE="$HOME/Library/Application Support/Kodi/userdata/addon_data/plugin.video.a1xploretv"
```

Ponovno korišćenje profila izbegava registraciju drugog uređaja i dostizanje
A1 ograničenja uređaja.

## Konfiguracija

Sva podešavanja dodatka mogu se pregaziti promenljivama okruženja pri pokretanju
razvojnih alata. Kompletan spisak je u `.env.example`. Najkorisnije su:

| Promenljiva | Podrazumevano | Namena |
|---|---|---|
| `A1_OPERATOR` | `bg` | A1 operator: `bg`, `bg-tv`, `rs`, `hr`, `hr-tv`, `si`, `mk`, `at`. |
| `A1_USERNAME` / `A1_PASSWORD` | prazno | A1 Xplore TV GO / Xplore TV nalog za izabranog operatora ili A1 Xplore TV Smart TV nalog za `bg-tv` / `hr-tv`. |
| `A1_DEV_PROFILE` | `.dev_state/` | Ponovo koristi Kodi profil dodatka. |
| `A1_CHANNEL_FILTER` | prazno | ID-jevi A1 kanala razdvojeni zapetom. |
| `A1_EPG_PAST_DAYS` / `A1_EPG_FUTURE_DAYS` | `7` / `2` | EPG prozor. |
| `A1_INCLUDE_RADIO` | `false` | Uključi radio kanale. |
| `A1_INCLUDE_UNSUBSCRIBED` | `false` | Uključi kanale bez pretplate. |
| `A1_ALLOW_ADULT` | `false` | Uključi sadržaj za odrasle. |
| `A1_GROUP_BY_GENRE` | `true` | Grupiši kanale po EPG sadržaju. |
| `A1_GROUP_BROAD` | `true` | Koristi široke grupe. |
| `A1_GROUP_MIN_SHARE` | `35` | Prag dominantnog vremena emitovanja. |
| `A1_REQUEST_DELAY_MS` | `100` | Pauza između EPG zahteva. |
| `A1_CATCHUP_TRIM_PREROLL` | `true` | Počni arhivu od početka programa. |
| `A1_LOGO_WHITE` | `true` | Traži bele logotipe kanala; `false` koristi A1 crne. |

Trenutno su testirani samo **A1 Xplore TV GO** u Bugarskoj i **Xplore TV** u
Srbiji. Ostali operateri su bazirani na reverznom inženjeringu i nisu provereni sa
stvarnim nalozima.

## Lokalizacija

Stringovi dodatka se nalaze u `plugin.video.a1xploretv/resources/language/`:
`resource.language.en_gb` je osnova i rezerva, `resource.language.bg_bg` je
bugarski prevod, a `resource.language.sr_rs` je srpski prevod. Kodi bira jezik
prema jeziku svog interfejsa, tako da bugarski Kodi prikazuje bugarske menije i
podešavanja, srpski Kodi prikazuje srpske, a svaki drugi jezik prikazuje
engleski.

Kod čita stringove pomoću `localized(<id>)` iz `lib/i18n.py`. Izvan Kodi-ja
(alati u `tools/`) ista funkcija vraća engleski tekst.

| Opseg | Sadržaj |
|---|---|
| `30000–30099` | Podešavanja (`resources/settings.xml`). |
| `30100–30199` | Meniji i dijaloci. |
| `30200–30299` | PVR grupe kanala. |
| `30300–30399` | Greške prikazane u dijalogu. |

`python3 tools/i18n.py` proverava da svaki korišćeni id postoji u svim jezičkim
fajlovima; CI pokreće istu proveru. Za dodavanje jezika, kopirajte
`resource.language.en_gb` u `resource.language.<lang>` i prevedite vrednosti
`msgstr`.

## Alati

### `tools/generate.py`

Generiše `playlist.m3u` i `epg.xml` bez Kodi-ja, koristeći isti generator kao
dodatak.

```bash
python3 tools/generate.py
python3 tools/generate.py --channels 231 --past-days 0 --future-days 0
```

Korisni argumenti:

- `--channels` — ID-jevi A1 kanala razdvojeni zapetom.
- `--past-days` / `--future-days` — pregazi EPG prozor.
- `--refresh-hours` — koristi se samo za beleženje intervala osvežavanja.

### `tools/regroup.py`

Ponovo računa vrednosti `group-title` u postojećem M3U iz postojećeg XMLTV
fajla. Ne poziva A1.

```bash
python3 tools/regroup.py
python3 tools/regroup.py --m3u /path/to/playlist.m3u --epg /path/to/epg.xml
```

Korisni argumenti:

- `--raw` — koristi sirove A1 žanrove umesto širokih grupa.
- `--min-share` — minimalni udeo dominantnog vremena emitovanja.
- `--fallback-group` — grupa koja se koristi kada se grupa ne može odrediti.
- `--operator` — A1 operator čija pravila za grupe važe (`bg` ima poznata pravila; ostali operateri koriste opšte grupisanje).

### `tools/package.py`

Pravi instalabilni zip. ID dodatka i verzija se čitaju iz
`plugin.video.a1xploretv/addon.xml`; razvojni ostaci (`__pycache__`, `.pyc`,
`.DS_Store`, ugnježdeni zipovi i logovi) se automatski izostavljaju.

```bash
python3 tools/package.py
# built  dist/plugin.video.a1xploretv-0.1.0.zip
# files  ...
# size   ...
# sha256 ...
```

Zip sadrži `plugin.video.a1xploretv/` u korenu, što je raspored koji Kodi
očekuje za **Install from zip file**.

### `tools/repo.py`

Pravi Kodi repozitorijum koji se servira sa `https://gyenchev.github.io/repo/`:
`addons.xml`, `addons.xml.md5`, verzionisane zipove dodataka i landing stranicu.
Servira poslednjih pet `v*` izdanja da bi **Versions** dijalog u Kodiju mogao da
instalira starije verzije. Tag na HEAD-u se pravi iz radnog stabla, starija
izdanja se izvoze iz svojih tagova; HEAD bez taga nastavlja da servira najnovije
izdanje umesto moguće zastarele verzije iz `addon.xml`. Repozitorijum dodatak ima
svoju verziju u `repository.gyenchev/addon.xml`.

```bash
python3 tools/repo.py
# site      .../build/pages
# plugin    plugin.video.a1xploretv 0.1.2 (74 files)
# versions  0.1.2, 0.1.1, 0.1.0
# repo      repository.gyenchev 1.0.0 (3 files)
```

`build/pages` je stablo sajta. Workflow **Kodi repository** ga objavljuje na
`gyenchev.github.io` preko SSH deploy ključa sačuvanog kao tajna
`USER_SITE_DEPLOY_KEY`, tako da korisnici instaliraju sa
`https://gyenchev.github.io/repo/`. Verziju ili izlazni direktorijum možete
promeniti pomoću `--version` i `--output-dir`.

Kodi podrazumevano ponovo proverava indeks repozitorijuma svaka 24 sata. GitHub
Pages ne može da pošalje `X-Kodi-Recheck-After` header koji ovo skraćuje, zato se
novo izdanje preuzima pri sledećoj zakazanoj proveri klijenta ili odmah pomoću
**Check for updates** u menadžeru dodataka.

### `tools/release.py`

Pravi isti zip, generiše release napomene iz svakog komita od prethodnog taga,
zatim taguje trenutni komit i pravi GitHub release sa priloženim zipom. Verzija
je sledeća patch/minor/major posle najnovijeg `v*` taga; pre prvog taga koristi
verziju iz `addon.xml`. Manifest unutar zipa se krpi na release verziju, a `main`
nikada ne biva izmenjen.

```bash
python3 tools/release.py --dry-run   # pravi i štampa napomene, ne objavljuje ništa
GITHUB_TOKEN=... python3 tools/release.py [--bump patch|minor|major] \
    [--draft] [--prerelease] [--overwrite]
```

`GITHUB_TOKEN` mora imati `contents: write` na repozitorijumu. Objavljivanje
odbija da zameni postojeći tag ili release osim ako je dat `--overwrite`.
Workflow u `.github/workflows/release.yml` poziva ovaj skript.

## Validacija

Pre komitovanja:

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

Pre izdanja takođe:

1. Generišite sa jednim kanalom i proverite M3U/EPG izlaz.
2. Napravite zip i pregledajte njegov sadržaj:

   ```bash
   unzip -l dist/plugin.video.a1xploretv-<version>.zip
   ```

   Prvi unos mora biti `plugin.video.a1xploretv/` i ne sme biti prisutnih cache
   fajlova.
3. Instalirajte zip na čistom Kodi profilu kada je to moguće.

## Checklist za izdanje

Izdanja se prave i objavljuju kroz **Release add-on** workflow u GitHub Actions,
koristeći ugrađeni `GITHUB_TOKEN` repozitorijuma. `main` zahteva pull request i
dozvoljava samo squash merges, tako da izmene prvo stižu na `main`; release
workflow taguje samo rezultujući komit.

1. Spojite izmene na `main` kroz squashovan pull request.
2. Otvorite **Actions → Release add-on → Run workflow**.
   - `bump` bira `patch` (podrazumevano), `minor` ili `major`, u odnosu na
     najnoviji `v*` tag.
   - `dry_run` pravi zip i štampa release napomene bez tagovanja.
   - `draft`, `prerelease` i `overwrite` su opcioni.
3. Workflow taguje trenutni `main` komit, pravi `vX.Y.Z` release, navodi svaki
   komit od prethodnog taga i otprema zip. Nikakav komit se ne gura na `main`,
   tako da pull posle nije potreban. Isti run zatim pravi Kodi repozitorijum i
   objavljuje ga na `https://gyenchev.github.io/repo/`.
4. Ako `HEAD` već ima tag, workflow štampa "nothing to release" i izlazi uspešno.
   Pokrenite **Actions → Kodi repository → Run workflow** da ponovo napravite
   Pages sajt iz najnovijeg taga.

Prvo izdanje koristi verziju iz `addon.xml` (trenutno `0.1.0`). Posle toga,
najnoviji tag je izvor istine; `addon.xml` je samo rezerva za svež repozitorijum.
Manifest zipa se krpi na release verziju tokom pravljenja.

Isti koraci rade i lokalno:

```bash
python3 tools/release.py --dry-run
GITHUB_TOKEN=... python3 tools/release.py
```

Za ponavljanje izdanja pokrenite workflow sa `overwrite=true`. On ponovo koristi
tag na `HEAD`-u i zamenjuje njegov release i asset.

## Napomene

- Održavajte A1 saobraćaj niskim. Generator preuzima listu kanala jednom i EPG
  jednom po kanalu za svaki EPG prozor; ne anketira po programu.
- Ne dodajte VOD, snimanja, podsetnike ili druge A1 funkcije u ovaj dodatak.
  Njegov obim je TV uživo, arhiva i EPG.
- Generisani fajlovi (`playlist.m3u`, `epg.xml`, `state*.json`) i `.env` su
  ignorisani od strane git-a. Nikada ne komitujte akreditive, session tokene,
  stanje uređaja ili release arhive.
- Registracija uređaja je praktično trajna. Ponovo koristite `A1_DEV_PROFILE`
  umesto pravljenja novih uređaja tokom testiranja.
