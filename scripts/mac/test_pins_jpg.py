#!/usr/bin/env python3
"""Prüft Plan B (pins_jpg.py) in einer Kopie: ganzer Ablauf 25.12. bis 21.01. mit dem echten Feed-Skript, ohne Netz.
Aufruf im Repo: python3 -I scripts/mac/test_pins_jpg.py"""
import re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path

W = Path(__file__).resolve().parents[2]
ID = "8000000001"


def kopie(ab="2026-12-26", vor=None):
    t = Path(tempfile.mkdtemp())
    for o in ("pinterest", "scripts"):
        shutil.copytree(W / o, t / "r" / o)
    if vor:
        vor(t / "r")
    r = subprocess.run([sys.executable, "-I", str(t / "r/scripts/mac/pins_jpg.py"), "bauen", ID, ab], capture_output=True, text=True)
    return t, r


def lauf(t, zeit):
    """Ein Lauf von sw_pins.sh live, wie Block 1 am Mac: rechnet, vergleicht mit SOLL_FEED.tsv, lädt in einen Ordner hoch."""
    e = {"HOME": str(t / "home"), "PATH": f"{Path(sys.executable).parent}:/usr/bin:/bin", "FEED_TESTDIR": str(t / "server"), "FEED_JETZT": zeit.isoformat() + "+01:00", "FREIGABE": "8000000002", "FREIGABE_1401": "8000000003"}
    r = subprocess.run(["bash", str(t / "r/scripts/mac/sw_pins.sh"), "live"], capture_output=True, text=True, env=e)
    p = t / "server/live/pinterest/pins.xml"
    return r.returncode, re.findall(r"<guid[^>]*>sw-pin-([^<]+)<", p.read_text()) if p.is_file() else [], r.stdout + r.stderr


def ablauf():
    e = []
    t, r = kopie()
    e.append(("6 JPG-Pins ab 26.12. eingebaut", r.returncode == 0 and "6 JPG-Pins" in r.stdout, r.stdout + r.stderr))
    # Ausgangslage am 25.12. um 12:45: Der PNG-Pin 26.12. steht schon im Feed, dann wird umgestellt
    alt = Path(tempfile.mkdtemp())
    for o in ("pinterest", "scripts"):
        shutil.copytree(W / o, alt / "r" / o)
    c, g, aus = lauf(alt, datetime(2026, 12, 25, 12, 45))
    e.append(("vorher: PNG-Pins 25 und 26 im Feed", c == 0 and g == ["2026-12-25-01", "2026-12-26-01"], aus))
    shutil.copytree(alt / "server", t / "server")
    c, g, aus = lauf(t, datetime(2026, 12, 25, 15, 0))
    e.append(("25.12. 15:00 umgestellt: PNG 25, JPG 26, kein Halt am Bestand", c == 0 and g == ["2026-12-25-01", "2026-12-26-j1"], aus))
    x = (t / "server/live/pinterest/pins.xml").read_text()
    e.append(("JPG-Pin nennt image/jpeg und .jpg, Bild liegt daneben", 'wasser.jpg" type="image/jpeg"' in x and (t / "server/live/pinterest/bilder/SW_pin_2026-12-26_wasser.jpg").is_file(), x))
    da, neu_max, gesehen, schlecht, leer = set(g), 0, {}, [], []
    z = datetime(2026, 12, 25, 18, 0)
    for k in range(4 * 27):  # alle sechs Stunden bis 21.01.
        z += timedelta(hours=6)
        c, g, aus = lauf(t, z)
        if c:
            schlecht.append(f"{z}: {aus}")
        if "kein Pin fällig" in aus:
            leer.append(z)
            continue
        for x in set(g) - da:
            gesehen.setdefault((z - timedelta(hours=12, minutes=30)).date(), []).append(x)
        da |= set(g)
        for x in g:
            tag = datetime.fromisoformat(x[:10])
            if x.endswith("-j1") or x.startswith("2027"):
                neu_max = max(neu_max, (z.date() - tag.date()).days)
    e.append(("alle Läufe bis 21.01. grün mit festem Sollwert", not schlecht, "\n".join(schlecht[:2])))
    e.append(("höchstens ein neuer Eintrag je Tag", all(len(v) == 1 for v in gesehen.values()), str(gesehen)))
    e.append(("alle 6 Dezember- und 10 Januar-Pins kamen", len([x for x in da if x.endswith("-j1")]) == 6 and len([x for x in da if x.startswith("2027")]) == 10, str(sorted(da))))
    e.append(("JPG-Pins stehen 7 Tage über ihren Tag hinaus", neu_max == 7, str(neu_max)))
    e.append(("Lücke nur zwischen 08.01. und 10.01. 12:30", bool(leer) and min(leer) >= datetime(2027, 1, 8) and max(leer) < datetime(2027, 1, 10, 12, 30), str(leer)))
    return e


def rot(name, text, ab="2026-12-26", vor=None):
    _, r = kopie(ab, vor)
    return [("Gegenprobe rot: " + name, r.returncode != 0 and text in r.stdout + r.stderr, r.stdout + r.stderr)]


def bild(r):
    with open(r / "pinterest/bilder/SW_pin_2026-12-28_betriebszeit.png", "ab") as f:
        f.write(b"x")


def text(r):
    p = r / "pinterest/pins.xml"
    p.write_text(p.read_text(encoding="utf-8").replace("so rechnen Sie", "so rechnest du", 1), encoding="utf-8")


def jpg_getauscht():
    """Ein nach dem Bau vertauschtes JPG darf nicht hochgeladen werden."""
    t, _ = kopie()
    shutil.copy(t / "r/pinterest/bilder/SW_pin_2026-12-27_batterien.jpg", t / "r/pinterest/bilder/SW_pin_2026-12-26_wasser.jpg")
    c, g, aus = lauf(t, datetime(2026, 12, 25, 15, 0))
    return [("Gegenprobe rot: JPG nach dem Bau vertauscht", c != 0 and not g, aus)]


def ohne_verweil():
    """Ohne die sieben Tage weicht der Feed vom Sollwert ab."""
    t, _ = kopie()
    p = t / "r/scripts/feed/feed_filter.py"
    p.write_text(p.read_text(encoding="utf-8").replace("VERWEIL = 7", "VERWEIL = 0"), encoding="utf-8")
    c, g, aus = lauf(t, datetime(2026, 12, 28, 15, 0))
    return [("Gegenprobe rot: Verweildauer entfernt", c != 0 and not g, aus)]


FAELLE = [ablauf, jpg_getauscht, ohne_verweil,
          lambda: rot("PNG geändert", "nicht die freigegebene Fassung", vor=bild),
          lambda: rot("Text geändert", "nicht die freigegebene Fassung", vor=text),
          lambda: rot("kein Pin mehr übrig", "keinen Dezember-Pin", ab="2026-12-32")]
if __name__ == "__main__":
    with ThreadPoolExecutor(4) as p:
        alle = [x for r in p.map(lambda f: f(), FAELLE) for x in r]
    for n, gut, aus in alle:
        print(("GRÜN " if gut else "ROT  ") + n + ("" if gut else "\n     " + aus[-1500:]))
    schlecht = sum(not g for _, g, _ in alle)
    print("ERGEBNIS:", f"ALLES GRÜN ({len(alle)})" if not schlecht else f"{schlecht} ROT")
    sys.exit(bool(schlecht))
