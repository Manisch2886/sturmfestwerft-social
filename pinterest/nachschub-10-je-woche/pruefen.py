#!/usr/bin/env python3
"""Prüft die 20 zusätzlichen Pins (EIL-SW-FREQUENZ-JANUAR) gegen Zielseiten, Bestand und Bilder.

  python3 -I pruefen.py --feed <pins.xml mit den Pins bis 20.01.> --seite <Paket>/seite [--seite ...] [--gegenprobe]
  python3 -I pruefen.py --schreiben      items.xml und SHA256SUMS neu erzeugen
"""
import argparse, collections, copy, datetime, hashlib, html, json, pathlib, re, struct, sys, zoneinfo
import xml.etree.ElementTree as ET
from email.utils import format_datetime, parsedate_to_datetime

HIER = pathlib.Path(__file__).resolve().parent
BERLIN = zoneinfo.ZoneInfo("Europe/Berlin")
URL = "https://sturmfestwerft.de/"
VERBOTEN = re.compile(r"[—–]|--|€|\beuro\b|rabatt|günstig|billig|\bpreis|\bspar(?:en|st|t)\b|amazon|awin|webgains|KI-|"
                      r"\b(?:du|dein\w*|euch|euer|eure\w*)\b|folgen Sie|garantiert", re.I)


def seitentext(wurzel, p):
    h = (pathlib.Path(wurzel) / p / "index.html").read_text(encoding="utf-8")
    h = re.sub(r"(?s)<(script|style).*?</\1>|<sup.*?</sup>", "", h)
    h = re.sub(r"</(?:td|th|li|p|h\d)>", " ", h)
    h = re.sub(r"\[\d+\]", "", html.unescape(re.sub(r"<[^>]+>", "", h)))
    return re.sub(r"\s+([.,;:])", r"\1", " ".join(h.split()))


def masse(pfad):
    """Breite und Höhe eines JPEG aus dem SOF-Abschnitt."""
    d, i = pfad.read_bytes(), 2
    if d[:2] != b"\xff\xd8":
        return None
    while i < len(d):
        art, n = d[i + 1], struct.unpack(">H", d[i + 2:i + 4])[0]
        if art in (0xC0, 0xC1, 0xC2):
            h, b = struct.unpack(">HH", d[i + 5:i + 9])
            return b, h
        i += 2 + n


def summen():
    return "".join("%s  bilder/%s\n" % (hashlib.sha256(p.read_bytes()).hexdigest(), p.name) for p in sorted((HIER / "bilder").glob("*.jpg")))


def zeitpunkt(p):
    return datetime.datetime.fromisoformat(p["tag"] + "T" + p["zeit"]).replace(tzinfo=BERLIN)


def items(pins):
    z = []
    for p in sorted(pins, key=zeitpunkt):
        z += ["<item>", "<title>%s</title>" % html.escape(p["titel"], False), "<link>%s%s</link>" % (URL, p["seite"]),
              '<guid isPermaLink="false">%s</guid>' % p["guid"], "<pubDate>%s</pubDate>" % format_datetime(zeitpunkt(p).astimezone(datetime.timezone.utc)),
              "<description>%s</description>" % html.escape(p["beschreibung"], False),
              '<media:content url="%spinterest/bilder/%s" type="image/jpeg" medium="image" width="1000" height="1500"/>' % (URL, p["datei"]), "</item>"]
    return "\n".join(z) + "\n"


def pruefe(pins, feed, seiten):
    f = []
    alt = ET.fromstring(feed).findall(".//item")
    titel = {i.findtext("title") for i in alt}
    guids = {i.findtext("guid") for i in alt}
    zeiten = [parsedate_to_datetime(i.findtext("pubDate")).astimezone(BERLIN) for i in alt] + [zeitpunkt(p) for p in pins]
    ab = [z for z in zeiten if z.date() >= datetime.date(2027, 1, 11)]
    if len(set(ab)) != len(ab):
        f.append("zwei Pins zur selben Zeit")
    wochen = collections.Counter(z.isocalendar()[1] for z in ab)
    if dict(wochen) != {2: 10, 3: 10, 4: 10, 5: 2}:
        f.append("nicht zehn je Woche: %s" % dict(wochen))
    if max(collections.Counter(z.date() for z in ab).values()) > 2:
        f.append("mehr als zwei an einem Tag")
    for p in pins:
        g = p["guid"] + ": "
        if p["titel"] in titel or p["guid"] in guids:
            f.append(g + "Titel oder Kennung gibt es schon")
        titel.add(p["titel"])
        guids.add(p["guid"])
        alles = " ".join(p[k] for k in ("titel", "wert", "unter", "zeile", "text", "fuss", "beschreibung"))
        if VERBOTEN.search(alles):
            f.append(g + "gesperrt: " + VERBOTEN.search(alles).group(0))
        if not p["beschreibung"].startswith("Werbung · ") or len(p["beschreibung"]) > 500 or len(p["titel"]) > 100:
            f.append(g + "Kennzeichnung oder Länge")
        for w in seiten:
            try:
                s = seitentext(w, p["seite"])
            except FileNotFoundError:
                f.append(g + "Zielseite fehlt")
                continue
            f += [g + "Beleg fehlt: " + q[:60] for q in p["belege"] if q not in s]
        if not p["belege"]:
            f.append(g + "keine Belege")
        b = HIER / "bilder" / p["datei"]
        if not b.is_file() or masse(b) != (1000, 1500):
            f.append(g + "Bild fehlt oder ist nicht 1000 x 1500")
    if (HIER / "SHA256SUMS").read_text() != summen():
        f.append("SHA256SUMS passt nicht zu den Bildern")
    if (HIER / "items.xml").read_text(encoding="utf-8") != items(pins):
        f.append("items.xml passt nicht zu pins.json")
    return f


PROBEN = [
    ("ein Pin fehlt", lambda p: p.pop()),
    ("zwei zur selben Zeit", lambda p: p[1].update(tag="2027-01-11")),
    ("Titel doppelt", lambda p: p[2].update(titel="Radio ohne Steckdose?")),
    ("Beleg erfunden", lambda p: p[3].update(belege=["frei erfunden"])),
    ("ohne „Werbung“", lambda p: p[4].update(beschreibung=p[4]["beschreibung"][10:])),
    ("Preiswort", lambda p: p[5].update(text="Zum besten Preis.")),
    ("Zielseite fehlt", lambda p: p[6].update(seite="notvorrat/notfallrucksaecke/")),
    ("Bild fehlt", lambda p: p[7].update(datei="fehlt.jpg")),
    ("Text nach dem Bauen geändert", lambda p: p[8].update(titel="Ein anderer Titel?")),
]


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--feed")
    a.add_argument("--seite", action="append", default=[])
    a.add_argument("--gegenprobe", action="store_true")
    a.add_argument("--schreiben", action="store_true")
    o = a.parse_args()
    pins = json.loads((HIER / "pins.json").read_text(encoding="utf-8"))["pins"]
    if o.schreiben:
        (HIER / "items.xml").write_text(items(pins), encoding="utf-8")
        (HIER / "SHA256SUMS").write_text(summen())
        return 0
    if not o.feed or not o.seite:
        a.error("--feed und --seite sind nötig")
    feed = pathlib.Path(o.feed).read_text(encoding="utf-8")
    if o.gegenprobe:
        ok = True
        for name, tun in PROBEN:
            q = copy.deepcopy(pins)
            tun(q)
            # items.xml meldet jede Änderung; für die Probe zählt der eigentliche Fehler
            r = [x for x in pruefe(q, feed, o.seite) if name.startswith("Text nach") or not x.startswith("items.xml")]
            ok &= bool(r)
            print(("rot, wie gewollt | " if r else "GRÜN, FALSCH | ") + name + (" | " + r[0] if r else ""))
        return 0 if ok else 1
    f = pruefe(pins, feed, o.seite)
    print("\n".join(f) if f else "GRÜN: %d Pins, mit dem Bestand zehn je Woche vom 11. bis 31.01., dazu zwei am 01. und 02.02." % len(pins))
    return 1 if f else 0


if __name__ == "__main__":
    sys.exit(main())
