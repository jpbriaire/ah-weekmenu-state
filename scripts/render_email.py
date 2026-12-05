#!/usr/bin/env python3
"""Maakt de mail (HTML + platte tekst + onderwerp) uit work/menu.json.

Gebruik:  python3 scripts/render_email.py [work/menu.json]
Uitvoer:  work/email.html, work/email.txt, work/onderwerp.txt

De HTML is een tabel-layout met bgcolor en alleen inline styles: de Gmail-tool verwijdert
<style>, class=, <html>/<head>/<body> en de CSS-property background.
"""
import html
import json
import re
import sys
from collections import OrderedDict

from lib import SITE_URL, WORK, ddmm

AFDELINGEN = ["Vlees en vega", "Groente en fruit", "Zuivel en eieren", "Pasta, rijst en wereldkeuken",
              "Brood", "Houdbaar en sauzen", "Kruiden en overig"]

BLAUW = "#0055a8"
PILL = (f"display:inline-block;border:1px solid {BLAUW};border-radius:20px;padding:6px 12px;font-size:13px;"
        f"color:{BLAUW};font-weight:700;text-decoration:none;margin:0 7px 7px 0")
KNOP = (f"display:inline-block;border:1.5px solid {BLAUW};border-radius:6px;padding:10px 20px;font-size:14px;"
        f"font-weight:700;color:{BLAUW};text-decoration:none")
KAART = "border:0.5px solid #e0e0e0;border-top:none;padding:22px 24px"


def e(s):
    return html.escape(str(s), quote=True)


def product_url(webshop_id):
    return f"https://www.ah.nl/producten/product/wi{webshop_id}"


def tijdregel(d):
    delen = [f"⏰ {d['tijd_min']} min"] if d.get("tijd_min") else []
    if d.get("eiwit_type") == "vega":
        delen.append("vegetarisch")
    delen.append("volledig avondmaal")
    return " · ".join(delen)


def boodschappenlijst(menu):
    """Voegt de boodschappen van alle dagen samen, per afdeling."""
    per_afd = OrderedDict((a, OrderedDict()) for a in AFDELINGEN)
    for d in menu["dagen"]:
        for b in d.get("boodschappen", []):
            afd = b.get("afdeling") if b.get("afdeling") in per_afd else "Kruiden en overig"
            sleutel = b["item"].strip().lower()
            regel = per_afd[afd].setdefault(sleutel, {"item": b["item"].strip(), "hoeveelheden": [],
                                                       "bonus": False})
            if b.get("hoeveelheid"):
                regel["hoeveelheden"].append(b["hoeveelheid"])
            regel["bonus"] = regel["bonus"] or bool(b.get("bonus"))
    return [(a, list(items.values())) for a, items in per_afd.items() if items]


def bonus_totaal(menu):
    totaal = 0.0
    for d in menu["dagen"]:
        for b in d.get("bonus", []):
            if isinstance(b.get("prijs"), (int, float)):
                totaal += b["prijs"] * (b.get("aantal") or 1)
    return totaal


def eur(x):
    return f"€{x:.2f}".replace(".", ",")


def main():
    pad = sys.argv[1] if len(sys.argv) > 1 else str(WORK / "menu.json")
    menu = json.load(open(pad, encoding="utf-8"))
    van, tot = ddmm(menu["van"]), ddmm(menu["tot"])
    zonder_bonus = menu.get("bron") == "zonder-bonus"
    lijst = boodschappenlijst(menu)
    totaal = bonus_totaal(menu)

    h = []
    h.append('<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr><td align="center">')
    h.append('<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
             'style="width:100%;max-width:600px;font-family:Arial,sans-serif">')
    h.append(f'  <tr><td bgcolor="{BLAUW}" style="padding:28px 32px;border-radius:12px 12px 0 0">')
    sub = menu.get("kop_opmerking") or "Elke zaterdag automatisch in je inbox"
    h.append(f'    <div style="font-size:13px;color:#ffffff;margin-bottom:8px;font-weight:400">{e(sub)}</div>')
    h.append(f'    <div style="font-size:24px;font-weight:700;color:#ffffff;line-height:1.3">'
             f'Weekmenu week {menu["week"]} &mdash; {van} t/m {tot}</div>')
    h.append('  </td></tr>')
    if zonder_bonus:
        h.append(f'  <tr><td bgcolor="#fff8e6" style="{KAART};font-size:14px;color:#5a4000;line-height:1.5">'
                 'AH was vanochtend niet bereikbaar, dus dit menu is zonder bonusaanbiedingen samengesteld.</td></tr>')

    for d in menu["dagen"]:
        h.append(f'  <tr><td bgcolor="#ffffff" style="{KAART}">')
        h.append(f'    <div style="font-size:12px;font-weight:700;text-transform:uppercase;letter-spacing:1.2px;'
                 f'color:{BLAUW};margin-bottom:8px">{e(d["dag"])} {ddmm(d["datum"])}</div>')
        h.append(f'    <div style="font-size:20px;font-weight:700;color:#1a1a1a;margin-bottom:6px;line-height:1.3">'
                 f'{e(d["gerecht"])}</div>')
        h.append(f'    <div style="font-size:13px;color:#666666;margin:0 0 14px 0">{e(tijdregel(d))}</div>')
        if d.get("bonus"):
            h.append('    <div style="margin-bottom:18px">')
            for b in d["bonus"]:
                h.append(f'      <a href="{product_url(b["webshopId"])}" style="{PILL}">'
                         f'{e(b["titel"])} &mdash; {e(b["deal"])}</a>')
            h.append('    </div>')
        h.append(f'    <a href="{e(d["recept_url"])}" style="{KNOP}">&#128214; Bekijk recept</a>')
        h.append('  </td></tr>')

    # Boodschappenlijst
    h.append(f'  <tr><td bgcolor="#f4f8fc" style="{KAART}">')
    h.append(f'    <div style="font-size:15px;font-weight:700;color:{BLAUW};margin-bottom:4px">&#128722; Boodschappenlijst</div>')
    h.append('    <div style="font-size:12px;color:#666666;margin-bottom:10px">Voor 4 personen, ma t/m vr. '
             '&#9733; = in de bonus.' + (f' Bonusproducten samen ca. {eur(totaal)}.' if totaal else '') + '</div>')
    for afd, items in lijst:
        h.append(f'    <div style="font-size:13px;font-weight:700;color:#1a1a1a;margin:10px 0 4px 0">{e(afd)}</div>')
        for it in items:
            hv = " + ".join(it["hoeveelheden"])
            ster = "&#9733; " if it["bonus"] else ""
            h.append(f'    <div style="font-size:14px;color:#333333;padding:2px 0;line-height:1.4">'
                     f'&#9744; {ster}{e(it["item"])}' + (f' <span style="color:#888888">({e(hv)})</span>' if hv else "")
                     + '</div>')
    h.append('  </td></tr>')

    # Tips
    h.append('  <tr><td bgcolor="#fff8e6" style="border:0.5px solid #ffc107;border-top:none;'
             'border-radius:0 0 12px 12px;padding:22px 24px">')
    h.append('    <div style="font-size:15px;font-weight:700;color:#7a5700;margin-bottom:12px">&#128161; Tips deze week</div>')
    for t in menu.get("tips", []):
        h.append(f'    <div style="font-size:14px;color:#5a4000;padding:5px 0;line-height:1.5">&bull; {e(t)}</div>')
    h.append('  </td></tr>')
    h.append('  <tr><td style="font-size:12px;color:#aaa;text-align:center;padding-top:14px;line-height:1.6">'
             f'Alle weekmenu\'s terugkijken: <a href="{SITE_URL}" style="color:#888888">{SITE_URL}</a><br>'
             'Automatisch gemaakt op basis van de AH-bonus &mdash; elke zaterdag in je inbox.</td></tr>')
    h.append('</table>')
    h.append('</td></tr></table>')
    html_out = "\n".join(h) + "\n"

    # Platte tekst
    t = [f"WEEKMENU WEEK {menu['week']} — {van} t/m {tot}", ""]
    if zonder_bonus:
        t += ["AH was vanochtend niet bereikbaar, dus dit menu is zonder bonusaanbiedingen samengesteld.", ""]
    for d in menu["dagen"]:
        t.append(f"{d['dag'].upper()} {ddmm(d['datum'])} — {d['gerecht']}")
        t.append(tijdregel(d))
        for b in d.get("bonus", []):
            t.append(f"Bonus: {b['titel']} — {b['deal']} — {product_url(b['webshopId'])}")
        t.append(f"Recept: {d['recept_url']}")
        t.append("")
    t.append("BOODSCHAPPENLIJST (4 personen, * = bonus)" + (f" — bonusproducten ca. {eur(totaal)}" if totaal else ""))
    for afd, items in lijst:
        t.append(f"{afd}:")
        for it in items:
            hv = " + ".join(it["hoeveelheden"])
            t.append(f"  [ ] {'*' if it['bonus'] else ''}{it['item']}" + (f" ({hv})" if hv else ""))
    t.append("")
    t.append("TIPS")
    t += [f"• {x}" for x in menu.get("tips", [])]
    t += ["", f"Alle weekmenu's: {SITE_URL}"]
    txt_out = "\n".join(t) + "\n"

    # Zelfcontrole op wat Gmail wegfiltert of wat op een fout wijst
    problemen = [p for p in (r"<style", r'class="', r"<html", r"<head", r"<body", r"background:",
                             r"background-color", r"PLACEHOLDER", r"\{[a-z_]+\}") if re.search(p, html_out, re.I)]
    if problemen:
        print("FOUT in gegenereerde HTML:", problemen)
        sys.exit(1)

    onderwerp = f"🛒 Weekmenu week {menu['week']} — {van} t/m {tot}"
    WORK.mkdir(exist_ok=True)
    (WORK / "email.html").write_text(html_out, encoding="utf-8")
    (WORK / "email.txt").write_text(txt_out, encoding="utf-8")
    (WORK / "onderwerp.txt").write_text(onderwerp + "\n", encoding="utf-8")
    print(f"Mail gemaakt: work/email.html ({len(html_out)} tekens), work/email.txt, onderwerp: {onderwerp}")


if __name__ == "__main__":
    main()
