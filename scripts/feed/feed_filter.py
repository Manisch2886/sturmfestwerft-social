#!/usr/bin/env python3
"""(Einzelfreigabe, EIL-SW-FEED-EINZELN) Baut aus pinterest/pins.xml (Repo = Freigabe) die Live-Fassung: nur Items, deren pubDate
höchstens VORLAUF Stunden in der Zukunft liegt (alte bleiben, eindeutige guid). Ausgabe: Feed-Datei
und Liste der Bild-URLs. Aufruf: feed_filter.py <pins.xml> <ausgabe.xml> <bilderliste.txt> <vorlauf_h> [jetzt_iso]"""
import hashlib, os, re, sys
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime, parsedate_to_datetime

quelle, aus, bilder, vorlauf = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4])
jetzt = datetime.fromisoformat(sys.argv[5]) if len(sys.argv) > 5 else datetime.now(timezone.utc)
t = open(quelle, encoding="utf-8").read()
items = re.findall(r"<item>.*?</item>\n?", t, re.S)
kopf, rest = t.split("<item>", 1)[0], t.rsplit("</item>", 1)[-1].lstrip("\n")
guids = re.findall(r"<guid[^>]*>([^<]+)</guid>", t)
if len(guids) != len(set(guids)) or len(guids) != len(items):
    sys.exit("ROT: guid fehlt oder doppelt")
# Einzelfreigabe: nur Items mit <freigabe>=PR-Kommentar-ID (Ziffern); höchstens 1 Item je Berlin-Kalendertag;
# Rückstand verfällt (Tag vor heute wird nie nachgeliefert); sichtbar frühestens VORLAUF h vor pubDate.
from zoneinfo import ZoneInfo
BER = ZoneInfo("Europe/Berlin")
heute = jetzt.astimezone(BER).date()
# (Zentrale 7977789966) JPG-Pins bleiben nach ihrem Tag noch VERWEIL Tage im Feed, PNG-Pins fallen wie bisher um Mitternacht heraus.
VERWEIL = 7
# (EIL-SW-FEED-ITEMHASH) Referenz pinterest/ITEMHASH.tsv: je Kennung sha256 des exakten <item>…</item> samt
# <freigabe>-Zeile (ohne Schluss-Zeilenumbruch) und sha256 der Bilddatei. Abweichung/fehlende Zeile = Pin weglassen + melden.
WURZEL = os.path.dirname(os.path.dirname(os.path.abspath(quelle)))
REF = {}
_ref = os.path.join(os.path.dirname(os.path.abspath(quelle)), "ITEMHASH.tsv")
if os.path.isfile(_ref):
    for z in open(_ref, encoding="utf-8").read().splitlines()[1:]:
        f = z.split("\t")
        if len(f) == 6:
            REF[f[0]] = (f[3], f[4], f[5])
def sha(b): return hashlib.sha256(b).hexdigest()
def hash_ok(it):
    g = re.search(r"<guid[^>]*>([^<]+)</guid>", it).group(1)
    if g not in REF:
        return f"MELDUNG {g}: keine Referenzzeile, Pin weggelassen"
    h_item, bpfad, h_bild = REF[g]
    if sha(it.rstrip("\n").encode("utf-8")) != h_item:
        return f"MELDUNG {g}: Item-Hash weicht ab (Titel/Termin/Ziel/Beschreibung/Freigabe), Pin weggelassen"
    m = re.search(r'<media:content url="https://sturmfestwerft\.de/([^"]+)"', it)
    if not m or m.group(1) != bpfad:
        return f"MELDUNG {g}: Bildadresse weicht von Referenz ab, Pin weggelassen"
    try:
        if sha(open(os.path.join(WURZEL, bpfad), "rb").read()) != h_bild:
            return f"MELDUNG {g}: Bilddatei-Hash weicht ab, Pin weggelassen"
    except OSError:
        return f"MELDUNG {g}: Bilddatei fehlt, Pin weggelassen"
    return None
meldungen = []
frei, tage = [], set()
for it in items:
    if not re.search(r"<freigabe>\s*\d+\s*</freigabe>", it):
        continue  # ohne Freigabe kein Item
    pd = parsedate_to_datetime(re.search(r"<pubDate>([^<]+)</pubDate>", it).group(1))
    tag = pd.astimezone(BER).date()
    bleibt = VERWEIL if 'type="image/jpeg"' in it else 0
    if tag + timedelta(days=bleibt) < heute or pd > jetzt + timedelta(hours=vorlauf):
        continue
    fehler = hash_ok(it)
    if fehler:
        meldungen.append(fehler)
        continue
    frei.append((pd, tag, re.sub(r"<freigabe>.*?</freigabe>\n?", "", it, flags=re.S)))
frei.sort(key=lambda x: x[0])  # ältestes zuerst; je Tag nur das erste
frei = [(pd, it) for pd, tag, it in frei if not (tag in tage or tage.add(tag))]
# (EIL-SW-FEED-RETTUNG, Feldvergleich mit dem Aufsatzfinder-Feed, der ankommt) Der Feed trägt nie ein Datum aus der Zukunft:
# pubDate = Zeitpunkt, ab dem der Pin im Feed steht (Termin minus VORLAUF), kein lastBuildDate. Geprüft und gehasht wird
# weiter das unveränderte Item der Quelle; Auswahl, Reihenfolge und Verfall richten sich nach dem Termin. Gilt für Läufe ab
# 23.12.2026, damit die Belege der beiden Stände vom 21.12. (bcc2a37f, f304f165) nachrechenbar bleiben.
if heute.isoformat() >= "2026-12-23":
    kopf = re.sub(r"<lastBuildDate>[^<]*</lastBuildDate>\n?", "", kopf)
    frei = [(pd, re.sub(r"<pubDate>[^<]*</pubDate>", f"<pubDate>{format_datetime(pd - timedelta(hours=vorlauf))}</pubDate>", it)) for pd, it in frei]
for m in meldungen:
    print(m)
if not frei:
    sys.exit("LEER: kein freigegebenes Item im Vorlauf" + (f" ({len(meldungen)} wegen Hash-Abweichung weggelassen)" if meldungen else ""))
out = kopf + "".join(i for _, i in frei) + rest
open(aus, "w", encoding="utf-8", newline="").write(out)
urls = re.findall(r'<media:content url="([^"]+)"', out)
open(bilder, "w").write("\n".join(urls) + "\n")
print(f"{len(frei)} von {len(items)} Items live-fähig" + (f", {len(meldungen)} weggelassen" if meldungen else ""))
