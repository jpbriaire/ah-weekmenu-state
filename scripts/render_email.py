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

# Opbouw en rust uit Design 2.5 (Feed), kleur uit de AH-huisstijl: blauwe kop, knoppen en links, bonus bij de gerechten lichtblauw, in de boodschappenlijst met oranje rand.
BG, SURFACE, INK, INK2, INK3, HAIR = "#f4f4f2", "#ffffff", "#141518", "#55575b", "#6c6d70", "#ebebea"
AH_BLAUW, AH_LICHTBLAUW = "#0055a8", "#00ade6"
ACCENT, WARN_BG, WARN_INK = AH_BLAUW, "#fbf0cc", "#5c4400"
FONT = "Geist,-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif"
EIWIT_KLEUR = {"kip": "#eda100", "kalkoen": "#eda100", "varken": "#bd4579", "worst": "#bd4579",
               "rund": "#eb6834", "gehakt": "#eb6834", "vega": "#1baf7a"}
EIWIT_NAAM = {"kip": "kip", "kalkoen": "kalkoen", "varken": "varken", "worst": "worst", "rund": "rund",
              "gehakt": "gehakt", "vega": "vega"}
MAANDEN = ["januari", "februari", "maart", "april", "mei", "juni", "juli", "augustus", "september", "oktober",
           "november", "december"]
KAART = "border-radius:16px;padding:22px 20px"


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
    deals = {b["webshopId"]: b.get("deal", "") for d in menu["dagen"] for b in d.get("bonus", [])}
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
            if b.get("bonus") and deals.get(b.get("webshopId")):
                r["deal"] = deals[b["webshopId"]]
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


BONUS_BG = "#e3f4fc"


def bonus_pill(url, inhoud, kleur=INK, gewicht=400):
    """Pill met lichtblauwe achtergrond. Gmail haalt CSS-achtergronden weg, dus een mini-tabel met bgcolor;
    align=left laat de pills naast elkaar doorlopen; zet ze in een eigen tabelcel."""
    return (f'<table role="presentation" align="left" cellpadding="0" cellspacing="0" border="0" '
            f'style="margin:0 6px 8px 0"><tr><td bgcolor="{BONUS_BG}" style="border-radius:14px;padding:5px 11px;'
            f'font-size:13px;line-height:1.35"><a href="{url}" style="color:{kleur};font-weight:{gewicht};'
            f'text-decoration:none">{inhoud}</a></td></tr></table>')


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

    # Kop in AH-blauw met een lichtblauwe streep, zoals de AH-huisstijl
    sub = periode(menu)
    h.append(f'  <tr><td bgcolor="{AH_BLAUW}" style="border-radius:16px 16px 0 0;padding:14px 20px">')
    h.append('    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr>')
    h.append('      <td valign="bottom"><div style="font-size:10px;font-weight:600;letter-spacing:.16em;color:#bfe3f7">'
             f'AH WEEKMENU</div><div style="font-size:22px;font-weight:600;letter-spacing:-.02em;line-height:1.2;'
             f'color:#ffffff">Week {menu["week"]}</div></td>')
    h.append(f'      <td valign="bottom" align="right" style="font-size:14px;color:#dcebf8;padding-bottom:2px;'
             f'white-space:nowrap">{sub}</td>')
    h.append('    </tr></table>')
    if menu.get("kop_opmerking"):
        h.append(f'    <div style="font-size:13px;color:#dcebf8;margin-top:6px">{e(menu["kop_opmerking"])}</div>')
    h.append('  </td></tr>')
    h.append(f'  <tr><td height="4" bgcolor="{AH_LICHTBLAUW}" style="font-size:0;line-height:0">&nbsp;</td></tr>')
    if zonder_bonus:
        h.append(f'  <tr><td bgcolor="{WARN_BG}" style="padding:12px 20px;font-size:14px;color:{WARN_INK};line-height:1.5">'
                 'AH was vanochtend niet bereikbaar, dus dit menu is zonder bonusaanbiedingen samengesteld.</td></tr>')

    # De vijf dagen in één kaart, gescheiden door haarlijnen: gerecht links, recept rechts.
    # De bonus per dag staat in de boodschappenlijst (met de deal), zodat de dagen kort blijven.
    h.append(f'  <tr><td bgcolor="{SURFACE}" style="border-radius:0 0 16px 16px;padding:4px 20px">')
    h.append('    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">')
    for i, d in enumerate(dagen):
        rand = f"border-top:1px solid {HAIR};" if i else ""
        h.append(f'      <tr><td valign="top" style="{rand}padding:20px 0 14px">')
        h.append(f'        <div style="font-size:11px;font-weight:600;letter-spacing:.08em;color:{INK3};margin-bottom:5px">'
                 f'{e(d["dag"].upper())} {ddmm(d["datum"])}</div>')
        h.append('        <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr>'
                 f'<td valign="top" style="font-size:18px;font-weight:500;letter-spacing:-.01em;line-height:1.3;'
                 f'color:{INK}">{e(d["gerecht"])}</td>'
                 f'<td valign="top" align="right" style="padding-left:12px;width:1%">'
                 f'<table role="presentation" cellpadding="0" cellspacing="0" border="0"><tr>'
                 f'<td bgcolor="{AH_BLAUW}" style="border-radius:999px">'
                 f'<a href="{e(d["recept_url"])}" style="display:inline-block;padding:7px 14px;font-size:13px;'
                 f'font-weight:600;color:#ffffff;text-decoration:none;white-space:nowrap">Recept &rsaquo;</a>'
                 f'</td></tr></table></td></tr></table>')
        h.append(f'        <div style="font-size:13px;color:{INK2};margin-top:4px;margin-bottom:12px">{e(meta(d))}</div>')
        if d.get("bonus"):  # pills in een eigen cel, zodat ze binnen de dag blijven (Gmail haalt clear="all" weg)
            pills = "".join(bonus_pill(product_url(b["webshopId"]), f'{e(b["titel"])} <span style="color:{AH_BLAUW};'
                                       f'font-weight:600;white-space:nowrap">{e(b["deal"])}</span>') for b in d["bonus"])
            h.append('        <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">'
                     f'<tr><td>{pills}</td></tr></table>')
        h.append('      </td></tr>')
    h.append('    </table>')
    h.append('  </td></tr>')

    # Tips: gele kaart, elke tip een eigen rij met een genummerd rondje; deel vóór een dubbele punt vet
    if menu.get("tips"):
        tussenruimte(h)
        h.append(f'  <tr><td bgcolor="#fff6dc" style="{KAART}">')
        h.append('    <div style="font-size:16px;font-weight:600;color:#6b4d00;margin-bottom:10px">&#128161; Tips deze week</div>')
        h.append('    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">')
        for n, tip in enumerate(menu["tips"], 1):
            kop, _, rest = tip.partition(": ")
            tekst = (f'<b style="font-weight:600;color:#3d2c00">{e(kop)}:</b> {e(rest)}'
                     if rest and len(kop) <= 70 else e(tip))
            rand = "border-top:1px solid #f3e2b0;" if n > 1 else ""
            h.append(f'      <tr><td width="26" valign="top" style="{rand}padding:12px 12px 12px 0">'
                     f'<table role="presentation" cellpadding="0" cellspacing="0" border="0"><tr>'
                     f'<td width="24" height="24" align="center" bgcolor="#ffe08a" style="border-radius:12px;'
                     f'font-size:12px;font-weight:700;color:#6b4d00;line-height:24px">{n}</td></tr></table></td>'
                     f'<td valign="top" style="{rand}padding:13px 0 12px;font-size:14px;line-height:1.55;'
                     f'color:#4d3800">{tekst}</td></tr>')
        h.append('    </table>')
        h.append('  </td></tr>')

    # Boodschappenlijst: per afdeling één doorlopend blok (naam + hoeveelheid, gescheiden door een stip).
    # Kort te scannen, elk product is een link die in de Appie-app opent. Bonus in oranje.
    tussenruimte(h)
    h.append(f'  <tr><td bgcolor="{SURFACE}" style="{KAART}">')
    h.append(f'    <div style="font-size:16px;font-weight:600;color:{INK}">&#128722; Boodschappenlijst</div>')
    h.append(f'    <div style="font-size:12px;color:{INK3};margin-top:2px;line-height:1.45">Tik op een product om het in de '
             f'Appie-app op je lijstje te zetten. <span style="color:#c45500;font-weight:500">Oranje rand</span> = bonus.</div>')
    groepen = OrderedDict()
    for it in lijst:
        groepen.setdefault(it["afdeling"], []).append(it)
    for naam, items in groepen.items():
        delen = []
        for it in items:
            kort = re.sub(r"\s*\(.*?\)", "", it["hoeveelheid"])  # "2 bakjes (600 g)" -> "2 bakjes"
            hv = f' <span style="color:{INK3};font-size:12px">{e(kort)}</span>' if kort else ""
            rand = "1.5px solid #ff7900" if it["bonus"] else "1.5px solid #dcdcd8"  # oranje rand = bonus
            delen.append(f'<table role="presentation" align="left" cellpadding="0" cellspacing="0" border="0" '
                         f'style="margin:0 6px 8px 0"><tr><td style="border:{rand};border-radius:14px;'
                         f'padding:4px 10px;font-size:13px;line-height:1.35"><a href="{e(it["url"])}" '
                         f'style="color:{INK};text-decoration:none">{e(it["item"])}{hv}</a></td></tr></table>')
        h.append(f'    <div style="font-size:11px;font-weight:600;letter-spacing:.08em;color:{INK3};'
                 f'margin:20px 0 9px">{e(naam.upper())}</div>')
        # In een eigen tabelcel: Gmail haalt clear="all" weg, een cel houdt de zwevende pills toch bij elkaar
        h.append('    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr><td>'
                 + ''.join(delen) + '</td></tr></table>')
    h.append('  </td></tr>')

    h.append(f'  <tr><td style="font-size:12px;color:{INK3};text-align:center;padding-top:16px;line-height:1.7">'
             f'<a href="{SITE_URL}" style="color:{AH_BLAUW};text-decoration:none;font-weight:600">Alle weekmenu\'s op de site &rsaquo;</a><br>'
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
