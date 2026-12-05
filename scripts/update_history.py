#!/usr/bin/env python3
"""Slaat het verstuurde menu op en bouwt weekmenu-geschiedenis.md opnieuw op.

Gebruik:  python3 scripts/update_history.py work/menu.json --verzonden 2026-12-05 [--opmerking "..."]
          python3 scripts/update_history.py --alleen-md     (alleen de markdown opnieuw opbouwen)

weken/<jaar>-W<week>.json is de bron. weekmenu-geschiedenis.md wordt daaruit gegenereerd
(nieuwste week bovenaan) en is wat de site leest. Per dag het vaste regelformaat:
- {Dag} {DD-MM}: {gerecht} — eiwit: {product} ({label}) — recept: {url}
"""
import argparse
import json

from lib import GESCHIEDENIS, WEKEN, ddmm, laad_weken, schrijf_json, week_id

LABELS = {"kip": "kip", "varken": "varken", "rund": "rund", "gehakt": "rund/varken", "worst": "worst",
          "vega": "vegetarisch", "kalkoen": "kalkoen"}


def regel(d):
    label = d.get("eiwit_label")
    if label is None:  # niet opgegeven: afleiden uit eiwit_type ("" = bewust zonder haakjes, oude weken)
        label = LABELS.get(d.get("eiwit_type"), d.get("eiwit_type", ""))
    s = f"- {d['dag']} {ddmm(d['datum'])}: {d['gerecht']} — eiwit: {d.get('eiwit_product', '')}"
    if label:
        s += f" ({label})"
    if d.get("recept_url"):
        s += f" — recept: {d['recept_url']}"
    return s


def bouw_md():
    delen = ["# Weekmenu-geschiedenis", "",
             "<!-- Gegenereerd uit weken/*.json door scripts/update_history.py. Niet met de hand bewerken. -->", ""]
    for w in laad_weken():
        delen.append(f"## Week {w['week']} ({w['jaar']}) — {ddmm(w['van'])} t/m {ddmm(w['tot'])}")
        v = f"Verzonden: {w.get('verzonden', '')}"
        if w.get("opmerking"):
            v += f" ({w['opmerking']})"
        delen.append(v)
        delen.append("")
        delen += [regel(d) for d in w["dagen"]]
        delen.append("")
    GESCHIEDENIS.write_text("\n".join(delen), encoding="utf-8")
    print(f"weekmenu-geschiedenis.md opnieuw opgebouwd ({len(laad_weken())} weken).")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("menu", nargs="?")
    ap.add_argument("--verzonden")
    ap.add_argument("--opmerking")
    ap.add_argument("--alleen-md", action="store_true")
    args = ap.parse_args()
    if not args.alleen_md:
        if not (args.menu and args.verzonden):
            ap.error("menu.json en --verzonden zijn verplicht")
        menu = json.load(open(args.menu, encoding="utf-8"))
        menu["verzonden"] = args.verzonden
        if args.opmerking:
            menu["opmerking"] = args.opmerking
        doel = WEKEN / f"{week_id(menu['jaar'], menu['week'])}.json"
        schrijf_json(doel, menu)
        print(f"Opgeslagen: {doel.relative_to(doel.parent.parent)}")
    bouw_md()


if __name__ == "__main__":
    main()
