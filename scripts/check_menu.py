#!/usr/bin/env python3
"""Controleert work/menu.json tegen REGELS.md vóór er iets verstuurd wordt.

Gebruik:  python3 scripts/check_menu.py [work/menu.json]
Exitcode: 0 = in orde (eventueel met waarschuwingen), 1 = fouten -> menu aanpassen en opnieuw controleren.
"""
import datetime as dt
import json
import re
import sys

from lib import (BIJGERECHT_TYPES, DAGEN, EIWIT_GROEP, EIWIT_TYPES, WORK, ZETMEEL, laad_weken, lijkt_op,
                 week_id)

# Eiwit/lijnen die nooit mogen (ook niet met korting)
NIET_EIWIT = [r"\beend", r"\bhert", r"\bree(bout|rug|vlees)?\b", r"\bhaas\b", r"\bhazen", r"\beverzwijn",
              r"\bwild\b", r"\bwildvlees", r"\blam(s|svlees|sbout|shaas|skotelet|sgehakt|sracks?)?\b",
              r"\bkalf", r"\bkalfs", r"\bkonijn", r"\bexcellent\b", r"ib[eé]rico", r"\bwagyu", r"picanha",
              r"dry ?aged", r"\bkwartel", r"\bparelhoen", r"\bfazant"]
# Ingrediënten die nooit mogen
VERBODEN = [r"\bvis\b", r"\bvissen\b", r"vissaus", r"fish ?sauce", r"\bzalm", r"\btonijn", r"\bkabeljauw",
            r"\bpangasius", r"\bkoolvis", r"\bmakreel", r"\bharing", r"\bansjovis", r"\bgarnaal", r"\bgarnalen",
            r"\bscampi", r"\bmosselen", r"\bschaaldier", r"\bkrab\b", r"\bkreeft", r"\binktvis", r"\bcalamar",
            r"champignon", r"\bpaddenstoel", r"\bshiitake", r"\boesterzwam", r"\bfunghi",
            r"\bporcini", r"\btruffel", r"\btartufo"]
RECEPT_RE = re.compile(r"^https://www\.ah\.nl/allerhande/recept/R-R\d+(/[\w\-]+)?$")


def zoek(patronen, tekst):
    return [p for p in patronen if re.search(p, tekst, re.I)]


def main():
    pad = sys.argv[1] if len(sys.argv) > 1 else str(WORK / "menu.json")
    menu = json.load(open(pad, encoding="utf-8"))
    fouten, waarsch = [], []

    dagen = menu.get("dagen", [])
    if len(dagen) != 5:
        fouten.append(f"Er moeten precies 5 dagen zijn, nu {len(dagen)}.")
    van = dt.date.fromisoformat(menu["van"])
    if van.weekday() != 0:
        fouten.append(f"'van' ({menu['van']}) is geen maandag.")
    if menu.get("bron") not in ("bonus", "zonder-bonus"):
        fouten.append("'bron' moet 'bonus' of 'zonder-bonus' zijn.")

    for i, d in enumerate(dagen):
        label = f"{d.get('dag', '?')} ({d.get('gerecht', '?')})"
        verwacht = (van + dt.timedelta(days=i)).isoformat()
        if d.get("dag") != DAGEN[i] or d.get("datum") != verwacht:
            fouten.append(f"Dag {i + 1} moet {DAGEN[i]} {verwacht} zijn, nu {d.get('dag')} {d.get('datum')}.")
        if d.get("eiwit_type") not in EIWIT_TYPES:
            fouten.append(f"{label}: eiwit_type '{d.get('eiwit_type')}' is niet toegestaan "
                          f"(kies uit {sorted(EIWIT_TYPES)}).")
        if d.get("bijgerecht_type") not in BIJGERECHT_TYPES:
            fouten.append(f"{label}: bijgerecht_type '{d.get('bijgerecht_type')}' onbekend "
                          f"(kies uit {sorted(BIJGERECHT_TYPES)}).")
        tekst = " ".join([d.get("gerecht", ""), d.get("eiwit_product", ""), d.get("bijgerecht", "")] +
                         [b.get("titel", "") for b in d.get("bonus", [])] +
                         [b.get("item", "") for b in d.get("boodschappen", [])])
        for p in zoek(NIET_EIWIT, tekst):
            fouten.append(f"{label}: staat op de NIET-lijst (patroon {p}).")
        for p in zoek(VERBODEN, tekst):
            fouten.append(f"{label}: verboden ingrediënt (patroon {p}).")
        if not RECEPT_RE.match(d.get("recept_url", "")):
            fouten.append(f"{label}: recept_url ontbreekt of is geen Allerhande-receptlink.")
        if menu.get("bron") == "bonus" and not d.get("bonus"):
            waarsch.append(f"{label}: geen bonusproduct gekoppeld.")
        for b in d.get("bonus", []):
            if not str(b.get("webshopId", "")).isdigit():
                fouten.append(f"{label}: bonusproduct '{b.get('titel')}' mist een numeriek webshopId.")
        if not d.get("boodschappen"):
            fouten.append(f"{label}: boodschappenlijst ontbreekt.")
        kosten = d.get("eiwit_kosten")
        if isinstance(kosten, (int, float)) and kosten > 12:
            waarsch.append(f"{label}: eiwit kost €{kosten:.2f}, richtlijn is max ~€10.")
        if (d.get("tijd_min") or 0) > 45:
            waarsch.append(f"{label}: {d.get('tijd_min')} min, richtlijn is ~30 en nooit stoofvlees > 45 min.")

    types = [d.get("eiwit_type") for d in dagen]
    groepen = [EIWIT_GROEP.get(t) for t in types]
    bij = [d.get("bijgerecht_type") for d in dagen]

    # Verdeling
    telling = {g: groepen.count(g) for g in ("kip", "varken", "rund", "vega")}
    if types.count("kalkoen") > 1:
        fouten.append("Kalkoen staat er vaker dan 1x in.")
    if telling["vega"] > 1:
        fouten.append(f"Vegetarisch {telling['vega']}x, max 1x.")
    for g in ("kip", "varken"):
        if telling[g] > 2:
            fouten.append(f"{g.capitalize()} {telling[g]}x, richtlijn is 1-2x.")
        if telling[g] == 0:
            waarsch.append(f"Geen {g} deze week (richtlijn 1-2x).")
    if telling["rund"] == 0:
        waarsch.append("Geen rund/gehakt deze week (richtlijn 1x).")
    if telling["rund"] > 2:
        fouten.append(f"Rund/gehakt {telling['rund']}x, richtlijn is 1x.")
    for i in range(1, len(dagen)):
        if groepen[i] and groepen[i] == groepen[i - 1]:
            fouten.append(f"{DAGEN[i - 1]} en {DAGEN[i]} hebben allebei {groepen[i]}.")

    # Bijgerechten
    zetmeel = [b in ZETMEEL for b in bij]
    if sum(zetmeel) > 3:
        fouten.append(f"Zetmeel (pasta/rijst/aardappel/noedels/couscous) {sum(zetmeel)}x, max 3x.")
    if bij.count("brood") > 1:
        fouten.append(f"Brood als bijgerecht {bij.count('brood')}x, max 1x.")
    for i in range(1, len(dagen)):
        if bij[i] in ZETMEEL and bij[i] == bij[i - 1]:
            fouten.append(f"{DAGEN[i - 1]} en {DAGEN[i]} hebben allebei {bij[i]}.")
        elif zetmeel[i] and zetmeel[i - 1]:
            waarsch.append(f"{DAGEN[i - 1]} en {DAGEN[i]} hebben allebei zetmeel (liever niet op rij).")

    # Herhaling: laatste 2 weken vóór deze week
    huidige = week_id(menu["jaar"], menu["week"])
    eerder = [w for w in laad_weken() if week_id(w["jaar"], w["week"]) < huidige][:2]
    for d in dagen:
        for w in eerder:
            for e in w["dagen"]:
                score = lijkt_op(d.get("gerecht", ""), e["gerecht"])
                if score >= 0.5:
                    fouten.append(f"'{d.get('gerecht')}' lijkt op '{e['gerecht']}' uit week {w['week']} "
                                  f"(overlap {score:.0%}).")
    namen = [d.get("gerecht", "") for d in dagen]
    for i in range(len(namen)):
        for j in range(i + 1, len(namen)):
            if lijkt_op(namen[i], namen[j]) >= 0.5:
                fouten.append(f"'{namen[i]}' en '{namen[j]}' lijken te veel op elkaar.")

    if not 3 <= len(menu.get("tips", [])) <= 5:
        waarsch.append("Er horen 3-5 praktische tips in het menu.")

    for w in waarsch:
        print("WAARSCHUWING:", w)
    for f in fouten:
        print("FOUT:", f)
    if fouten:
        print(f"\n{len(fouten)} fout(en). Pas work/menu.json aan en draai de controle opnieuw. NIET versturen.")
        sys.exit(1)
    print(f"\nMenu in orde ({len(waarsch)} waarschuwing(en)). Eiwit: {telling}. "
          f"Bijgerechten: {', '.join(bij)}.")


if __name__ == "__main__":
    main()
