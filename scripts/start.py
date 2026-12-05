#!/usr/bin/env python3
"""Eerste stap van elke run: welke week, al gedaan, en wat stond er de laatste 2 weken op het menu.

Gebruik:  python3 scripts/start.py [--datum 2026-12-05]
Exitcode: 0 = ga door, 3 = deze week staat al in weken/ (al verstuurd) -> stoppen.
"""
import argparse
import datetime as dt

from lib import WEKEN, doelweek, laad_weken, week_id, ddmm


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--datum")
    args = ap.parse_args()
    vandaag = dt.date.fromisoformat(args.datum) if args.datum else dt.date.today()
    w = doelweek(vandaag)
    print(f"Doelweek: {w['id']} (week {w['week']}), {ddmm(w['van'])} t/m {ddmm(w['tot'])}. Vandaag: {vandaag}.")

    if (WEKEN / f"{w['id']}.json").exists():
        print(f"STOP: weken/{w['id']}.json bestaat al, het menu voor deze week is al verstuurd.")
        raise SystemExit(3)

    eerder = [x for x in laad_weken() if week_id(x["jaar"], x["week"]) < w["id"]][:2]
    print("\nGerechten van de laatste 2 weken (niet herhalen, eiwit mag wel terugkomen):")
    for x in eerder:
        print(f"Week {x['week']}:")
        for d in x["dagen"]:
            print(f"  - {d['gerecht']} [{d.get('eiwit_type', '?')}]")
    print(f"\nJSON-sjabloon voor work/menu.json: jaar={w['jaar']}, week={w['week']}, van={w['van']}, tot={w['tot']}")


if __name__ == "__main__":
    main()
