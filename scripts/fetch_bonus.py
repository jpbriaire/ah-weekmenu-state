#!/usr/bin/env python3
"""Haalt de AH-bonus 'vanaf maandag' op en schrijft een compacte lijst.

Gebruik:  python3 scripts/fetch_bonus.py [--week 2026-W50]
Uitvoer:  work/bonus.json (voor deze run) en bonus/<week>.json (bewaard in de repo)
          plus een compacte lijst op stdout (vlees volledig, rest per categorie).
Exitcode: 0 = gelukt, 2 = AH blokkeert (Akamai) -> ga verder in modus 'zonder-bonus'.
"""
import argparse
import json
import sys
import time
import urllib.error
import urllib.request

from lib import BONUS, WORK, doelweek, schrijf_json

UA = "Appie/8.60.0 (iPhone; iOS 17.5; Scale/3.00)"
CATEGORIEEN = {"9344": "Vlees", "6401": "Groente/aardappelen", "1796": "Pasta/rijst/wereldkeuken",
               "1730": "Zuivel/eieren", "6409": "Soepen/sauzen/kruiden/olie"}
VELDEN = ("title", "webshopId", "bonusMechanism", "priceBeforeBonus", "currentPrice", "salesUnitSize",
          "subCategory")


def http(url, data=None, headers=None, pogingen=4):
    laatste = None
    for i in range(pogingen):
        req = urllib.request.Request(url, data=data, headers=headers or {})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                body = r.read()
            if body.lstrip()[:1] in (b"{", b"["):
                return json.loads(body)
            laatste = "geen JSON (waarschijnlijk Access Denied)"
        except urllib.error.HTTPError as e:
            laatste = f"HTTP {e.code}"
        except Exception as e:  # netwerkfout
            laatste = str(e)
        time.sleep(5 * (i + 1))
    raise RuntimeError(laatste)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--week", default=doelweek()["id"])
    args = ap.parse_args()

    try:
        token = http("https://api.ah.nl/mobile-auth/v1/auth/token/anonymous",
                     data=b'{"clientId":"appie"}',
                     headers={"Content-Type": "application/json", "User-Agent": UA})["access_token"]
    except Exception as e:
        print(f"GEBLOKKEERD: token ophalen mislukt ({e}). Ga verder zonder bonus.")
        sys.exit(2)

    headers = {"Authorization": f"Bearer {token}", "User-Agent": UA, "X-Application": "AHWEBSHOP"}
    gezien, items, fouten = set(), [], []
    for cat, naam in CATEGORIEEN.items():
        for page in range(3):  # API-limiet: (page x size) + size <= 3000
            url = f"https://api.ah.nl/mobile-services/product/search/v2?taxonomyId={cat}&page={page}&size=1000"
            try:
                data = http(url, headers=headers)
            except Exception as e:
                fouten.append(f"{naam} p{page}: {e}")
                continue
            producten = data.get("products", [])
            for p in producten:
                mech = p.get("bonusMechanism") or ""
                if not (p.get("isBonus") and p.get("bonusPeriodDescription") == "vanaf maandag"):
                    continue
                if "volume voordeel" in mech.lower() or p.get("webshopId") in gezien:
                    continue
                gezien.add(p.get("webshopId"))
                item = {k: p.get(k) for k in VELDEN}
                item["categorie"] = naam
                items.append(item)
            if len(producten) < 1000:
                break

    if not items:
        print("GEBLOKKEERD: geen bonusproducten opgehaald. Fouten: " + "; ".join(fouten))
        sys.exit(2)

    out = {"week": args.week, "aantal": len(items), "fouten": fouten, "producten": items}
    schrijf_json(WORK / "bonus.json", out)
    schrijf_json(BONUS / f"{args.week}.json", out)

    print(f"{len(items)} bonusproducten 'vanaf maandag' (zonder volume voordeel) voor {args.week}.")
    if fouten:
        print("Let op, deels mislukt: " + "; ".join(fouten))
    for naam in CATEGORIEEN.values():
        groep = [i for i in items if i["categorie"] == naam]
        print(f"\n=== {naam} ({len(groep)}) ===")
        for i in groep:
            prijs = i.get("currentPrice") or i.get("priceBeforeBonus")
            if naam == "Vlees":  # vlees volledig, zodat alle gewone deals zichtbaar zijn
                print(f"wi{i['webshopId']} | {i['title']} | {i.get('subCategory')} | {i['bonusMechanism']} | "
                      f"€{prijs} (was €{i.get('priceBeforeBonus')}) | {i.get('salesUnitSize')}")
            else:  # rest compact
                print(f"wi{i['webshopId']} | {i['title']} | {i['bonusMechanism']} | €{prijs}")


if __name__ == "__main__":
    main()
