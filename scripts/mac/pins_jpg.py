#!/usr/bin/env python3
"""Plan B für den Pinterest-Feed: JPG statt PNG, sieben Tage Verweildauer (Zentrale 7977789966). Läuft beim Bauen, nicht am Mac.
  pins_jpg.py bauen <ID> <JJJJ-MM-TT>   nimmt ab diesem Pin-Tag die JPG-Fassungen in den Feed. <ID>: Kommentar-ID der Stufe 2 für die JPGs.
      Der Tag muss der Pin von morgen sein: Sein Eintrag erscheint am Vortag 12:30, danach kommt je Tag einer dazu.
  pins_jpg.py tabelle                   rechnet SOLL_FEED.tsv neu, Januar-Pins dabei probeweise freigegeben
Titel, Text und Ziel bleiben gleich, neu sind Kennung (-j1) und Bildtyp. Der PNG-Eintrag bleibt in der Quelle, damit ein schon
sichtbarer PNG-Pin die Bestandsprüfung nicht anhält; je Tag geht nur der erste Eintrag live, das ist die JPG-Fassung."""
import hashlib, re, shutil, subprocess, sys, tempfile
from pathlib import Path

W = Path(__file__).resolve().parents[2]
FEED, REF = W / "pinterest/pins.xml", W / "pinterest/ITEMHASH.tsv"
sha = lambda b: hashlib.sha256(b).hexdigest()


def tabelle():
    with tempfile.TemporaryDirectory() as d:
        for o in ("pinterest", "scripts"):
            shutil.copytree(W / o, Path(d) / o)
        for a in (["freigeben", "999999999999"], ["tabelle"]):
            r = subprocess.run([sys.executable, "-I", d + "/scripts/mac/pins_januar.py", *a], capture_output=True, text=True)
            if r.returncode or "OHNE FREIGABE" in r.stdout:
                sys.exit("STOPP: " + r.stdout + r.stderr)
        shutil.copy(d + "/scripts/mac/SOLL_FEED.tsv", W / "scripts/mac/SOLL_FEED.tsv")
        print(r.stdout.strip())


def bauen(kid, ab):
    if not re.fullmatch(r"\d{9,12}", kid) or int(kid) <= 7977789966:
        sys.exit("STOPP: Kommentar-ID der Stufe 2 fehlt oder ist älter als der Auftrag")
    t, ref = FEED.read_text(encoding="utf-8"), REF.read_text(encoding="utf-8")
    if "-j1</guid>" in t:
        sys.exit("STOPP: JPG-Fassungen sind schon eingebaut")
    n = 0
    for z in ref.splitlines()[1:]:
        guid, berlin, _, h_item, bild, h_bild = z.split("\t")
        if not guid.startswith("sw-pin-2026-") or berlin[:10] < ab:
            continue
        alt = [i for i in re.findall(r"<item>.*?</item>", t, re.S) if f">{guid}</guid>" in i]
        if len(alt) != 1 or sha(alt[0].encode()) != h_item or sha((W / bild).read_bytes()) != h_bild:
            sys.exit(f"STOPP: {guid} ist nicht die freigegebene Fassung")
        jpg, neu_guid = bild[:-4] + ".jpg", guid[:-2] + "j1"
        neu = alt[0].replace(guid, neu_guid).replace(bild, jpg).replace('type="image/png"', 'type="image/jpeg"')
        neu = re.sub(r"<freigabe>\d+</freigabe>", f"<freigabe>{kid}</freigabe>", neu)
        t = t.replace(alt[0], neu + "\n" + alt[0])
        ref += "\t".join((neu_guid, berlin, kid, sha(neu.encode()), jpg, sha((W / jpg).read_bytes()))) + "\n"
        n += 1
    if not n:
        sys.exit("STOPP: ab diesem Tag gibt es keinen Dezember-Pin mehr")
    FEED.write_text(t, encoding="utf-8")
    REF.write_text(ref, encoding="utf-8")
    print(f"{n} JPG-Pins ab {ab} mit Freigabe {kid}")
    tabelle()


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) == 3 and a[0] == "bauen" and re.fullmatch(r"2026-12-\d\d", a[2]):
        bauen(a[1], a[2])
    elif a == ["tabelle"]:
        tabelle()
    else:
        sys.exit(__doc__)
