#!/usr/bin/env python3
"""Controleert of de verstuurde mail echt het menu bevat (tegen een kapotte of lege mail).

Gebruik:  python3 scripts/check_sent.py work/sent.json [work/menu.json]
          work/sent.json = het resultaat van Gmail get_message (FULL_CONTENT) op het verstuurde bericht.
Exitcode: 0 = in orde, 1 = de mail mist inhoud.
"""
import html
import json
import sys

from lib import WORK


def main():
    sent = json.load(open(sys.argv[1], encoding="utf-8"))
    menu = json.load(open(sys.argv[2] if len(sys.argv) > 2 else WORK / "menu.json", encoding="utf-8"))
    body = html.unescape(sent.get("htmlBody") or "")
    fouten = []
    if len(body) < 5000:
        fouten.append(f"HTML-body is maar {len(body)} tekens.")
    if "PLACEHOLDER" in body.upper():
        fouten.append("HTML-body bevat een placeholder.")
    for d in menu["dagen"]:
        if d["gerecht"] not in body:
            fouten.append(f"Gerecht ontbreekt in de mail: {d['gerecht']}")
    if "Boodschappenlijst" not in body:
        fouten.append("Boodschappenlijst ontbreekt in de mail.")
    for f in fouten:
        print("FOUT:", f)
    if fouten:
        sys.exit(1)
    print("Verstuurde mail bevat het volledige menu.")


if __name__ == "__main__":
    main()
