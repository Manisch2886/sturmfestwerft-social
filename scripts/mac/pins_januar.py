#!/usr/bin/env python3
"""Januar-Pins (W22-50) im Feed freischalten und den Sollwert zur Uhrzeit nennen. Arbeitet nur in der eigenen Kopie des Repos.
  pins_januar.py freigeben <ID> [<guid>=<ID> ...]       trägt die Kommentar-ID der Stufe 2 ein und ergänzt ITEMHASH.tsv.
      Ein Pin, der nach dieser Freigabe geändert wurde (Spalte freigabe_nach), braucht seine eigene, neuere ID. Fehlt sie,
      bleibt er gesperrt und damit der Feed ab seinem Vortag.
  pins_januar.py soll [ISO-Zeit]                        gibt „<guid des nächsten Pins> <sha256 des Feeds>“ aus
  pins_januar.py fenster [ISO-Zeit]                     Zeitpunkte, ab denen die kommenden Pins im Feed stehen
  pins_januar.py tabelle                                rechnet SOLL_FEED.tsv neu (nur beim Bauen)"""
import hashlib, re, subprocess, sys, tempfile
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

BER = ZoneInfo("Europe/Berlin")
W = Path(__file__).resolve().parents[2]
FEED, REF, SOLL, TAB = W / "pinterest/pins.xml", W / "pinterest/ITEMHASH.tsv", W / "scripts/mac/PINS_JANUAR.tsv", W / "scripts/mac/SOLL_FEED.tsv"
ANTRAG = 7958508732  # wie in sw_einbau.py
sha = lambda b: hashlib.sha256(b).hexdigest()


def zeilen(p):
    return [z.split("\t") for z in p.read_text(encoding="utf-8").splitlines()[1:]]


def freigeben(kid, *einzeln):
    if not re.fullmatch(r"\d{9,12}", kid) or int(kid) <= ANTRAG:
        sys.exit(f"STOPP: keine gültige Kommentar-ID (die Freigabe muss neuer sein als der Antrag {ANTRAG})")
    einzeln = dict(e.split("=", 1) for e in einzeln)
    offen = []
    t, ref = FEED.read_text(encoding="utf-8"), REF.read_text(encoding="utf-8")
    for guid, berlin, h_item, bild, h_bild, nach in zeilen(SOLL):
        it = [i for i in re.findall(r"<item>.*?</item>", t, re.S) if f">{guid}</guid>" in i]
        if len(it) != 1 or sha(it[0].encode()) != h_item:
            sys.exit(f"STOPP: {guid} ist nicht die geprüfte Fassung oder schon freigegeben")
        if sha((W / bild).read_bytes()) != h_bild:
            sys.exit(f"STOPP: Bild zu {guid} weicht ab")
        k = einzeln.get(guid, kid)
        if not re.fullmatch(r"\d{9,12}", k) or int(k) <= int(nach):
            offen.append(guid)
            continue
        neu = it[0].replace("</guid>\n", f"</guid>\n<freigabe>{k}</freigabe>\n", 1)
        t = t.replace(it[0], neu)
        ref += "\t".join((guid, berlin, k, sha(neu.encode()), bild, h_bild)) + "\n"
    FEED.write_text(t, encoding="utf-8")
    REF.write_text(ref, encoding="utf-8")
    print(f"freigegeben: {len(zeilen(SOLL)) - len(offen)} Januar-Pins mit {kid}" + (f", einzeln: {einzeln}" if einzeln else ""))
    for g in offen:
        print(f"OHNE FREIGABE: {g} (nachträglich geändert, braucht eine neuere Kommentar-ID)")


def soll(jetzt):
    for von, bis, guid, h in zeilen(TAB):
        if datetime.fromisoformat(von) <= jetzt < datetime.fromisoformat(bis):
            return guid, h
    return None


def fenster(jetzt):
    """Ab wann der jeweils nächste, noch kommende Pin im Feed steht: je Pin der Vortag 12:30."""
    return [von for von, bis, guid, h in zeilen(TAB) if datetime.fromisoformat(von) > jetzt and von[11:16] == "12:30"]


def tabelle():
    """Je Zeitfenster einmal mit dem echten Filter rechnen. Voraussetzung: alle Pins sind (probeweise) freigegeben."""
    tage = sorted(datetime.fromisoformat(z[1]) for z in zeilen(REF))
    grenzen = sorted({t - timedelta(days=1) for t in tage} | {datetime(t.year, t.month, t.day, tzinfo=BER) + timedelta(days=k) for t in tage for k in range(9)})  # bis 7 Tage Verweildauer der JPG-Pins
    aus = ["von\tbis\tnaechster_pin\tsha256_feed"]
    with tempfile.TemporaryDirectory() as d:
        for a, b in zip(grenzen, grenzen[1:]):
            r = subprocess.run([sys.executable, "-I", str(W / "scripts/feed/feed_filter.py"), str(FEED), d + "/x", d + "/b", "24", a.isoformat()], capture_output=True, text=True)
            if r.returncode or "MELDUNG" in r.stdout:
                if "LEER" in r.stderr and "MELDUNG" not in r.stdout:
                    continue
                sys.exit(r.stdout + r.stderr)
            x = Path(d + "/x").read_bytes()
            aus.append("\t".join((a.astimezone(BER).isoformat(), b.astimezone(BER).isoformat(), re.findall(r"<guid[^>]*>([^<]+)", x.decode())[-1], sha(x))))
    TAB.write_text("\n".join(aus) + "\n", encoding="utf-8")
    print(f"{len(aus) - 1} Zeitfenster")


if __name__ == "__main__":
    b = sys.argv[1] if len(sys.argv) > 1 else ""
    if b == "freigeben" and len(sys.argv) >= 3:
        freigeben(*sys.argv[2:])
    elif b == "soll":
        s = soll(datetime.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else datetime.now(BER))
        print(*(s or ("KEINER", "-")))
    elif b == "fenster":
        print(*fenster(datetime.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else datetime.now(BER)), sep="\n")
    elif b == "tabelle":
        tabelle()
    else:
        sys.exit(__doc__)
