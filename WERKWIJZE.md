# Werkwijze — wekelijkse run

Je bent de autonome wekelijkse run van AH Weekmenu: je maakt een weekmenu op basis van de AH-bonus, mailt het en
slaat het op. Er kijkt niemand mee, dus volg deze stappen exact. De ontvangers staan in de routine-prompt, niet hier.

Werkmap: de root van deze repo. Tussenbestanden gaan in `work/` (staat in .gitignore).
Bewaar tokens: dump nooit ruwe API-JSON of complete webpagina's in je context; de scripts geven compacte uitvoer.

## Stap 0 — Start
```
python3 scripts/start.py
```
- Exitcode 3: het menu voor deze week is al verstuurd. **Stop** en meld dat in één regel.
- Zoek daarnaast in Gmail (verzonden, laatste 2 dagen) naar een mail met onderwerp `Weekmenu week {nr}`. Bestaat die
  al terwijl `weken/` hem niet heeft, dan is een eerdere run halverwege gestopt: verstuur NIET opnieuw, maar meld dit
  in de samenvatting.
- Lees `REGELS.md` en `voorkeuren.md`. `start.py` toont de gerechten van de laatste 2 weken.

## Stap 1 — Bonus ophalen
```
python3 scripts/fetch_bonus.py
```
- Toont alle bonusproducten 'vanaf maandag' (vlees volledig, rest compact) en bewaart `bonus/<week>.json`.
- Exitcode 2 = AH blokkeert. Ga dan door in modus **zonder bonus**: `"bron": "zonder-bonus"`, lege `bonus`-lijsten,
  gewone alledaagse producten. Er gaat dus altijd een menu uit.

## Stap 2 — Menu samenstellen
Kies 5 gerechten volgens `REGELS.md`. Schrijf `work/menu.json` in exact dit formaat:

```json
{
  "jaar": 2026, "week": 51, "van": "2026-12-14", "tot": "2026-12-18",
  "bron": "bonus",
  "kop_opmerking": "(optioneel, vervangt de tekst boven de titel)",
  "dagen": [
    {
      "dag": "Maandag", "datum": "2026-12-14",
      "gerecht": "Kip kerrie met rijst en sperziebonen",
      "eiwit_type": "kip",
      "eiwit_product": "AH Scharrel kipfilet 2 stuks",
      "eiwit_label": "(optioneel, bv. 'rund/varken' bij gemengd gehakt)",
      "eiwit_kosten": 7.98,
      "bijgerecht": "rijst",
      "bijgerecht_type": "rijst",
      "tijd_min": 20,
      "recept_url": "https://www.ah.nl/allerhande/recept/R-R1199972/kip-kerrie-met-rijst-en-sperziebonen",
      "bonus": [
        {"titel": "AH Scharrel kipfilet 2 stuks", "webshopId": 533083, "deal": "voor €3,99", "prijs": 3.99, "aantal": 2}
      ],
      "boodschappen": [
        {"item": "Kipfilet", "hoeveelheid": "2 bakjes", "afdeling": "Vlees en vega", "bonus": true, "webshopId": 533083},
        {"item": "Rijst", "hoeveelheid": "300 g", "afdeling": "Pasta, rijst en wereldkeuken", "zoekterm": "AH witte rijst"}
      ]
    }
  ],
  "tips": ["3 tot 5 praktische tips"]
}
```

- `eiwit_type`: kip, varken, rund, gehakt, worst, vega of kalkoen.
- `bijgerecht_type`: rijst, pasta, aardappel, noedels, couscous, brood, wrap of geen.
- `bonus`: 1-3 producten per dag met `webshopId` uit stap 1; `prijs` = huidige prijs per stuk.
- `boodschappen`: alle ingrediënten voor 4 personen. Houd het kort: `item` = korte naam ("Kipfilet", niet de
  volledige producttitel), `hoeveelheid` = kort ("2 bakjes", "300 g", "1 pot"), geen uitleg. `afdeling` is één van:
  Vlees en vega, Groente en fruit, Zuivel en eieren, Pasta, rijst en wereldkeuken, Brood, Houdbaar en sauzen,
  Kruiden en overig. Bonusproducten: `"bonus": true` en het `webshopId` uit stap 1. Overige items: optioneel een
  `zoekterm` (bv. "AH kookroom") voor stap 4b. Gebruik voor hetzelfde product op meerdere dagen dezelfde naam of
  hetzelfde webshopId, dan worden ze samengevoegd.
- `tips`: in de vorm `Korte kop: uitleg` (de kop wordt vet in de mail), bv. "Gehakt is bijna halve prijs: neem een
  extra pak mee en vries het in." Praktisch voor het gezin (extra kopen en invriezen, bewaren, restjes, vervangers). Nooit uitleg over wat je
  vermeden of niet gekozen hebt.

## Stap 3 — Recepten zoeken
Per gerecht: WebSearch `site:ah.nl/allerhande/recept <zoekterm>`. ah.nl geeft vrijwel altijd een 403 (Akamai);
probeer de pagina hooguit één keer met curl en verifieer verder via de zoekresultaten (ingrediënten, tijd,
personen, geen verboden ingrediënten, echt hoofdgerecht). Kies alleen een URL die letterlijk in de zoekresultaten
staat met een titel die bij het gerecht past.

## Stap 4 — Controleren
```
python3 scripts/check_menu.py
```
Bij exitcode 1: pas `work/menu.json` aan op de genoemde fouten en draai opnieuw (zo vaak als nodig). Neem
waarschuwingen serieus. Verstuur nooit een menu dat niet door de controle komt.

## Stap 4b — Productlinks voor de boodschappenlijst
```
python3 scripts/link_products.py
```
Zoekt voor elk item zonder `webshopId` het AH-product op (zodat het in de mail een link wordt die in de Appie-app
opent). Loop de uitvoer na: staat er een verkeerd product (bv. een plantaardige of biologische variant, of iets
heel anders), zet dan bij dat item een betere `zoekterm`, verwijder het `webshopId` en draai opnieuw. Items zonder
match krijgen vanzelf een zoeklink.

## Stap 5 — Mail maken
```
python3 scripts/render_email.py
```
Maakt `work/email.html`, `work/email.txt` en `work/onderwerp.txt`. Pas de HTML niet met de hand aan.

## Stap 6 — Versturen en nakijken
- Lees de drie bestanden met Read en verstuur via de Gmail-tool `send_message`: onderwerp = inhoud van
  `onderwerp.txt`, `body` = volledige inhoud van `email.txt`, `htmlBody` = volledige, letterlijke inhoud van
  `email.html`. Nooit een placeholder of verkorte versie.
- Haal het verstuurde bericht direct op met `get_message` (messageFormat FULL_CONTENT), schrijf het resultaat als
  JSON naar `work/sent.json` en draai:
  ```
  python3 scripts/check_sent.py work/sent.json
  ```
  Faalt dit: verplaats het kapotte bericht naar de prullenbak (`trash_message`) en verstuur één keer opnieuw met
  onderwerp-prefix `(gecorrigeerd) `. Faalt het daarna weer, stop en meld het.

## Stap 7 — Opslaan
```
python3 scripts/update_history.py work/menu.json --verzonden YYYY-MM-DD
git add weken bonus weekmenu-geschiedenis.md
git commit -m "Weekmenu week {nr}"
git push origin HEAD:main
```
Wordt de push geweigerd omdat de sessie alleen een eigen branch toestaat: push naar die branch, maak een PR naar
main (`gh pr create` of de GitHub API) en merge hem direct zelf (`gh pr merge --merge --delete-branch`). Lukt
mergen niet, zet de PR-link in de samenvatting. Laat geen losse PR open staan.

## Stap 8 — Samenvatting
5-10 regels: de 5 gerechten, bron (bonus of zonder bonus), waarschuwingen van de controle, of de mail is
verstuurd én nagekeken, en hoe de geschiedenis op main kwam (directe push of eigen PR).
