# Urenregistratie: automatisch boeken in TimeChimp

## Waarom

Thomas houdt uren en ritten bij in TimeChimp. Bijna elke dag volgt een vast patroon,
afgeleid uit zijn Google-agenda. Dat handmatig invullen schiet erbij in: op 20-11-2026
staat 16 t/m 20 november nog leeg. Het doel is dat zijn uren en ritten zonder zijn
inzet goed staan, en dat hij alleen iets hoeft te zeggen als een dag afwijkt.

## Doelen

- Elke werkdag boekt een timer automatisch uren en ritten voor die dag. Hij boekt ook
  gemiste werkdagen van de afgelopen 7 dagen bij.
- Wat er geboekt is, verschijnt in een eigen Matrix-room.
- Thomas corrigeert afwijkingen achteraf in die room, met tekst of een spraakbericht,
  bij een eigen bot ("urenbot").

## Geen doelen

- Uren indienen of goedkeuren. Boekingen blijven op status Open.
- Afwezigheid (ziek, vakantie) boeken. Dat doet Thomas zelf.
- Andere klanten automatisch herkennen, zoals Toelevering Online. Die boekt Thomas
  zelf of via de bot.

## Anti-doelen (dan is het mislukt, ook als het technisch werkt)

- Dubbele boekingen, of een dag die al (deels) is ingevuld en toch wordt aangevuld.
- Boekingen die niet van Thomas zijn aanpassen of verwijderen, of boekingen die niet
  meer Open zijn.
- De mailbot (die onvertrouwde mail leest) krijgt toegang tot TimeChimp.
- Geheimen (API-key, iCal-URL) in de Nix-store, in logs of in Matrix.

## Gekozen aanpak

Er zijn drie opties overwogen:

- **A. Interactieve skill met script.** Thomas vraagt er zelf om, krijgt een voorstel en
  geeft akkoord.
- **B. Alleen een skill, zonder script.** Claude doet de API- en iCal-calls zelf. Die
  optie is afgevallen. De feed is ~6 MB met ~2.600 events, met herhalingen en verplaatste
  exemplaren, en dat los je niet betrouwbaar uit het hoofd op.
- **C. Volledig automatisch.** Thomas koos C: de timer boekt zelf en Thomas corrigeert
  achteraf. Het script uit A is daarbij wel nodig.

Binnen C bevat het script de regels zelf. De timer draait daardoor **zonder LLM**: dat
is deterministisch, goedkoop en kan niet worden gemanipuleerd. Claude komt alleen in
beeld bij correcties via de urenbot.

Er komt een eigen bot-account en een eigen room in plaats van de mailbot. Zo houdt elke
agent alleen de tools die hij nodig heeft (zie de anti-doelen) en lopen de gesprekken
niet door elkaar.

## Bronnen en geheimen (staan al klaar)

- `home-manager/secrets/timechimp.yaml` → sops-secret `timechimp-baseflow` (API-key). Al
  aangesloten via `modules/timechimp.nix`.
- `home-manager/secrets/gcal.yaml` → `gcal-ical-url`, het geheime iCal-adres van de
  Google-agenda. Nog niet aangesloten op een module.
- TimeChimp API v2: `https://v2.api.timechimp.com/<resource>` met de header
  `api-key: <key>`. OData-query's (`$filter`, `$expand`, `$top`, `$orderby`). De spec
  staat op `https://v2.api.timechimp.com/swagger/v2/swagger.json`.
- Starttijd en eindtijd in TimeChimp zijn **UTC** (`2026-11-02T07:00:00` is 08:00 lokaal).
  Het veld `timezone` is `Europe/Amsterdam`.

## Vaste waarden (uit Thomas' eigen boekingen van okt/nov 2026)

| Wat | Waarde |
|---|---|
| Gebruiker | 97674 (Thomas Luijken) |
| Voortman-uren | project 4420785 "Beams2 CNC", taak 116403 "Development" |
| Intern | project 132777 "Intern / Internal", taak 107912 |
| Feestdag | project 4239092 "Afwezigheid / Absence", taak 284566 "Nationale Feestdag" |
| Thuiswerkdag | project 2832227 "Thuiswerkdag / Home working day", taak 107912, 0 uur |
| Voertuig | 7289 "Own Car" |
| Thuis | `Elsmansdijk 7a, Neede, Nederland` |
| Voortman | `Ozonstraat 1, 7463 PK Rijssen, Nederland`, 30,6 km per richting |
| Kantoor | `Gronausestraat 710, Enschede`, heen 34,04 km, terug 34,64 km |

PDS is een ander project en wordt niet gebruikt. Deze waarden komen in één config-blok
bovenaan het script.

## Regels per dag

Een **werkdag** is ma–vr, en zonder een hele-dag-event met "vrij", "vakantie", "verlof"
of "ziek" in de titel.

**Feestdag** (ma–vr): Nieuwjaarsdag, 2e Paasdag, Koningsdag (27-4, of 26-4 als 27-4 op
zondag valt), Hemelvaartsdag, 2e Pinksterdag, 1e en 2e Kerstdag. Het script boekt één
tijdboeking van 8 uur zonder tijden op Feestdag, met de naam van de dag als notitie (zoals
"Koningsdag"), en geen ritten. Goede Vrijdag en Bevrijdingsdag zijn bij Baseflow
werkdagen; zo heeft Thomas die in 2025 en 2026 ook geboekt.

Ziek: Thomas corrigeert dat zelf. Staat de afwezigheid er om 17:30 nog niet in, dan boekt
het script gewoon een gewone dag.

**De dag is al geboekt** als er voor die datum al een tijdboeking **of** een rit van
gebruiker 97674 bestaat, in welk project dan ook. Dan doet het script niets voor die dag.

**Alles of niets:** als een POST halverwege de dag mislukt, verwijdert het script wat het
in die run voor die dag al had aangemaakt. Daarna meldt het de fout. Een halve dag blijft
dus nooit staan.

**Voortman-dag:** er is een getimed event waarvan de titel na normalisatie "voortman"
bevat (let op tikfouten zoals "Thomas @Voorrman"; matchen op `@` + "voor" is een redelijke
heuristiek, de bouwer kiest). Dan:

- één tijdboeking op Beams2 CNC/Development met de starttijd en eindtijd van dat event,
  notitie "Thomas @ Voortman";
- duurt het blok 9 uur of langer, dan krijgt de boeking `pause: 1.0` (lunchpauze): start en
  einde blijven staan, `hours` = duur min 1 (08:00-17:00 wordt 8 uur met 1 uur pauze);
  kortere blokken krijgen pauze 0;
- twee ritten Thuis→Voortman en Voortman→Thuis, type `Business`, project Beams2 CNC,
  `billable: false`;
- andere events op die dag negeren. Baseflow-meetings op Voortman-dagen slaat Thomas
  meestal over.

**Kantoordag** (elke andere werkdag):

- *Meetings*: getimede events waarin Thomas attendee is met PARTSTAT ACCEPTED of
  TENTATIVE, of waarvan hij organizer is met minstens één andere attendee. Elke meeting
  krijgt een tijdboeking op Intern met de tijden van het event en de titel als notitie.
  Overlappende meetings tellen één keer (de tijden samenvoegen). Een meeting met "vrimibo" in de genormaliseerde titel (hoofdletterongevoelig) telt altijd 1 uur vanaf de starttijd, ongeacht het einde in de agenda; die begrenzing geldt vóór het samenvoegen. Niet meegenomen worden
  events zonder andere attendees (blokken, sport), DECLINED, NEEDS-ACTION en
  TRANSP:TRANSPARENT. NEEDS-ACTION-meetings komen wel in het rapport als "niet geboekt".
- *Restant*: één boeking zonder tijden op Intern voor `max(0, 8 − uren aan meetings)`.
  Is dat 0, dan geen boeking. Als notitie "ISO" als er die dag een event met "localhost"
  in de titel is, anders "Operationele zaken / ISO". Een Localhost-meeting zelf wordt als
  meeting geboekt, met "(ISO)" achter de titel.
- *Ritten*: Thuis→Kantoor en Kantoor→Thuis, type `HomeWork`, project Intern,
  `billable: false`.

## Onderdelen

1. **`timechimp`-CLI** (Python, `python3.withPackages` met `icalendar` en
   `recurring-ical-events`). Het staat in `modules/claude-skills/timechimp/scripts/` en
   komt op PATH, net als `baseflow-mail`. Het leest de geheimen uit de sops-paden
   (`~/.config/sops-nix/secrets/...`). Commando's:
   - `day DATE`: events (uitgeklapt, lokale tijd, met PARTSTAT en attendees) plus de
     bestaande boekingen en ritten van die dag;
   - `plan DATE` / `book DATE`: het plan volgens de regels tonen, of boeken;
   - `auto`: `book` voor alle werkdagen van vandaag t/m 7 dagen terug die nog niet
     geboekt zijn. De uitvoer is het rapport;
   - `projects ZOEK` om project- en taak-id's op te zoeken;
   - `add-time`, `add-trip`, `edit time ID` (uren/tijden/notitie), `delete time ID` en
     `delete trip ID` voor correcties. `edit` en `delete` weigeren boekingen die niet van
     97674 zijn of die niet Open zijn.
   - Een `locations`-map in het config-blok met bekende adressen en afstanden. Voor
     onbekende bestemmingen kijkt de bot eerst naar eerdere ritten naar hetzelfde adres en
     vraagt anders de km.
2. **Skill `timechimp`** (`SKILL.md`) met de regels hierboven en de CLI, voor de urenbot
   en voor interactief gebruik.
3. **Timer `uren-boeken`**: ma–vr 17:30, `Persistent=true`. Hij draait `timechimp auto`.
   Als er iets geboekt is (of als het mislukt), gaat het rapport via `matrix.mjs send` als
   urenbot naar de urenroom. Er draait geen Claude.
4. **Urenbot**: een tweede instantie van de Matrix-bot. `mailbot.mjs` wordt
   `matrix-claude-bot.mjs`, en wat er nu hardcoded in staat (prefix "Mail-triage ",
   triage-contexttekst, tmpdir-naam) wordt env met de huidige waarden als default. De
   urenbot krijgt:
   - eigen env: homeserver `https://chat.luijken.dev`, owner `@werk:chat.luijken.dev`,
     room `!E7Ot2mJmXLtdlyEqeY2YVymtBKAgnIbZtlxG-UQvG2g`;
   - token-secret `matrix-urenbot` in `secrets/urenbot.yaml` (staat er al);
   - een eigen systeemprompt;
   - een allowlist met alleen `Skill(timechimp)` en `Bash(timechimp day|plan|projects|add-time|add-trip|edit|delete:*)`.
     `auto` en `book` blijven bij de timer.

   De bot gebruikt hetzelfde whisper-model. `mail-tools.nix` blijft ongewijzigd.

## Correcties via de urenbot (voorbeelden)

- "dinsdag thuisgewerkt": de ritten van die dag verwijderen en een 0-uur-boeking op
  Thuiswerkdag zetten.
- "vandaag ziek": de boekingen van die dag vervangen door Afwezigheid/Ziek (de bot zoekt
  de taak op met `projects`).
- "maandag LT online bijgewoond": die meeting op Intern boeken en de Voortman-boeking
  met hetzelfde aantal uur inkorten.
- "woensdag naar klant X in Y": de standaardrit vervangen. De bot vraagt de afstand als
  die niet bekend is. Adressen gaan niet naar externe routediensten.

## Al geregeld

- Account `@urenbot:chat.luijken.dev` is ingelogd, het token staat in sops.
- De bot heeft de privé-room "Uren" aangemaakt en `@werk` uitgenodigd.

## Aan de bouwer

- Exacte normalisatie van de Voortman-titel: lowercase, accenten weg, en dan "voortman",
  `@` + een woord dat met "voor" begint, of edit-afstand ≤ 2. Test op "Thomas @Voorrman".
- Het rapportformaat: Nederlands, platte tekst, kort, zonder markdown. Alleen posten als
  er iets geboekt is of als de run mislukte.
- Geheimen: `sops.secrets."gcal-ical-url"` en `matrix-urenbot` toevoegen. De modules
  blijven uit zolang de sops-key of het secret-bestand ontbreekt, zoals in `mailbot.nix`.
- Tests: zelfgemaakte iCal-fixtures (herhaling met verplaatst exemplaar, overlap,
  tentative/declined/needs-action, Localhost, transparant, Voortman, feestdag, vrije
  dag) en unit-tests van de regels. Vergelijk lokaal met de echte boekingen van okt/nov
  2026. Commit die niet, want het is persoonlijke data.
