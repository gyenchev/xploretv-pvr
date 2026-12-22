> [Български](README.md) · [English](README.en.md) · [Srpski](README.sr.md)

# A1 Xplore TV za Kodi PVR

> **Nije zvaničan A1 dodatak.** Ovo je nezvaničan projekat razvijen uz pomoć
> veštačke inteligencije. Sva prava na sadržaj, kanale i program ostaju kod A1.
> Dodatak ne obezbeđuje niti redistribuira sadržaj; potrebna vam je sopstvena
> pretplata na **A1 Xplore TV GO** u Bugarskoj ili na A1 **Xplore TV** u Srbiji
> (lokalni ekvivalent usluge Xplore TV GO).

Nezvaničan Kodi dodatak koji pretvara pretplatu na **A1 Xplore TV GO** u
Bugarskoj ili na **Xplore TV** u Srbiji u normalan PVR izvor preko
**PVR IPTV Simple Client**.

> **Nazivi usluga:** u Bugarskoj su **A1 Xplore TV** (TV preko Smart Box-a) i
> **A1 Xplore TV GO** (onlajn i mobilna televizija) dve različite usluge. Ovaj
> dodatak radi samo sa **A1 Xplore TV GO**. U Srbiji je ekvivalentna usluga A1-ov
> **Xplore TV** (paketi **Xplore TV** i **Xplore TV Plus**) i ne zove se
> Xplore TV GO.

Napravio sam ovaj dodatak za ličnu upotrebu. Objavljen je takav kakav jeste,
bez podrške i garancije, u slučaju da nekome bude koristan.

Dodatak:

- prijavljuje se na A1 Xplore TV API uz registrovanje posebnog uređaja;
- generiše `playlist.m3u` i `epg.xml` u Kodi profilu;
- razrešava reprodukciju uživo i arhivske reprodukcije preko `plugin://` URL-ova,
  ostavljajući Widevine DASH reprodukciju u Kodi-jevom `inputstream.adaptive`;
- upisuje podešavanja instance IPTV Simple Client-a;
- osvežava plejlistu i EPG iz pozadinske usluge.

Obim: **samo TV uživo, arhiva/odloženo gledanje i EPG**. Ne postoji podrška za
VOD, snimanje u oblaku, podsetnike ili omiljene.

## Instalacija

### Iz Kodi repozitorijuma

Najlakši način je da dodate repozitorijum kao izvor u File manager:

1. U Kodiju: **Settings → File manager → Add source**.
2. Unesite `https://gyenchev.github.io/repo/` i dajte mu ime `Gyenchev`.
3. Otvorite **Add-ons → Install from zip file → Gyenchev →
   `repository.gyenchev.zip`**.
4. Otvorite **Add-ons → Install from repository → Gyenchev Repository →
   Video add-ons** i instalirajte **A1 Xplore TV PVR**. Ažuriranja stižu preko
   ovog repozitorijuma, koji čuva poslednjih pet izdanja, tako da opcija
   **Versions** u dijalogu sa informacijama o dodatku može da instalira starije
   verzije.

Možete i da preuzmete [`repository.gyenchev.zip`](https://gyenchev.github.io/repo/repository.gyenchev.zip)
i instalirate ga pomoću **Add-ons → Install from zip file**.

Nakon instalacije dodatka:

1. Otvorite podešavanja dodatka i unesite svoje A1 korisničko ime i lozinku.
2. Pokrenite dodatak i izaberite **Generate playlist & EPG now**.
3. Izaberite **Configure IPTV Simple Client**. Time se pravi posebna instanca
   `A1 Xplore TV`, omogućava PVR IPTV Simple Client i ponovo ga učitava.
4. Ponovo pokrenite Kodi samo ako se kanali ili EPG ne pojave.

### Iz release zip-a

1. Preuzmite `plugin.video.a1xploretv-<version>.zip` sa
   [stranice releases](https://github.com/gyenchev/xploretv-pvr/releases) ili
   ga napravite lokalno pomoću `python3 tools/package.py`.
2. U Kodiju: **Add-ons → Install from zip file**.
3. Otvorite podešavanja dodatka i unesite svoje A1 korisničko ime i lozinku.
4. Pokrenite dodatak i izaberite **Generate playlist & EPG now**.
5. Izaberite **Configure IPTV Simple Client**. Time se pravi posebna instanca
   `A1 Xplore TV`, omogućava PVR IPTV Simple Client i ponovo ga učitava.
6. Ponovo pokrenite Kodi samo ako se kanali ili EPG ne pojave.

Pogledajte [korisnički vodič za dodatak](plugin.video.a1xploretv/README.sr.md)
za sva podešavanja.

## Dokumentacija

| Dokument | Sadržaj |
|---|---|
| [Korisnički vodič za dodatak](plugin.video.a1xploretv/README.sr.md) | Instalacija, sva podešavanja, ponašanje reprodukcije, rešavanje problema i ograničenja. |
| [A1 API referenca](docs/a1-xploretv-api.sr.md) | Reverzno inženjerisanje REST/GraphQL endpoint-a, autentifikacija, upiti i sesije reprodukcije. |
| [Razvoj i izdanja](docs/development.sr.md) | Lokalno podešavanje, alati, validacija, pakovanje i checklist za izdanje. |
| [Indeks dokumentacije](docs/README.sr.md) | Kratak indeks svih dokumenata. |

## Struktura repozitorijuma

| Putanja | Namena |
|---|---|
| `plugin.video.a1xploretv/` | Kodi dodatak (plugin, servis, podešavanja, korisnički vodič). |
| `repository.gyenchev/` | Kodi repozitorijum dodatak koji može da hostuje više dodataka. |
| `docs/` | API referenca, vodič za razvoj i indeks dokumentacije. |
| `tools/` | Razvojni skriptovi: generate, regroup, package, repository. |
| `requirements.txt` | Python zavisnosti za razvojne alate. |
| `.env.example` | Šablon za lokalne razvojne akreditive. |
| `dist/` | Generisani release arhivi (ignorisani od strane git-a). |

## Zahtevi

- Kodi 21 (Omega), odgovarajući za vašu platformu;
- `pvr.iptvsimple` za vašu platformu;
- `inputstream.adaptive` za vašu platformu;
- `script.module.inputstreamhelper` za instalaciju Widevine CDM;
- Python `requests` za dodatak i razvojne alate;
- važeća pretplata na **A1 Xplore TV GO** (Bugarska) ili **Xplore TV** (Srbija).

Dodatak registruje jedan A1 uređaj pri prvom pokretanju i zatim ga ponovo
koristi. A1 ograničava broj uređaja po domaćinstvu, zato ne brišite uređaj
osim ako nameravate da ga ponovo registrujete.

## Razvoj

```bash
cp .env.example .env
# uredite .env svojim A1 akreditivima (nikada ne komitujte .env)
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
```

Česte komande:

```bash
python3 tools/generate.py                 # generiše M3U/EPG izvan Kodi-ja
python3 tools/regroup.py                  # rekonstruiše grupe iz postojećeg EPG-a
python3 tools/package.py                  # pravi dist/plugin.video.a1xploretv-<version>.zip
```

Sam dodatak čita akreditive iz Kodi podešavanja, a ne iz `.env`. `.env` koriste
samo razvojni alati. Pogledajte [`docs/development.sr.md`](docs/development.sr.md)
za ceo tok rada.

## Bezbednost

`.env`, fajlovi stanja operatora (`state.json` / `state-rs.json`), generisane
plejliste i release arhivi su ignorisani od strane git-a. Ne komitujte
akreditive, session tokene ili stanje uređaja.

## Saradnici

- [@pedja19213962](https://github.com/pedja19213962) — podrška za A1 Xplore TV
  u Srbiji i srpski prevod.

## Licenca

Licencirano pod **GNU General Public License v3.0 ili novijom**. Pogledajte
[LICENSE](LICENSE).

A1 Xplore TV sadržaj, logotipi i zaštitni znakovi ostaju vlasništvo A1.
