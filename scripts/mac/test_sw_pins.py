#!/usr/bin/env python3
"""Gegenproben zu sw_pins.sh: lokaler Ordner statt Server (FEED_TESTDIR), eigener HOME, gestellte Uhr. Kein Netz.
Aufruf im Repo: python3 -I scripts/mac/test_sw_pins.py"""
import hashlib, os, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

W = Path(__file__).resolve().parents[2]
ID, ID14 = "7959689353", "7999999998"


class Fall:
    def __init__(self):
        self.t = Path(tempfile.mkdtemp())
        self.r = self.t / "kopie"
        self.r.mkdir()
        for d in ("pinterest", "scripts"):
            shutil.copytree(W / d, self.r / d)
        (self.t / "home").mkdir()

    def lauf(self, modus, zeit, freigabe=ID, einzeln=ID14):
        e = {**os.environ, "HOME": str(self.t / "home"), "FEED_TESTDIR": str(self.t / "server"), "FEED_JETZT": zeit + "+01:00"}
        e.pop("FREIGABE", None)
        if freigabe:
            e["FREIGABE"] = freigabe
        e.pop("FREIGABE_1401", None)
        if einzeln:
            e["FREIGABE_1401"] = einzeln
        r = subprocess.run(["bash", str(self.r / "scripts/mac/sw_pins.sh"), modus], capture_output=True, text=True, env=e)
        self.aus = r.stdout + r.stderr
        return r.returncode

    def live(self):
        p = self.t / "server/live/pinterest/pins.xml"
        return re.findall(r"<guid[^>]*>sw-pin-([^<]+)-0\d<", p.read_text()) if p.is_file() else []

    def ersetze(self, datei, alt, neu):
        p = self.r / datei
        t = p.read_text(encoding="utf-8")
        assert alt in t, alt
        p.write_text(t.replace(alt, neu, 1), encoding="utf-8")


def kette():
    f, e = Fall(), []
    e.append(("23.12. geht ohne neue Freigabe", f.lauf("live", "2026-12-22T19:00:00", None) == 0 and f.live() == ["2026-12-22", "2026-12-23"], f.aus))
    e.append(("05.01.: nichts fällig, Exit 0", f.lauf("live", "2027-01-05T13:00:00") == 0 and "kein Pin fällig" in f.aus, f.aus))
    e.append(("10.01. 12:29: noch nichts", f.lauf("live", "2027-01-10T12:29:00") == 0 and "kein Pin fällig" in f.aus, f.aus))
    for d in range(10, 20):
        c = f.lauf("live", f"2027-01-{d}T13:00:00")
        soll = [f"2027-01-{x}" for x in range(max(11, d - 7), d + 2)]  # JPG-Pins bleiben 7 Tage über ihren Tag hinaus
        b = f.r / f"pinterest/bilder/SW_pin_2027-01-{d+1}.jpg"
        l = f.t / f"server/live/pinterest/bilder/{b.name}"
        gut = c == 0 and f.live() == soll and l.is_file() and l.read_bytes() == b.read_bytes() and "<freigabe>" not in (f.t / "server/live/pinterest/pins.xml").read_text()
        e.append((f"{d}.01. 13:00: im Feed stehen {', '.join(soll)}", gut, f.aus))
    e.append(("zweiter Lauf am selben Tag ändert nichts", f.lauf("live", "2027-01-19T20:00:00") == 0 and "unverändert live" in f.aus, f.aus))
    return e


def rot(name, text, zeit="2027-01-10T13:00:00", vor=None, freigabe=ID, einzeln=ID14):
    f = Fall()
    if vor:
        vor(f)
    c, n = f.lauf("live", zeit, freigabe, einzeln), f.live()
    return [("Gegenprobe rot: " + name, c != 0 and text in f.aus and not any(x.startswith("2027-01-1") for x in n), f.aus)]


def ohne14():
    """Ohne eigene Freigabe laufen 11. bis 13.01. normal, der geänderte 14.01. kommt nicht in den Feed."""
    f, e = Fall(), []
    for d in (10, 11, 12):
        e.append((f"ohne Freigabe 14.01.: {d + 1}.01. geht trotzdem", f.lauf("live", f"2027-01-{d}T13:00:00", einzeln=None) == 0 and f"2027-01-{d + 1}" in f.live(), f.aus))
    return e


def bild(f):
    with open(f.r / "pinterest/bilder/SW_pin_2027-01-11.jpg", "ab") as x:
        x.write(b"x")


def fremd(f):
    p = f.t / "server/live/pinterest"
    p.mkdir(parents=True)
    (p / "pins.xml").write_text('<guid isPermaLink="false">sw-pin-2027-01-08-01</guid>')


def sperre(f):
    (f.t / "home/sturmfestwerft_social/status/feed.lock").mkdir(parents=True)


X = "pinterest/pins.xml"
FAELLE = [
    kette,
    ohne14,
    lambda: rot("Pin 14.01. ohne eigene Freigabe", "braucht FREIGABE_1401", zeit="2027-01-13T13:00:00", einzeln=None),
    lambda: rot("Pin 15.01. am 14.01. ohne Freigabe 14.01.", "braucht FREIGABE_1401", zeit="2027-01-14T13:00:00", einzeln=None),
    lambda: rot("alte Freigabe für den geänderten Pin", "braucht FREIGABE_1401", zeit="2027-01-13T13:00:00", einzeln=ID),
    lambda: rot("Freigabe fehlt", "FREIGABE", freigabe=None),
    lambda: rot("Freigabe ist keine Kommentar-ID", "keine gültige", freigabe="ja"),
    lambda: rot("Antrag statt Freigabe", "keine gültige", freigabe="7958508732"),
    lambda: rot("Dezember-Freigabe für Januar", "keine gültige", freigabe="7895659130"),
    lambda: rot("frische feed.lock", "feed.lock liegt noch da", vor=sperre),
    lambda: rot("Titel geändert", "nicht die geprüfte Fassung", vor=lambda f: f.ersetze(X, "Wie lange leuchtet die Leselampe?", "Wie lange?")),
    lambda: rot("Ziel geändert", "nicht die geprüfte Fassung", vor=lambda f: f.ersetze(X, "umschaltzeit/</link>", "andere/</link>")),
    lambda: rot("Bild geändert", "Bild zu", vor=bild),
    lambda: rot("fremder Pin live", "Abweichung im Bestand", vor=fremd),
    lambda: rot("Sollwert veraltet", "passt nicht zum berechneten", vor=lambda f: f.ersetze("scripts/mac/SOLL_FEED.tsv", "9fedc85b", "00000000")),
    lambda: rot("altes Feed-Skript ohne .jpg", "Bild-URL außerhalb", vor=lambda f: f.ersetze("scripts/feed/feed_hochladen.sh", '|"$SITE"/pinterest/bilder/*.jpg)', ")")),
]
if __name__ == "__main__":
    with ThreadPoolExecutor(4) as p:
        alle = [x for r in p.map(lambda f: f(), FAELLE) for x in r]
    for n, gut, aus in alle:
        print(("GRÜN " if gut else "ROT  ") + n + ("" if gut else "\n     " + aus.replace("\n", "\n     ")))
    schlecht = sum(not g for _, g, _ in alle)
    print("ERGEBNIS:", "ALLES GRÜN" if not schlecht else f"{schlecht} ROT")
    sys.exit(bool(schlecht))
