#!/usr/bin/env python3
"""(Einzelfreigabe, EIL-SW-FEED-EINZELN) Baut aus pinterest/pins.xml (Repo = Freigabe) die Live-Fassung: nur Items, deren pubDate
höchstens VORLAUF Stunden in der Zukunft liegt (alte bleiben, eindeutige guid). Ausgabe: Feed-Datei
und Liste der Bild-URLs. Aufruf: feed_filter.py <pins.xml> <ausgabe.xml> <bilderliste.txt> <vorlauf_h> [jetzt_iso]"""
import re, sys
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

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
frei, tage = [], set()
for it in items:
    if not re.search(r"<freigabe>\s*\d+\s*</freigabe>", it):
        continue  # ohne Freigabe kein Item
    pd = parsedate_to_datetime(re.search(r"<pubDate>([^<]+)</pubDate>", it).group(1))
    tag = pd.astimezone(BER).date()
    if tag < heute or pd > jetzt + timedelta(hours=vorlauf):
        continue
    frei.append((pd, tag, re.sub(r"<freigabe>.*?</freigabe>\n?", "", it, flags=re.S)))
frei.sort(key=lambda x: x[0])  # ältestes zuerst; je Tag nur das erste
frei = [(pd, it) for pd, tag, it in frei if not (tag in tage or tage.add(tag))]
if not frei:
    sys.exit("LEER: kein freigegebenes Item im Vorlauf")
out = kopf + "".join(i for _, i in frei) + rest
open(aus, "w", encoding="utf-8", newline="").write(out)
urls = re.findall(r'<media:content url="([^"]+)"', out)
open(bilder, "w").write("\n".join(urls) + "\n")
print(f"{len(frei)} von {len(items)} Items live-fähig")
