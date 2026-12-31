#!/usr/bin/env python3
"""Prüft EIL-SW-513-FILM-PINS: Übernahme der Stufe 2, Dienst über alle Tage, Dubletten, Zielseiten. Kein Netz, eigener HOME, launchctl nachgestellt.
Aufruf im Repo: python3 -I scripts/mac/test_film_pins.py [--bash <bash 3.2>] [--seite <Paket>/seite ...]"""
import argparse, hashlib, re, subprocess, sys
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
A = argparse.ArgumentParser()
A.add_argument("--bash")
A.add_argument("--seite", action="append", default=[])
O = A.parse_args()
sys.argv = sys.argv[:1] + ([O.bash] if O.bash else [])
import test_sw_feed as T

W, ID = T.W, "8299999999"
FILM = ["01-04", "01-07", "01-08", "01-10", "01-21", "01-24"]
JAN = [f"01-{d}" for d in range(11, 21)]
VORL = (W / "pinterest/STUFE2_VORLAGE.tsv").read_text(encoding="utf-8")


def liste(frei, kid=ID):
    aus = []
    for z in VORL.splitlines():
        f = z.split("\t")
        if f[0][-8:] in frei:
            f[6:] = ["FREI", kid]
        aus.append("\t".join(f))
    return "\n".join(aus) + "\n"


F_FILM = [f"{t}-f1" for t in FILM] + ["01-06-f1"]
F_ALLE = F_FILM + [f"{t}-01" for t in JAN]


class Fall(T.Fall):
    def __init__(self):
        super().__init__(None)
        self.n = 0

    def film(self, modus, zeit, text):
        # jeder Block beginnt mit einer frischen Kopie
        self.n += 1
        k = self.t / f"klon{self.n}"
        subprocess.run(["git", "clone", "-q", str(self.r), str(k)], check=True)
        p = self.t / "STUFE2.tsv"
        p.write_text(text, encoding="utf-8")
        e = {"HOME": str(self.h), "PATH": f"{self.t}/bin:{Path(sys.executable).parent}:/usr/bin:/bin", "FEED_TESTDIR": str(self.t / "server"), "FEED_JETZT": zeit + "+01:00", "SW_WARTEN": "2"}
        r = subprocess.run([T.BASH, str(k / "scripts/mac/sw_film.sh"), modus, str(p)], capture_output=True, text=True, env=e)
        self.aus = r.stdout + r.stderr
        return r.returncode

    def pins(self):
        p = self.s / "pins.xml"
        return re.findall(r"<guid[^>]*>sw-pin-202\d-([^<]+)<", p.read_text()) if p.is_file() else []


def ablauf(name, text, start, soll):
    """Einmal einschalten, danach nur noch der Dienst bis 02.02., viermal am Tag."""
    f, e = Fall(), []
    c = f.film("an", start, text)
    e.append((f"{name}: eingeschaltet", c == 0 and "PROBE GRÜN" in f.aus and "DIENST GRÜN" in f.aus, f.aus))
    z, da, neu, fehler = datetime.fromisoformat(start), set(f.pins()), {}, []
    for x in da:
        neu.setdefault((z + timedelta(hours=11, minutes=30)).date(), []).append(x)
    z = z.replace(hour=0, minute=5)
    while z < datetime(2027, 2, 2):
        z += timedelta(hours=6, minutes=0) if z.hour != 12 else timedelta(hours=6)
        if z <= datetime.fromisoformat(start):
            continue
        zz = z.replace(minute=31)
        if f.dienstlauf(zz.isoformat()):
            fehler.append(f.aus)
        n = f.pins()
        for x in set(n) - da:
            neu.setdefault((zz + timedelta(hours=11, minutes=29)).date(), []).append(x)
        da |= set(n)
    e.append((f"{name}: alle Dienstläufe grün", not fehler, "\n".join(fehler[:1])))
    e.append((f"{name}: genau die erwarteten Pins", sorted(da) == sorted(soll), str(sorted(da))))
    e.append((f"{name}: höchstens ein neuer je Tag, jeder ab Vortag 12:30", all(len(v) == 1 and v[0][:5] == f"{k:%m-%d}" for k, v in neu.items()), str(neu)))
    return e


def aendern(frei_vor):
    """Zweiter Lauf desselben Blocks, nachdem schon Pins live sind."""
    f, e = Fall(), []
    f.film("an", "2027-01-02T11:00:00", liste(F_FILM))
    f.dienstlauf("2027-01-06T13:00:00")
    e.append(("vor dem zweiten Lauf: 04.01. und 07.01. live", f.pins() == ["01-04-f1", "01-07-f1"], str(f.pins())))
    c = f.film("an", "2027-01-08T19:00:00", liste(F_ALLE))
    e.append(("zweiter Lauf mit den zehn Januar-Pins: grün, kein Halt am Bestand, 08.01. wird nicht nachgeholt", c == 0 and f.pins() == ["01-04-f1", "01-07-f1"], f.aus))
    f.dienstlauf("2027-01-10T13:00:00")
    e.append(("danach kommen 10. und 11.01.", f.pins()[-2:] == ["01-10-f1", "01-11-01"], str(f.pins())))
    return e


def rot(name, meldung, text, exit_=1, zeit="2027-01-02T11:00:00", vor=None):
    f = Fall()
    if vor:
        vor(f)
    c = f.film("an", zeit, text)
    return [("Gegenprobe rot: " + name, c == exit_ and meldung in f.aus and not f.pins() and not (f.h / "geladen").exists(), f.aus)]


def bild(f):
    with open(f.r / "pinterest/bilder/SW_pin_film-rd01-a.jpg", "ab") as x:
        x.write(b"x")
    f.commit()


def worte(s):
    s = re.sub(r"Werbung ·|(Bild und )?Text mit KI-Unterstützung\.?|Auf der Seite[^.]*\.|Quellen?:[^.]*\.", "", s)
    halt = set("der die das den dem ein eine einen einer und oder für mit bei ist sind wie viel viele sie ihr ihre ihren ihrem es im in an auf zu zum von nicht nur was".split())
    return {w for w in re.findall(r"[a-zäöüß0-9.]{2,}", s.lower()) if w not in halt}


def dubletten():
    alt = ET.parse(W / "pinterest/pins.xml").getroot().findall(".//item")
    neu = [i for i in alt if i.findtext("guid").endswith("-f1") and "01-06" not in i.findtext("guid")]
    zehn = [i for i in alt if re.search(r"2027-01-(1\d|20)-01$", i.findtext("guid"))]
    dez = [i for i in alt if "2026-12" in i.findtext("guid")]
    nach = ET.fromstring("<r xmlns:media='http://search.yahoo.com/mrss/'>" + (W / "pinterest/nachschub-10-je-woche/items.xml").read_text(encoding="utf-8") + "</r>").findall("item")
    e, kopf = [], lambda i: i.findtext("title")
    e.append(("sechs Film-Pins, zehn Januar-Pins", (len(neu), len(zehn)) == (6, 10), ""))
    for a in neu:
        w = worte(kopf(a) + " " + a.findtext("description"))
        r = max((len(w & v) / len(w | v), i.findtext("guid"), kopf(i)) for i in zehn + dez + nach + [x for x in neu if x is not a] for v in [worte(kopf(i) + " " + i.findtext("description"))])
        z = max((len(w & v) / len(w | v), i.findtext("guid"), kopf(i)) for i in zehn for v in [worte(kopf(i) + " " + i.findtext("description"))])
        print(f"DUBLETTEN {a.findtext('guid')} „{kopf(a)}“: zehn Januar-Pins höchstens {z[0]:.2f} ({z[1]} „{z[2]}“), alle Pins höchstens {r[0]:.2f} ({r[1]} „{r[2]}“)")
        e.append((f"keine Dublette: {kopf(a)}", r[0] < 0.35 and z[0] < 0.25, str(r)))
    t = [kopf(i) for i in alt if "01-06-f1" not in i.findtext("guid")] + [kopf(i) for i in nach]
    e.append(("kein Titel doppelt", len(t) == len(set(t)), str(sorted(x for x in t if t.count(x) > 1))))
    b = [hashlib.sha256(p.read_bytes()).hexdigest() for o in ("bilder", "nachschub-10-je-woche/bilder") for p in (W / "pinterest" / o).glob("*.jpg")]
    e.append(("kein Bild doppelt", len(b) == len(set(b)), ""))
    return e


def ziele():
    e = []
    for i in ET.parse(W / "pinterest/pins.xml").getroot().findall(".//item"):
        g, u, d = i.findtext("guid"), i.findtext("link"), i.findtext("description")
        if not g.endswith("-f1"):
            continue
        e.append((f"{g}: Werbung vorn, KI-Hinweis, höchstens 500 Zeichen, kein Messzusatz", d.startswith("Werbung · ") and "Bild und Text mit KI-Unterstützung" in d and len(d) <= 500 and "?" not in u, d))
        for s in O.seite:
            pfad, anker = re.fullmatch(r"https://sturmfestwerft\.de(/.*/)#(.+)", u).groups()
            haupt = lambda p: re.search(r"<main.*?</main>", (Path(s) / p.strip("/") / "index.html").read_text(encoding="utf-8"), re.S).group(0)
            m = haupt(pfad)
            direkt = m.count('class="amz"')
            weiter = {h: n for h in set(re.findall(r'<a (?!class="qv")[^>]*href="(/[^"#]+/)', m)) if (Path(s) / h.strip("/") / "index.html").is_file() for n in [haupt(h).count('class="amz"')] if n}
            print(f"WEG {g} {pfad}: direkt {direkt}, ein Klick weiter {len(weiter)} Seiten" + ("" if direkt else f" {weiter}"))
            e.append((f"{g}: Sprungziel da, Weg zur Provision", f'id="{anker}"' in m and (direkt or weiter), str(weiter)))
    return e


def werte():
    """Sollwerte je Tag für die zwei wahrscheinlichen Freigaben, zum Vergleich am Mac."""
    for name, frei in (("nur Film-Pins", F_FILM), ("Film-Pins und zehn Januar-Pins", F_ALLE)):
        f = Fall()
        f.film("probe", "2027-01-02T11:00:00", liste(frei))
        print("SOLL " + name + "\n" + "\n".join(re.findall(r"^PINS: fällig.*$", f.aus, re.M)))
    return []


FAELLE = [
    lambda: ablauf("Sa 02.01., nur Film", liste(F_FILM), "2027-01-02T11:00:00", [f"{t}-f1" for t in FILM]),
    lambda: ablauf("So 03.01. 20:00, alle 16", liste(F_ALLE), "2027-01-03T20:00:00", [f"{t}-f1" for t in FILM] + [f"{t}-01" for t in JAN]),
    lambda: ablauf("Di 05.01. 19:00, zu spät für den 04.01.", liste(F_FILM), "2027-01-05T19:00:00", ["01-06-f1"] + [f"{t}-f1" for t in FILM[1:]]),
    lambda: aendern(None), dubletten, ziele, werte,
    lambda: rot("alles OFFEN", "OFFEN: kein kommender Pin", VORL, 3),
    lambda: rot("alle Termine vorbei", "OFFEN: kein kommender Pin", liste(F_ALLE), 3, "2027-01-25T10:00:00"),
    lambda: rot("FREI ohne Nummer", "ohne gültige Kommentar-Nummer", liste(F_FILM, "-")),
    lambda: rot("Nummer älter als die Pins", "ohne gültige Kommentar-Nummer", liste(F_FILM, "8088467657")),
    lambda: rot("Summe in der Liste geändert", "passt nicht zur Vorlage", liste(F_FILM).replace("05bcc27d", "00000000")),
    lambda: rot("Zeile fehlt", "passt nicht zur Vorlage", "\n".join(liste(F_FILM).splitlines()[:-1]) + "\n"),
    lambda: rot("Leerzeichen statt Tabulator", "acht Felder", liste(F_FILM).replace("\tFREI\t", " FREI ")),
    lambda: rot("unbekannter Stand", "unbekannten Stand", liste(F_FILM).replace("\tFREI\t", "\tJA\t")),
    lambda: rot("Bild geändert", "Bild zu", liste(F_FILM), vor=bild),
    lambda: rot("Text geändert", "nicht die geprüfte Fassung", liste(F_FILM), vor=T.ersetze("pinterest/pins.xml", "sind 80 Liter", "sind 90 Liter")),
]
if __name__ == "__main__":
    with ThreadPoolExecutor(4) as p:
        alle = [x for r in p.map(lambda f: f(), FAELLE) for x in r]
    for n, gut, aus in alle:
        print(("GRÜN " if gut else "ROT  ") + n + ("" if gut else "\n     " + aus.replace("\n", "\n     ")))
    schlecht = sum(not g for _, g, _ in alle)
    print("ERGEBNIS:", f"ALLES GRÜN ({len(alle)})" if not schlecht else f"{schlecht} ROT von {len(alle)}")
    sys.exit(bool(schlecht))
