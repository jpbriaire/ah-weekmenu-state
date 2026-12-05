"""Gedeelde helpers voor de AH Weekmenu-scripts (alleen standaardbibliotheek)."""
import datetime as dt
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
WEKEN = ROOT / "weken"
BONUS = ROOT / "bonus"
WORK = ROOT / "work"
GESCHIEDENIS = ROOT / "weekmenu-geschiedenis.md"
SITE_URL = "https://jpbriaire.github.io/ah-weekmenu-state/"

DAGEN = ["Maandag", "Dinsdag", "Woensdag", "Donderdag", "Vrijdag"]

# Eiwittypes die in menu.json mogen staan
EIWIT_TYPES = {"kip", "varken", "rund", "gehakt", "worst", "vega", "kalkoen"}
# Groepen voor de verdelingsrichtlijn
EIWIT_GROEP = {"kip": "kip", "kalkoen": "kip", "varken": "varken", "worst": "varken",
               "rund": "rund", "gehakt": "rund", "vega": "vega"}

ZETMEEL = {"rijst", "pasta", "aardappel", "noedels", "couscous"}
BIJGERECHT_TYPES = ZETMEEL | {"brood", "wrap", "geen"}


def doelweek(vandaag=None):
    """Maandag t/m vrijdag van de eerstvolgende week (vanaf za/zo de komende week)."""
    vandaag = vandaag or dt.date.today()
    maandag = vandaag + dt.timedelta(days=(7 - vandaag.weekday()) % 7 or 7)
    if vandaag.weekday() == 0:  # op maandag zelf: deze week
        maandag = vandaag
    jaar, week, _ = maandag.isocalendar()
    return {"id": f"{jaar}-W{week:02d}", "jaar": jaar, "week": week,
            "van": maandag.isoformat(), "tot": (maandag + dt.timedelta(days=4)).isoformat()}


def week_id(jaar, week):
    return f"{jaar}-W{int(week):02d}"


def ddmm(iso):
    d = dt.date.fromisoformat(iso)
    return f"{d.day:02d}-{d.month:02d}"


def laad_weken():
    """Alle opgeslagen weken, nieuwste eerst."""
    weken = []
    for f in sorted(WEKEN.glob("*.json")):
        weken.append(json.loads(f.read_text(encoding="utf-8")))
    weken.sort(key=lambda w: (w["jaar"], w["week"]), reverse=True)
    return weken


def eiwit_type_uit_tekst(tekst):
    """Zelfde logica als de site: tekst tussen haakjes eerst."""
    m = re.search(r"\(([^)]*)\)\s*$", tekst)
    s = (m.group(1) if m else tekst).lower()
    if re.search(r"vegetar|vegan|falafel|kikkererwt", s):
        return "vega"
    if "kalkoen" in s:
        return "kalkoen"
    if re.search(r"\blam|eend|hert|konijn|kalf", s):
        return "overig"
    hits = [(t, s.find(w)) for t, w in [("kip", "kip"), ("varken", "varken"), ("worst", "worst"),
                                         ("rund", "rund"), ("gehakt", "gehakt")] if w in s]
    hits.sort(key=lambda h: h[1])
    return hits[0][0] if hits else "overig"


STOPWOORDEN = {"met", "en", "in", "uit", "de", "het", "een", "van", "op", "à", "la", "snelle", "klassieke",
               "makkelijke", "lekkere", "verse", "oven", "zonder"}


def gerecht_tokens(naam):
    woorden = re.findall(r"[a-zà-ÿ]+", naam.lower())
    return {w for w in woorden if w not in STOPWOORDEN and len(w) > 2}


def lijkt_op(a, b):
    """Jaccard-overlap van betekenisvolle woorden in twee gerechtnamen."""
    ta, tb = gerecht_tokens(a), gerecht_tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def schrijf_json(pad, data):
    pad.parent.mkdir(parents=True, exist_ok=True)
    pad.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
