#!/usr/bin/env python3
"""Baut aus pinterest/pins.xml (Repo = Freigabe) die Live-Fassung: nur Items, deren pubDate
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
frei = []
for it in items:
    pd = parsedate_to_datetime(re.search(r"<pubDate>([^<]+)</pubDate>", it).group(1))
    if pd <= jetzt + timedelta(hours=vorlauf):
        frei.append((pd, it))
frei.sort(key=lambda x: x[0])  # ältestes zuerst
if not frei:
    sys.exit("LEER: noch kein Item im Vorlauf")
out = kopf + "".join(i for _, i in frei) + rest
open(aus, "w", encoding="utf-8", newline="").write(out)
urls = re.findall(r'<media:content url="([^"]+)"', out)
open(bilder, "w").write("\n".join(urls) + "\n")
print(f"{len(frei)} von {len(items)} Items live-fähig")
