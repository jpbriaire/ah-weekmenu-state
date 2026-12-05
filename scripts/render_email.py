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
import urllib.parse
from collections import OrderedDict

from lib import SITE_URL, WORK, ddmm

AFDELINGEN = ["Vlees en vega", "Groente en fruit", "Zuivel en eieren", "Pasta, rijst en wereldkeuken",
              "Brood", "Houdbaar en sauzen", "Kruiden en overig"]

# Design 2.5, app Feed (zelfde als de site): neutraal, violet accent, eiwitkleuren als op de site.
BG, SURFACE, INK, INK2, INK3, HAIR = "#f4f4f2", "#ffffff", "#141518", "#55575b", "#6c6d70", "#ebebea"
ACCENT, WARN_BG, WARN_INK = "#6a4fd6", "#fbf0cc", "#5c4400"
FONT = "Geist,-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif"
EIWIT_KLEUR = {"kip": "#eda100", "kalkoen": "#eda100", "varken": "#bd4579", "worst": "#bd4579",
               "rund": "#eb6834", "gehakt": "#eb6834", "vega": "#1baf7a"}
EIWIT_NAAM = {"kip": "kip", "kalkoen": "kalkoen", "varken": "varken", "worst": "worst", "rund": "rund",
              "gehakt": "gehakt", "vega": "vega"}
MAANDEN = ["januari", "februari", "maart", "april", "mei", "juni", "juli", "augustus", "september", "oktober",
           "november", "december"]
KAART = f"border-radius:16px;padding:22px 22px"


def e(s):
    return html.escape(str(s), quote=True)


def product_url(webshop_id):
    return f"https://www.ah.nl/producten/product/wi{webshop_id}"


def zoek_url(item):
    return "https://www.ah.nl/zoeken?query=" + urllib.parse.quote(item)


def datum_lang(iso):
    j, m, d = (int(x) for x in iso.split("-"))
    return d, MAANDEN[m - 1]


def periode(menu):
    d1, m1 = datum_lang(menu["van"])
    d2, m2 = datum_lang(menu["tot"])
    return f"{d1} t/m {d2} {m2}" if m1 == m2 else f"{d1} {m1} t/m {d2} {m2}"


def meta(d):
    delen = [f"{d['tijd_min']} min"] if d.get("tijd_min") else []
    if d.get("eiwit_type") in EIWIT_NAAM:
        delen.append(EIWIT_NAAM[d["eiwit_type"]])
    if d.get("bijgerecht_type") and d["bijgerecht_type"] != "geen":
        delen.append(d["bijgerecht_type"])
    return " · ".join(delen)


def tijdregel(d):  # tekstversie
    return meta(d)


def combineer(hoeveelheden):
    """'1' + '1' -> '2', '200 g' + '100 g' -> '300 g'; anders samen met ' + '."""
    if not hoeveelheden:
        return ""
    delen = [re.match(r"^\s*(\d+(?:[.,]\d+)?)\s*(.*?)\s*$", h) for h in hoeveelheden]
    if len(hoeveelheden) > 1 and all(delen) and len({m.group(2) for m in delen}) == 1:
        som = sum(float(m.group(1).replace(",", ".")) for m in delen)
        getal = str(int(som)) if som == int(som) else f"{som:g}".replace(".", ",")
        return f"{getal} {delen[0].group(2)}".strip()
    uniek = list(OrderedDict.fromkeys(h.strip() for h in hoeveelheden))
    return " + ".join(uniek)


def boodschappenlijst(menu):
    """Alle boodschappen van de week samengevoegd (op product, anders op naam), gesorteerd op afdeling."""
    regels = OrderedDict()
    for d in menu["dagen"]:
        for b in d.get("boodschappen", []):
            sleutel = f"wi{b['webshopId']}" if b.get("webshopId") else b["item"].strip().lower()
            r = regels.setdefault(sleutel, {"item": b["item"].strip(), "hoeveelheden": [], "bonus": False,
                                            "afdeling": b.get("afdeling") if b.get("afdeling") in AFDELINGEN
                                            else "Kruiden en overig",
                                            "url": product_url(b["webshopId"]) if b.get("webshopId")
                                            else zoek_url(b.get("zoekterm") or b["item"])})
            if b.get("hoeveelheid"):
                r["hoeveelheden"].append(b["hoeveelheid"])
            r["bonus"] = r["bonus"] or bool(b.get("bonus"))
    for r in regels.values():
        r["hoeveelheid"] = combineer(r["hoeveelheden"])
    return sorted(regels.values(), key=lambda r: AFDELINGEN.index(r["afdeling"]))


def bonus_totaal(menu):
    totaal = 0.0
    for d in menu["dagen"]:
        for b in d.get("bonus", []):
            if isinstance(b.get("prijs"), (int, float)):
                totaal += b["prijs"] * (b.get("aantal") or 1)
    return totaal


def eur(x):
    return f"€{x:.2f}".replace(".", ",")


def tussenruimte(h, px=12):
    h.append(f'  <tr><td height="{px}" style="font-size:0;line-height:0">&nbsp;</td></tr>')


def main():
    pad = sys.argv[1] if len(sys.argv) > 1 else str(WORK / "menu.json")
    menu = json.load(open(pad, encoding="utf-8"))
    van, tot = ddmm(menu["van"]), ddmm(menu["tot"])
    zonder_bonus = menu.get("bron") == "zonder-bonus"
    lijst = boodschappenlijst(menu)
    totaal = bonus_totaal(menu)
    dagen = menu["dagen"]

    h = []
    h.append(f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="{BG}">'
             f'<tr><td align="center" bgcolor="{BG}" style="padding:16px 10px 28px">')
    h.append(f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
             f'style="width:100%;max-width:600px;font-family:{FONT};color:{INK}">')

    # Kop: merk, week, periode, samenvatting en de verdeling van de week als balk (zoals op de site)
    h.append(f'  <tr><td bgcolor="{SURFACE}" style="{KAART}">')
    h.append(f'    <div style="font-size:11px;font-weight:600;letter-spacing:.16em;color:{ACCENT};margin-bottom:14px">'
             f'FEED &middot; WEEKMENU</div>')
    h.append(f'    <div style="font-size:30px;font-weight:500;letter-spacing:-.03em;line-height:1.1;color:{INK}">'
             f'Week {menu["week"]}</div>')
    h.append(f'    <div style="font-size:16px;color:{INK2};margin-top:4px">{e(periode(menu))}</div>')
    if menu.get("kop_opmerking"):
        h.append(f'    <div style="font-size:13px;color:{INK3};margin-top:8px">{e(menu["kop_opmerking"])}</div>')
    h.append('    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
             'style="margin-top:20px;table-layout:fixed"><tr>')
    for i, d in enumerate(dagen):
        kleur = EIWIT_KLEUR.get(d.get("eiwit_type"), "#d3d1c7")
        rand = "border-left:3px solid #ffffff;" if i else ""
        h.append(f'      <td height="8" bgcolor="{kleur}" style="{rand}font-size:0;line-height:0">&nbsp;</td>')
    h.append('    </tr><tr>')
    for d in dagen:
        h.append(f'      <td valign="top" style="font-size:11px;line-height:1.4;color:{INK3};padding-top:6px">'
                 f'{e(d["dag"][:2].lower())}<br><span style="color:{INK2}">'
                 f'{e(EIWIT_NAAM.get(d.get("eiwit_type"), ""))}</span></td>')
    h.append('    </tr></table>')
    if totaal and not zonder_bonus:
        h.append(f'    <div style="font-size:13px;color:{INK2};margin-top:14px">Bonusproducten deze week samen '
                 f'ca. {eur(totaal)}. Boodschappenlijst staat onderaan.</div>')
    h.append('  </td></tr>')

    if zonder_bonus:
        tussenruimte(h)
        h.append(f'  <tr><td bgcolor="{WARN_BG}" style="border-radius:10px;padding:14px 18px;font-size:14px;'
                 f'color:{WARN_INK};line-height:1.5">AH was vanochtend niet bereikbaar, dus dit menu is zonder '
                 f'bonusaanbiedingen samengesteld.</td></tr>')

    # Dagen
    for d in dagen:
        tussenruimte(h)
        kleur = EIWIT_KLEUR.get(d.get("eiwit_type"), "#d3d1c7")
        h.append(f'  <tr><td bgcolor="{SURFACE}" style="{KAART}">')
        h.append(f'    <div style="font-size:12px;font-weight:500;letter-spacing:.08em;color:{INK3};margin-bottom:6px">'
                 f'<span style="color:{kleur};font-size:13px">&#9679;</span>&nbsp; '
                 f'{e(d["dag"].upper())} {ddmm(d["datum"])}</div>')
        h.append(f'    <div style="font-size:20px;font-weight:500;letter-spacing:-.015em;line-height:1.3;color:{INK}">'
                 f'{e(d["gerecht"])}</div>')
        h.append(f'    <div style="font-size:13px;color:{INK2};margin-top:4px">{e(meta(d))}</div>')
        if d.get("bonus"):
            h.append(f'    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
                     f'style="margin-top:14px">')
            for b in d["bonus"]:
                h.append(f'      <tr><td style="border-top:1px solid {HAIR};padding:8px 0;font-size:13px;line-height:1.4">'
                         f'<a href="{product_url(b["webshopId"])}" style="color:{INK2};text-decoration:none">'
                         f'{e(b["titel"])}</a></td>'
                         f'<td align="right" valign="top" style="border-top:1px solid {HAIR};padding:8px 0 8px 12px;'
                         f'font-size:13px;line-height:1.4;font-weight:500;color:{ACCENT};white-space:nowrap">'
                         f'{e(b["deal"])}</td></tr>')
            h.append('    </table>')
        h.append(f'    <table role="presentation" cellpadding="0" cellspacing="0" border="0" style="margin-top:14px">'
                 f'<tr><td bgcolor="{ACCENT}" style="border-radius:999px">'
                 f'<a href="{e(d["recept_url"])}" style="display:inline-block;padding:10px 20px;font-size:14px;'
                 f'font-weight:500;color:#ffffff;text-decoration:none">Bekijk recept &rarr;</a></td></tr></table>')
        h.append('  </td></tr>')

    # Tips
    if menu.get("tips"):
        tussenruimte(h)
        h.append(f'  <tr><td bgcolor="{SURFACE}" style="{KAART}">')
        h.append(f'    <div style="font-size:18px;font-weight:500;letter-spacing:-.015em;color:{INK};margin-bottom:6px">Tips</div>')
        for i, tip in enumerate(menu["tips"]):
            rand = f"border-top:1px solid {HAIR};" if i else ""
            h.append(f'    <div style="{rand}font-size:14px;color:{INK2};padding:10px 0;line-height:1.5">{e(tip)}</div>')
        h.append('  </td></tr>')

    # Boodschappenlijst: één kolom per afdeling, naam links (link naar het product, opent in de Appie-app),
    # hoeveelheid rechts. Rijen van ~40px, zodat je ze op de telefoon makkelijk aantikt.
    tussenruimte(h)
    h.append(f'  <tr><td bgcolor="{SURFACE}" style="{KAART}">')
    h.append(f'    <div style="font-size:18px;font-weight:500;letter-spacing:-.015em;color:{INK}">Boodschappenlijst</div>')
    h.append(f'    <div style="font-size:13px;color:{INK3};margin-top:4px;line-height:1.5">{len(lijst)} producten voor de '
             f'hele week. Tik op een product om het in de Appie-app op je lijstje te zetten.</div>')
    # Eerst wat in de bonus is (dat wil je niet vergeten), daarna de rest per afdeling.
    groepen = OrderedDict()
    for it in lijst:
        groepen.setdefault("In de bonus" if it["bonus"] else it["afdeling"], []).append(it)
    if "In de bonus" in groepen:
        groepen.move_to_end("In de bonus", last=False)
    for naam, items in groepen.items():
        kleur = ACCENT if naam == "In de bonus" else INK3
        h.append(f'    <div style="font-size:11px;font-weight:500;letter-spacing:.08em;color:{kleur};'
                 f'margin:22px 0 2px">{e(naam.upper())} &nbsp;<span style="color:{INK3};font-weight:400">'
                 f'{len(items)}</span></div>')
        h.append('    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">')
        for it in items:
            h.append(f'      <tr><td style="border-top:1px solid {HAIR};padding:10px 0;font-size:15px;line-height:1.35">'
                     f'<a href="{e(it["url"])}" style="color:{INK};text-decoration:none">{e(it["item"])}</a></td>'
                     f'<td align="right" style="border-top:1px solid {HAIR};padding:10px 0 10px 12px;font-size:13px;'
                     f'line-height:1.35;color:{INK3};white-space:nowrap">{e(it["hoeveelheid"])}</td>'
                     f'<td width="18" align="right" style="border-top:1px solid {HAIR};padding:10px 0 10px 6px;'
                     f'font-size:15px;line-height:1.35"><a href="{e(it["url"])}" style="color:{ACCENT};'
                     f'text-decoration:none">&rsaquo;</a></td></tr>')
        h.append('    </table>')
    h.append('  </td></tr>')

    h.append(f'  <tr><td style="font-size:12px;color:{INK3};text-align:center;padding-top:18px;line-height:1.7">'
             f'<a href="{SITE_URL}" style="color:{ACCENT};text-decoration:none;font-weight:500">Alle weekmenu\'s op de site &rarr;</a><br>'
             'Automatisch gemaakt op basis van de AH-bonus, elke zaterdag.</td></tr>')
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
    t.append("TIPS")
    t += [f"• {x}" for x in menu.get("tips", [])]
    t.append("")
    t.append("BOODSCHAPPENLIJST (* = bonus)" + (f" — bonusproducten ca. {eur(totaal)}" if totaal else ""))
    for it in lijst:
        hv = it["hoeveelheid"]
        t.append(f"[ ] {'*' if it['bonus'] else ''}{it['item']}" + (f" ({hv})" if hv else "") + f" — {it['url']}")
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
