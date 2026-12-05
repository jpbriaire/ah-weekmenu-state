#!/usr/bin/env python3
"""Koppelt elk item op de boodschappenlijst aan een AH-product (webshopId), zodat de mail per item een
productlink heeft die je snel op je lijstje in de Appie-app zet.

Gebruik:  python3 scripts/link_products.py [work/menu.json]
- Items met `"bonus": true` krijgen het webshopId van het bonusproduct met dezelfde titel.
- Overige items: zoekopdracht in de AH-API op `zoekterm` (of anders `item`). Voorkeur voor een titel die alle
  zoekwoorden bevat, daarna een AH-huismerk.
- Een item dat al een `webshopId` heeft, blijft ongemoeid (zo kun je een keuze handmatig vastzetten).
Schrijft menu.json bij en toont per item het gekozen product, zodat je missers kunt corrigeren.
Lukt de API niet, dan blijft het item zonder webshopId en zet de mail er een zoeklink bij.
"""
import json
import re
import sys
import unicodedata
import urllib.parse

from fetch_bonus import UA, http
from lib import WORK, schrijf_json


VARIANT = r"plantaardig|vegan|biologisch|light|zongedroogd|lactose|lactofree|glutenvrij|protein|volkoren|wafel|knoflookboter|passata|puree"


def plat(s):
    """Kleine letters zonder accenten (crème fraîche == creme fraiche)."""
    return "".join(c for c in unicodedata.normalize("NFKD", s.lower()) if not unicodedata.combining(c))


def tokens(s):
    return [t for t in re.findall(r"[a-z0-9]+", plat(s)) if len(t) > 1 and t != "ah"]


def kies(producten, zoekterm):
    woorden = tokens(zoekterm)
    beste, beste_score = None, -1
    for rang, p in enumerate(producten):
        titel = plat(p.get("title", ""))
        score = 0
        if tokens(titel) == woorden:  # precies het basisproduct, bv. "AH Tomaten"
            score += 1.5
        if woorden and all(w in titel for w in woorden):
            score += 4
        elif woorden and woorden[0] in titel:
            score += 2
        if titel.startswith("ah "):
            score += 1
        # varianten (plantaardig, biologisch, zongedroogd, ...) hebben extra woorden: liever het basisproduct
        extra = [t for t in tokens(titel) if not any(w in t or t in w for w in woorden)]
        score -= 0.15 * len(extra)
        if re.search(VARIANT, titel) and not re.search(VARIANT, plat(zoekterm)):
            score -= 2
        score -= rang * 0.1
        if score > beste_score:
            beste, beste_score = p, score
    return beste


def main():
    pad = sys.argv[1] if len(sys.argv) > 1 else str(WORK / "menu.json")
    menu = json.load(open(pad, encoding="utf-8"))
    try:
        token = http("https://api.ah.nl/mobile-auth/v1/auth/token/anonymous", data=b'{"clientId":"appie"}',
                     headers={"Content-Type": "application/json", "User-Agent": UA}, pogingen=2)["access_token"]
    except Exception as e:
        print(f"AH niet bereikbaar ({e}); items zonder webshopId krijgen een zoeklink in de mail.")
        token = None
    headers = {"Authorization": f"Bearer {token}", "User-Agent": UA, "X-Application": "AHWEBSHOP"}
    cache = {}

    for d in menu["dagen"]:
        bonus_ids = {b["titel"].strip().lower(): b["webshopId"] for b in d.get("bonus", [])}
        for b in d.get("boodschappen", []):
            if b.get("webshopId"):
                print(f"  vast      {b['item']} -> wi{b['webshopId']}")
                continue
            if b.get("bonus") and b["item"].strip().lower() in bonus_ids:
                b["webshopId"] = bonus_ids[b["item"].strip().lower()]
                print(f"  bonus     {b['item']} -> wi{b['webshopId']}")
                continue
            if not token:
                continue
            q = b.get("zoekterm") or b["item"]
            if q not in cache:
                url = ("https://api.ah.nl/mobile-services/product/search/v2?size=10&sortOn=RELEVANCE&query="
                       + urllib.parse.quote(q))
                try:
                    cache[q] = kies(http(url, headers=headers, pogingen=2).get("products", []), q)
                except Exception as e:
                    print(f"  FOUT      {b['item']}: zoeken mislukt ({e})")
                    cache[q] = None
            p = cache[q]
            if p:
                b["webshopId"] = p["webshopId"]
                b["product_titel"] = p["title"]
                print(f"  gezocht   {b['item']} -> wi{p['webshopId']} {p['title']} ({p.get('salesUnitSize')})")
            else:
                print(f"  GEEN      {b['item']} (zoekterm '{q}') -> zoeklink in de mail")

    schrijf_json(WORK / "menu.json" if pad == str(WORK / "menu.json") else __import__("pathlib").Path(pad), menu)
    print("\nControleer de gekozen producten hierboven. Klopt er een niet: zet in work/menu.json bij dat item een "
          "betere `zoekterm` (bv. 'AH kookroom') en verwijder het `webshopId`, of zet het juiste `webshopId` vast, "
          "en draai dit script opnieuw.")


if __name__ == "__main__":
    main()
