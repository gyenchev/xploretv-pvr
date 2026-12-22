> [Български](README.md) · [English](README.en.md) · [Srpski](README.sr.md)

# A1 Xplore TV PVR za Kodi

Neoficijalni Kodi dodatak koji pretvara pretplatu na **A1 Xplore TV GO /
Xplore TV** (Bugarska, Srbija, Hrvatska, Slovenija, Severna Makedonija ili
Austrija) ili **A1 Xplore TV Smart TV** (Bugarska ili Hrvatska) u običan Kodi
PVR izvor. Operateri `bg-tv` i `hr-tv` koriste Smart TV uslugu; ostali operateri
koriste GO/mobilnu uslugu.

Trenutno su testirani samo **A1 Xplore TV GO** u Bugarskoj i **Xplore TV** u
Srbiji. Ostali operateri su bazirani na reverznom inženjeringu i nisu provereni sa
stvarnim nalozima.

On **ne** zamenjuje Kodi plejer i **ne** prekodira ništa. Prijavljuje se na A1,
generiše M3U plejlistu i XMLTV program, omogućava **PVR IPTV Simple Client**-u da
ih uveze i rešava svaki strim uživo ili iz arhive kroz Kodi `inputstream.adaptive`
sa Widevine DRM.

> Ovo nije zvanični A1 dodatak. Razvijen je uz pomoć veštačke inteligencije. Sva
> prava na sadržaj ostaju za A1.

## Sadržaj

1. [Šta radi](#šta-radi)
2. [Kako radi](#kako-radi)
3. [Zahtevi](#zahtevi)
4. [Instalacija](#instalacija)
5. [Prvo pokretanje i registracija uređaja](#prvo-pokretanje-i-registracija-uređaja)
6. [Meni dodatka](#meni-dodatka)
7. [Pregled podešavanja](#pregled-podešavanja)
8. [Generisani fajlovi](#generisani-fajlovi)
9. [Format plejliste i EPG](#format-plejliste-i-epg)
10. [Grupisanje kanala](#grupisanje-kanala)
11. [Ponašanje pri reprodukciji](#ponašanje-pri-reprodukciji)
12. [Konfiguracija IPTV Simple Client](#konfiguracija-iptv-simple-client)
13. [Pozadinska usluga](#pozadinska-usluga)
14. [Logovi i rešavanje problema](#logovi-i-rešavanje-problema)
15. [Poznata ograničenja](#poznata-ograničenja)
16. [Razvoj](#razvoj)

## Šta radi

- Prijavljuje se A1 korisničkim imenom i lozinkom.
- Registruje (jednom) namenski uređaj u A1 domaćinstvu.
- Preuzima listu kanala, logotipe kanala i do 7 dana EPG-a.
- Upisuje lokalne `playlist.m3u` i `epg.xml`.
- Konfiguriše PVR IPTV Simple Client da čita te fajlove.
- Obezbeđuje TV uživo, logotipe kanala, brojeve kanala i PVR grupe kanala.
- Obezbeđuje EPG arhivu za prethodne emisije (oko 7 dana).
- Održava A1 sesiju reprodukcije aktivnom dok Kodi reprodukuje.
- Osvežava plejlistu i EPG u pozadini.

Namerno **ne** implementira VOD, snimke u oblaku, podsetnike, omiljene stavke,
nastavak gledanja niti bilo koju drugu A1 funkciju. To je TV/PVR most.

## Kako radi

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

- Svaki kanal u M3U-u pokazuje na `plugin://` URL, a ne na sirov A1 strim.
- Kada Kodi pokrene kanal ili emisiju iz arhive, dodatak traži od A1-a svežu sesiju
  reprodukcije i vraća Kodi-ju URL DASH manifesta.
- `inputstream.adaptive` parsira manifest, pribavlja Widevine licencu i reprodukuje
  strim.
- Arhiva radi jer svaka EPG emisija nosi `catchup-id`; IPTV Simple ga ubacuje u
  šablon `catchup-source`.

Ovaj dizajn drži A1 akreditive i tokene sesije unutar dodatka i održava PVR bazu
slobodnom od strim URL-ova koji ističu.

## Zahtevi

| Komponenta | Napomene |
|---|---|
| Kodi 21 (Omega) | Razvijen i testiran na Kodi 21.3, macOS arm64 |
| `pvr.iptvsimple` | Mora odgovarati verziji Kodi-ja i arhitekturi procesora |
| `inputstream.adaptive` | Mora odgovarati verziji Kodi-ja i arhitekturi procesora |
| `script.module.inputstreamhelper` | Koristi se za Widevine kada nije pronađen lokalni CDM |
| `script.module.requests` | Koristi ga dodatak |
| Widevine CDM | Instalira ga inputstreamhelper ili se kopira ručno |
| A1 Xplore TV nalog | A1 Xplore TV GO / Xplore TV nalog za vašeg operatora ili A1 Xplore TV Smart TV nalog za `bg-tv` / `hr-tv`. |

A1 strimovi su DASH zaštićen Widevine DRM-om. Bez ispravnog Widevine CDM-a kanali i
EPG će se pojaviti u Kodi-ju, ali reprodukcija neće uspeti.

## Instalacija

Najlakši način je da dodate repozitorijum kao izvor u File manager:

1. U Kodi-ju: **Settings → File manager → Add source**.
2. Unesite `https://gyenchev.github.io/repo/` i nazovite ga `Gyenchev`.
3. Otvorite **Add-ons → Install from zip file → Gyenchev →
   `repository.gyenchev.zip`**.
4. Otvorite **Add-ons → Install from repository → Gyenchev Repository →
   Video add-ons** i instalirajte **A1 Xplore TV PVR**.

Možete i da preuzmete [`repository.gyenchev.zip`](https://gyenchev.github.io/repo/repository.gyenchev.zip)
i instalirate ga pomoću **Add-ons → Install from zip file**.

Posle instalacije dodatka:

1. Otvorite podešavanja dodatka i unesite A1 korisničko ime i lozinku.
2. Proverite da je **PVR IPTV Simple Client** instaliran
   (**Add-ons → Install from repository → PVR clients**).
3. Pokrenite dodatak i izaberite **Generiši plejlistu i EPG sada**.
4. Izaberite **Konfiguriši IPTV Simple Client**. Dodatak kreira namensku instancu
   `A1 Xplore TV`, omogućava PVR IPTV Simple Client i ponovo ga učitava.
5. Ponovo pokrenite Kodi samo ako se kanali ili program ne pojave.

Da biste umesto toga instalirali iz release zip arhive, napravite arhivu pomoću
`python3 tools/package.py` (ili ručno arhivirajte fasciklu `plugin.video.a1xploretv`;
zip mora sadržati tu fasciklu u korenu) i koristite **Add-ons → Install from zip file**.

Dodatak registruje jedan uređaj pri prvoj upotrebi. Isti uređaj se ponovo koristi u
kasnijim pokretanjima.

## Prvo pokretanje i registracija uređaja

Pri prvoj uspešnoj prijavi dodatak:

1. traži od A1-a da kreira uređaj sa konfigurisanim `device_name`;
2. ako je `device_name` prazno, koristi `KodiPVR (<hostname>)`, uz rezervu
   `KodiPVR (<IP address>)` kada nije dostupno ime hosta;
3. čuva vraćeni ID uređaja u fajlu stanja aktivnog operatora (`state*.json`,
   na primer `state.json` za `bg` ili `state-bg-tv.json` za `bg-tv`);
4. prijavljuje se sa tim ID-om uređaja.

`device_type` se šalje samo tokom registracije. Podrazumevano je `LINUX` i ne treba
ga menjati. Za Smart TV operatere `bg-tv` i `hr-tv` prazna vrednost ili `LINUX`
koristi `SMART_TV_ANDROID_TV`. Kasnija izmena `device_name` ili `device_type` nema
uticaja na već registrovani uređaj.

A1 ograničava broj uređaja po domaćinstvu. Ne brišite Kodi uređaj u A1-u osim ako
nameravate da registrujete novi. Ako uređaj bude uklonjen, Kodi će registrovati novi
uređaj pri sledećem pokretanju i može naići na ograničenje broja uređaja.

Meni **Prikaži status naloga / uređaja** prikazuje trenutni uređaj, korisnika, profil,
listu kanala, vreme isteka sesije, vreme poslednjeg generisanja i putanje generisanih
fajlova. Korisne vrednosti:

- `Device` — A1 ID uređaja koji koristi ovaj dodatak.
- `User` / `Profile` — A1 domaćinstvo i profil.
- `Channel list` — ID A1 liste kanala.
- `Session expires` — kada ističe trenutni token A1 sesije.
- `Last generated` — poslednje uspešno osvežavanje M3U/EPG-a.
- `Channels` / `Programmes` — brojevi iz poslednjeg generisanja.

## Meni dodatka

| Stavka menija | Šta radi |
|---|---|
| **Generiši plejlistu i EPG sada** | Prijavljuje se, preuzima kanale i EPG, upisuje `playlist.m3u` i `epg.xml` i po želji konfiguriše IPTV Simple. Prikazuje napredak i sažetak. |
| **Konfiguriši IPTV Simple Client** | Upisuje podešavanja instance IPTV Simple tako da pokazuju na generisane fajlove. Ne preuzima ništa od A1-a. |
| **Prikaži status naloga / uređaja** | Prikazuje uređaj, korisnika, profil, sesiju, poslednje generisanje i putanje fajlova. |
| **Ponovo kreiraj sesiju** | Odbacuje keširani token sesije, ponovo se prijavljuje i ponovo registruje uređaj ako ga A1 više ne prepoznaje. Koristite ga kada je sesija poništena ili je uređaj uklonjen u A1 aplikaciji. |
| **Otvori podešavanja** | Otvara dijalog podešavanja dodatka. |

Generisanje može potrajati sa kompletnim izborom kanala i 7 dana EPG-a. Prikazuje se
dijalog napretka. Ne pokrećite reprodukciju tokom generisanja; pozadinska usluga
takođe preskače generisanje dok je plejer aktivan.

## Pregled podešavanja

### Nalog

| Podešavanje | Podrazumevano | Šta radi |
|---|---|---|
| `operator` | `bg` | A1 operater: `bg` = Bugarska GO, `bg-tv` = Bugarska Smart TV, `rs` = Srbija, `hr` = Hrvatska GO, `hr-tv` = Hrvatska Smart TV, `si` = Slovenija, `mk` = Severna Makedonija, `at` = Austrija. Svaki operater čuva sopstvenu registraciju uređaja i stanje sesije. |
| `username` | prazno | E-adresa A1 naloga za izabranog operatora. Koristi se za prijavu. |
| `password` | prazno | Lozinka A1 naloga. Kodi je čuva u podešavanjima dodatka. |
| `device_name` | prazno | Naziv prikazan za ovaj uređaj u A1 upravljanju uređajima. Prazno koristi `KodiPVR (<hostname>)`, ili `KodiPVR (<IP address>)` kada nije dostupno ime hosta. Koristi se samo kada se registruje novi uređaj. |
| `device_type` | `LINUX` | Tip uređaja koji se šalje tokom registracije. Koristi se samo jednom. Ostavite ga na `LINUX` osim ako znate da je potreban drugi tip. Za `bg-tv` / `hr-tv` prazna vrednost ili `LINUX` koristi `SMART_TV_ANDROID_TV`. |

### Ekspert

Uključite **Prikaži ekspertna podešavanja** da biste izabrali unapred definisane user-agent vrednosti. Podrazumevano dodatak koristi user agent aplikacije za izabrani tip pretplate: `android_phone` sa `Zappware-User-Agent` zaglavljem za GO/mobilne operatere i `SMART_TV_ANDROID_TV/9` za Smart TV operatere.

| Podešavanje | Podrazumevano | Šta radi |
|---|---|---|
| `expert_mode` | isključeno | Prikazuje ekspertna podešavanja. |
| `user_agent_go` | `android_phone` | User-agent preset za GO/mobilne operatere: `android_phone`, `android_tablet` ili `kodi`. |
| `user_agent_tv` | `SMART_TV_ANDROID_TV/9` | User-agent preset za Smart TV operatere: `SMART_TV_ANDROID_TV/9` ili `kodi`. |

### Kanali

| Podešavanje | Podrazumevano | Šta radi |
|---|---|---|
| `include_unsubscribed` | isključeno | Uključuje kanale koje A1 označava kao nepretplaćene / nepodržane. Podrazumevano isključeno. Uključivanje može dodati kanale koji se ne mogu reprodukovati i povećava EPG saobraćaj. |
| `include_radio` | isključeno | Uključuje A1 radio kanale kada ih A1 vrati. Podrazumevano isključeno. |
| `allow_adult` | isključeno | Uključuje kanale i emisije sa oznakom za odrasle. Podrazumevano isključeno. Kada je isključeno, kanali sa `parentalRating.adult` i emisije sa oznakom za odrasle se filtriraju. |
| `logo_white` | uključeno | Zahteva bele logotipe kanala, koji su vidljivi na tamnim Kodi temama. Isključeno zahteva A1 crne logotipe, koji odgovaraju svetlim temama. |
| `group_by_genre` | uključeno | Raspoređuje kanale u PVR grupe na osnovu sadržaja EPG-a. Isključeno znači da svaki kanal koristi `group_title`. |
| `group_broad` | uključeno | Spaja mnoge A1 sitnozrnate žanrove u šire grupe: Общи, Новини, Спорт, Филми, Детски, Музика, Документални, Забавление. Isključeno koristi sirove nazive A1 žanrova. Prikazuje se samo kada je grupisanje uključeno. |
| `group_min_share` | `35` | U širokom režimu, minimalni procenat vremena emitovanja kanala u protekloj nedelji koji vodeća grupa mora imati. Ispod toga kanal ide u `Общи`. Opseg 0–100. Prikazuje se samo kada je grupisanje uključeno. |
| `group_title` | `A1 Xplore TV` | Rezervno ime PVR grupe kada je grupisanje onemogućeno ili se ne može izabrati grupa. |
| `channel_filter` | prazno | ID-ovi A1 kanala razdvojeni zarezima za uključivanje, na primer `231,154,165`. Prazno znači svi dozvoljeni kanali. Korisno za testiranje i za ograničavanje dodatka na jedan kanal tokom otklanjanja grešaka. |

### Program i arhiva

| Podešavanje | Podrazumevano | Šta radi |
|---|---|---|
| `auto_generate` | uključeno | Dozvoljava pozadinskoj usluzi da automatski ponovo generiše plejlistu i EPG. Ako je isključeno, fajlove generiše samo stavka menija. |
| `refresh_hours` | `12` | Minimalni broj sati između automatskih osvežavanja. Usluga proverava svakih 30 sekundi, ali ponovo generiše samo kada je taj interval prošao. Prikazuje se samo kada je automatsko generisanje uključeno. |
| `epg_past_days` | `7` | Koliko dana EPG-a u prošlosti da zatraži i upiše. Ovo je glavni prozor arhive. Maksimalno 7. |
| `epg_future_days` | `2` | Koliko dana EPG-a u budućnosti da zatraži i upiše. Maksimalno 2. |
| `catchup_days` | `7` | Prozor arhive koji se oglašava u M3U-u i upisuje u IPTV Simple. Ne bi trebalo da prekorači `epg_past_days`. Samo vraćanje unazad u direktnom prenosu ograničeno je A1 baferom strima od 1 sata. |
| `request_delay_ms` | `100` | Pauza u milisekundama između EPG zahteva po kanalu. Povećajte je ako A1 počne da ograničava brzinu; smanjite je za brže generisanje. Dodatak već šalje jedan zahtev po kanalu po EPG prozoru, a ne jedan po emisiji. |

### Reprodukcija

| Podešavanje | Podrazumevano | Šta radi |
|---|---|---|
| `max_bandwidth` | `0` | Maksimalni video bitrate u bit/s koji se prosleđuje `inputstream.adaptive`. `0` znači automatski. Primer: `5000000` ograničava reprodukciju na oko 5 Mbit/s. |
| `stop_previous_session` | uključeno | Pre početka novog strima, zaustavlja prethodnu A1 sesiju reprodukcije dodatka. A1 dozvoljava samo jednu istovremenu sesiju reprodukcije, pa ovo izbegava greške `0x02000704`. |
| `heartbeat` | uključeno | Šalje A1 heartbeat za reprodukciju dok Kodi reprodukuje. Isključeno znači da dodatak oslobađa sesiju samo nakon što reprodukcija prestane; neki nalozi mogu ranije prekinuti strim. |
| `catchup_trim_preroll` | uključeno | Započinje reprodukciju iz arhive na početku emisije, a ne na početku A1 snimka. Uključeno čini da se uzastopne emisije iz arhive spajaju bez prekida. Isključeno počinje na početku A1 snimka, koji je obično 5 minuta pre emisije. |

### IPTV Simple Client

| Podešavanje | Podrazumevano | Šta radi |
|---|---|---|
| `auto_configure_iptvsimple` | uključeno | Automatski kreira/ažurira namensku `A1 Xplore TV` instancu IPTV Simple nakon svakog generisanja. Ako je isključeno, koristite stavku menija **Konfiguriši IPTV Simple Client**. |
| `m3u_path_display` | samo za čitanje | Putanja generisanog M3U fajla. |
| `epg_path_display` | samo za čitanje | Putanja generisanog XMLTV fajla. |

## Generisani fajlovi

Sve se čuva u profilu dodatka:

| Platforma | Direktorijum |
|---|---|
| macOS | `~/Library/Application Support/Kodi/userdata/addon_data/plugin.video.a1xploretv/` |
| Linux | `~/.kodi/userdata/addon_data/plugin.video.a1xploretv/` |
| Windows | `%APPDATA%\Kodi\userdata\addon_data\plugin.video.a1xploretv\` |

| Fajl | Namena |
|---|---|
| `playlist.m3u` | Lista kanala, logotipi, brojevi kanala, grupe i šabloni arhive. |
| `epg.xml` | XMLTV vodič sa nazivima kanala, ikonama i metapodacima emisija. |
| `state*.json` | Po jedan fajl stanja za svakog operatora (na primer `state.json` za `bg`, `state-rs.json` za `rs`, `state-bg-tv.json` za `bg-tv`). Sadrži ID uređaja, token sesije, A1 kolačiće za prijavu, ID-ove profila/liste kanala, sesiju reprodukcije i brojače generisanja. Tretirajte ih kao osetljive. |
| `generate.lock` | Sprečava istovremeno pokretanje dva generisanja. Zastareli fajlovi zaključavanja stariji od jednog sata se automatski uklanjaju. |

Dodatak kreira sopstvenu IPTV Simple instancu pod nazivom `A1 Xplore TV`, obično
`userdata/addon_data/pvr.iptvsimple/instance-settings-<n>.xml`. Postojeće instance
se ne diraju, tako da plejlista drugog provajdera nastavlja da radi. Postojeći fajl
A1 instance se pravi rezervna kopija kao `.a1.bak` pre nego što se ažurira.

## Format plejliste i EPG

M3U je standardni prošireni M3U:

- `tvg-id` je `a1-<A1 channel id>`, na primer `a1-231`.
- `tvg-chno` je podrazumevani A1 broj kanala.
- `tvg-name` i prikazni naziv su A1 nazivi kanala.
- `tvg-logo` je URL A1 logotipa.
- `group-title` je izračunata PVR grupa.
- `catchup="vod"`, `catchup-source` i `catchup-days` se upisuju samo za kanale za
  koje A1 prijavljuje arhivu za bar jednu emisiju.
- Radio kanali, kada su omogućeni, nose `radio="true"`.

Šablon izvora za arhivu je:

```text
plugin://plugin.video.a1xploretv/play?event_id={catchup-id}
```

Svaka XMLTV emisija koju A1 označi kao podobnu za arhivu dobija atribut `catchup-id`
sa A1 ID-om događaja. IPTV Simple ga ubacuje u šablon kada korisnik pusti prethodnu
emisiju iz vodiča.

Kanali kod kojih nijedna emisija nije podobna za arhivu (na primer DM Sat) nemaju
atribute arhive u M3U-u niti `catchup-id` u XMLTV-u. IPTV Simple tada prestaje da
nudi stare emisije koje bi A1 odbio da pusti.

Vremena u XMLTV-u se upisuju u UTC sa eksplicitnim pomakom `+0000`. Ikone kanala
dolaze od A1-a. Unosi emisija uključuju naslov, podnaslov, opis, žanr, ikonu,
epizodu/sezonu, godinu, ocenu, reditelje i glumce kada ih A1 pruži.

## Grupisanje kanala

A1 ne izlaže kategoriju kanala. Dodatak izvodi grupe iz EPG vremena emitovanja tokom
poslednje nedelje:

1. Mapirajte svaki žanr emisije u široku kategoriju.
2. Sumirajte **trajanje** emisija, a ne broj emisija. Trosatni dokumentarni blok
   vredi više od nekoliko kratkih dnevnih vesti.
3. Ignorišite žanrove reklama, teleshopping-a i prodajnih emisija.
4. Ako vodeća kategorija ima najmanje `group_min_share` procenata vremena emitovanja
   kanala, koristite nju. U suprotnom koristite `Общи` (Opšte).
5. Primenite malu tabelu izuzetaka za poznate kanale opšteg interesa, dečje, muzičke
   i motorsport kanale čiji bi mešani sadržaj inače bio obmanjujući.

Rezultirajuće grupe:

`Общи`, `Новини`, `Спорт`, `Филми`, `Детски`, `Музика`, `Документални`,
`Забавление`.

Kanali za odrasle se isključuju pre grupisanja i ne kreiraju grupu.

`tools/regroup.py` može da ponovo izgradi vrednosti `group-title` iz postojećeg
`epg.xml` bez pozivanja A1-a. Koristi isti algoritam kao dodatak.

## Ponašanje pri reprodukciji

### TV uživo

1. IPTV Simple poziva
   `plugin://plugin.video.a1xploretv/play?channel_id=<id>`.
2. Dodatak zaustavlja svoju prethodnu A1 sesiju ako je `stop_previous_session`
   uključeno.
3. Poziva A1 `playChannel` i dobija URL Widevine DASH manifesta.
4. Kodi ga reprodukuje pomoću `inputstream.adaptive`.
5. Pozadinska usluga šalje A1 heartbeat i oslobađa sesiju kada reprodukcija
   prestane.

Pauza i vraćanje unazad u direktnom prenosu ograničeni su A1 DASH-ovim
`timeShiftBufferDepth`, koji iznosi `PT1H0S` (oko 59 upotrebljivih minuta). To je
ograničenje na strani servera. Nijedno podešavanje dodatka ili Kodi-ja ne može ga
proširiti. Koristite EPG arhivu za starije emisije.

### Arhiva

1. IPTV Simple poziva
   `plugin://plugin.video.a1xploretv/play?event_id=<A1 event id>`.
2. Dodatak poziva A1 `catchupEvent`.
3. A1 vraća statički DASH snimak sa mogućnošću premotavanja za tu jednu emisiju.
4. Kodi ga reprodukuje pomoću `inputstream.adaptive`; premotavanje unutar snimka
   radi.

A1 snima svaki EPG događaj zasebno i dodaje početak za `startOverTVBeforeTime`
(obično 5 minuta). Sa uključenim `catchup_trim_preroll`, dodatak postavlja Kodi tačku
nastavka na početak emisije, tako da:

- izbor emisije počinje na emisiji, a ne 5 minuta ranije;
- Kodi-jeva opcija **Play next programme automatically** može preći sa jedne emisije
  iz arhive na sledeću bez ponovnog puštanja kraja prethodne emisije;
- spajanje je neprekidno do jednog DASH segmenta (delu sekunde).

A1 ograničava snimak sa `streamStart` i `streamEnd`; `streamEnd` je obično kraj EPG
događaja. Ako direktna emisija prekorači svoj EPG termin, prekoračenje bi bilo deo
snimka sledećeg događaja, a ne izabrane emisije. A1 ne pruža jedinstven kontinuirani
vremenski tok kanala za arhivu.

Kodi-jeva opcija **PVR & Live TV → Playback → Play next programme automatically**
kontroliše da li Kodi pokreće sledeću EPG stavku kada se snimak iz arhive završi.

### DRM i CDM

Dodatak postavlja URL Widevine licence na ListItem:

- Kodi 21+: `inputstream.adaptive.drm_legacy`.
- Stariji Kodi: `inputstream.adaptive.license_type` / `license_key`.

Na macOS-u, ako `special://home/cdm/libwidevinecdm.dylib` postoji, dodatak preskače
proveru inputstreamhelper-a. U suprotnom traži od inputstreamhelper-a da proveri ili
instalira CDM. Testirano podešavanje koristi arm64 Widevine CDM iz Chrome-a.

### Rukovanje sesijom

- A1 dozvoljava jednu istovremenu sesiju reprodukcije.
- Pokretanje novog strima zaustavlja prethodnu sesiju samog dodatka.
- Ako A1 i dalje prijavljuje `0x02000704` (`errHhConcSessLimit`), dodatak zaustavlja
  svoju evidentiranu sesiju i pokušava još jednom.
- Ako drugi uređaj reprodukuje, zaustavite ga u A1 aplikaciji ili sačekajte da
  završi.
- Istekli tokeni sesije se automatski osvežavaju. Nedostajući A1 uređaji pokreću
  novu registraciju.

## Konfiguracija IPTV Simple Client

**Konfiguriši IPTV Simple Client** kreira ili ažurira namensku `A1 Xplore TV` instancu
i upisuje:

- naziv instance `A1 Xplore TV`, omogućena;
- M3U i EPG kao lokalne fajlove (`m3uPathType=0`, `epgPathType=0`);
- keširanje M3U i EPG-a onemogućeno;
- numeraciju kanala iz A1-a (`startNum=1`, `numberByOrder=false`);
- logotipe koji se čitaju iz EPG-a gde je moguće;
- arhivu omogućenu, sa konfigurisanim `catchup_days`;
- arhivu samo za završene emisije onemogućenu;
- IPTV Simple timeshift onemogućen (Kodi-jev ffmpegdirect timeshift ne može da
  reprodukuje Widevine DASH; premotavanje direktnog prenosa obrađuje
  inputstream.adaptive);
- medije/VOD onemogućene;
- EPG vremenski pomak `0` i nadjačavanje vremenskog pomaka isključeno.

Takođe konfiguriše arhivu (`catchupEnabled=true`, `catchupDays` iz podešavanja
dodatka, standardni M3U `catchup-source` atributi) i namerno onemogućava sopstveni
timeshift IPTV Simple-a. Pauza/vraćanje unazad u direktnom prenosu dolazi od
`inputstream.adaptive` i A1 jednosatnog DASH bafera; IPTV Simple timeshift koristi
ffmpegdirect, koji ne može da reprodukuje Widevine DASH.

Dodatak omogućava PVR IPTV Simple Client i ponovo ga učitava nakon upisa instance.
Potpuno ponovno pokretanje Kodi-ja obično nije potrebno. Ako se kanali ne pojave,
jednom ponovo pokrenite Kodi.

## Pozadinska usluga

`service.py` radi dok Kodi radi.

- Svakih 30 sekundi proverava da li je vreme za osvežavanje.
- Osvežavanje se pokreće samo kada je `auto_generate` uključeno, akreditivi su
  postavljeni, nijedan video se ne reprodukuje i prošlo je `refresh_hours` od
  poslednjeg uspešnog pokretanja.
- Fajl zaključavanja sprečava preklapanje generisanja.
- Nakon generisanja ponovo primenjuje podešavanja IPTV Simple-a kada je
  `auto_configure_iptvsimple` uključeno.
- Dok je reprodukcija aktivna, šalje A1 heartbeat u intervalu koji zahteva A1.
- Nakon zastoja reprodukcije čeka oko 90 sekundi (da omogući prebacivanje strima), a
  zatim oslobađa A1 sesiju.
- Ako tri uzastopna heartbeat-a ne uspeju, oslobađa sesiju.
- Kada se Kodi isključi, zaustavlja A1 sesiju reprodukcije.

Generisanje i heartbeat pozivi su jedini automatski A1 saobraćaj. Nema periodičnog
proveravanja po svakoj emisiji.

## Logovi i rešavanje problema

Sve poruke dodatka imaju prefiks `[A1 PVR]` u `kodi.log`.

| Platforma | Fajl loga |
|---|---|
| macOS | `~/Library/Logs/kodi.log` |
| Linux | `~/.kodi/temp/kodi.log` |
| Windows | `%APPDATA%\Kodi\kodi.log` |

### Kanali se ne pojavljuju

- Proverite korisničko ime i lozinku u podešavanjima dodatka.
- Pokrenite **Generiši plejlistu i EPG sada** i pročitajte dijalog greške.
- Proverite `channel_filter`; nepoznat ID filtrira sve.
- Proverite `include_unsubscribed` ako očekujete nepretplaćene kanale.
- Proverite `allow_adult` ako očekujete kanale za odrasle.
- Uverite se da je PVR IPTV Simple Client instaliran. Automatska konfiguracija ga
  omogućava i ponovo učitava, ali postojećoj `A1 Xplore TV` instanci može biti
  potrebno ponovno pokretanje Kodi-ja.
- Ako imate i drugu IPTV Simple instancu, obe će se učitati. Onemogućite drugu
  instancu ako ne želite njene kanale.

### Kanali se pojavljuju, ali je program prazan

- Ponovo pokrenite generisanje.
- Proverite da `epg.xml` postoji na putanji prikazanoj u dijalogu statusa.
- Pokrenite **Konfiguriši IPTV Simple Client** i ponovo pokrenite Kodi.
- Proverite IPTV Simple linije u logu `kodi.log` za
  `LoadEpgEntries` / `LoadChannelEpgs`.
- Veoma veliki programi zahtevaju nekoliko sekundi za uvoz.

### Reprodukcija ne uspeva ili prikazuje crni ekran

- Proverite da je `inputstream.adaptive` instaliran i da odgovara vašoj verziji
  Kodi-ja i arhitekturi procesora.
- Proverite Widevine CDM. Na macOS-u očekivana putanja je
  `~/Library/Application Support/Kodi/cdm/libwidevinecdm.dylib`.
- Isprobajte akcije **Check inputstream** / **Install Widevine** samog
  `inputstreamhelper`-a.
- Potražite `[A1 PVR] playback failed` i greške `inputstream.adaptive` u logu.

### `0x02000704` / ograničenje istovremenih sesija

Već je aktivan drugi A1 strim. Zaustavite reprodukciju u A1 aplikaciji ili na drugom
uređaju. Dodatak zaustavlja svoju prethodnu sesiju i pokušava još jednom, ali ne
može da zaustavi sesiju nepovezanog uređaja.

### Uređaj nije pronađen / greške registracije

A1 je možda uklonio uređaj ili je domaćinstvo dostiglo ograničenje broja uređaja.
Proverite listu uređaja u A1 aplikaciji. Dodatak automatski registruje novi uređaj
kada A1 prijavi `errClDevNotFound` ili `errHoushNotEnabled`.

### Vraćanje unazad u direktnom prenosu staje nakon oko sat vremena

To je A1 `timeShiftBufferDepth="PT1H0S"`, a ne greška u Kodi-ju. Koristite arhivu iz
EPG-a za stariji sadržaj.

### Arhiva nije ponuđena za emisiju

A1 označava arhivu za svaku emisiju pomoću prava `catchupTV` / `restartTV`. Ako ih A1
ne nudi, dodatak ne dodaje `catchup-id` i IPTV Simple ne može da je pokrene. Arhiva
je obično dostupna oko 7 dana.

Ako A1 ne prijavljuje nikakvu arhivu za kanal, dodatak takođe izostavlja atribute
arhive na nivou kanala. Ponovo generišite plejlistu i program nakon ažuriranja
dodatka; kanali kao što je DM Sat tada će nuditi samo direktnu reprodukciju.

### Emisija iz arhive prelazi na sledeći snimak

Kodi je stigao do kraja A1 snimka za taj događaj. To je normalno. Uključite
`catchup_trim_preroll` da svaka emisija počne na svom početku i proverite Kodi-jevu
opciju **Play next programme automatically** ako ne želite da sledeća EPG stavka
počne.

### Podešavanje `Radio` ne radi ništa

A1 možda ne vraća radio kanale za svaku pretplatu. Podešavanje je implementirano i
dodaje kanale samo kada ih A1 pruži.

## Poznata ograničenja

- Vraćanje unazad u direktnom prenosu ograničeno je na A1 jednosatni bafer vremenskog
  pomaka.
- Arhiva je ograničena na A1 prozor arhive (oko 7 dana) i na emisije koje A1 označi
  kao podobne za arhivu.
- Arhiva je po EPG događaju. Ne postoji neprekidan višednevni vremenski tok kanala.
- A1 dozvoljava jednu istovremenu sesiju reprodukcije.
- Dodatak ne implementira VOD, snimke, podsetnike, omiljene stavke niti nastavak
  gledanja.
- Testirano podešavanje je Kodi 21.3 na macOS arm64. Druge platforme zahtevaju
  odgovarajuće `pvr.iptvsimple`, `inputstream.adaptive` i Widevine verzije.
- Registracija uređaja je praktično trajna. Izmena `device_name` ili `device_type` ne
  preimenuje postojeći uređaj.

## Razvoj

Dodatak može da se proba izvan Kodi-ja:

```bash
cp .env.example .env
# edit .env with A1 credentials; never commit .env
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
```

Korisni alati:

| Alat | Namena |
|---|---|
| `tools/generate.py` | Generiše M3U/EPG izvan Kodi-ja. |
| `tools/regroup.py` | Ponovo gradi grupe kanala iz postojećeg `epg.xml` bez A1 poziva. |
| `tools/package.py` | Gradi `dist/plugin.video.a1xploretv-<version>.zip` za instalaciju. |
| `docs/a1-xploretv-api.sr.md` | Referenca za obrnuto inženjerisan A1 REST/GraphQL API. |

Sam dodatak čita akreditive iz Kodi podešavanja. `.env` koriste samo razvojni alati.
Pogledajte [`docs/development.sr.md`](../docs/development.sr.md) za kompletan proces
podešavanja, validacije i izdavanja.

### Struktura repozitorijuma

| Putanja | Namena |
|---|---|
| `plugin.video.a1xploretv/default.py` | Ulazna tačka dodatka, meni i razrešavanje reprodukcije. |
| `plugin.video.a1xploretv/service.py` | Pozadinsko osvežavanje i heartbeat za reprodukciju. |
| `plugin.video.a1xploretv/lib/a1.py` | A1 autentifikacija, registracija uređaja, GraphQL i klijent za reprodukciju. |
| `plugin.video.a1xploretv/lib/generator.py` | Generisanje M3U/XMLTV-a, filteri i grupisanje. |
| `plugin.video.a1xploretv/lib/iptvsimple.py` | Podešavanja instance IPTV Simple. |
| `plugin.video.a1xploretv/lib/config.py` | Podrazumevane vrednosti podešavanja i mapiranje okruženja. |
| `plugin.video.a1xploretv/lib/state.py` | Trajno stanje uređaja/sesije/reprodukcije. |
| `plugin.video.a1xploretv/resources/queries/` | GraphQL upiti. |
| `plugin.video.a1xploretv/resources/settings.xml` | Kodi korisnički interfejs za podešavanja. |
| `docs/a1-xploretv-api.sr.md` | Dokumentacija A1 API-ja. |
| `docs/development.sr.md` | Vodič za razvoj, validaciju i izdavanje. |
| `tools/` | Razvojni alati i skripte za održavanje. |

## Bezbednost i privatnost

- Akreditivi se čuvaju u Kodi podešavanjima dodatka.
- Fajlovi stanja operatora (`state*.json`) sadrže ID uređaja, token sesije, A1 kolačiće za prijavu i sesiju reprodukcije. Tretirajte ih kao osetljive.
- Dodatak komunicira samo sa A1 endpointima i ne šalje podatke drugde.
- Generisani fajlovi sadrže nazive kanala, metapodatke emisija i URL-ove strimova sa
  kratkotrajnim tokenima.
- `.env`, fajlovi stanja operatora (`state*.json`) i generisane plejliste git ignoriše u ovom repozitorijumu.
