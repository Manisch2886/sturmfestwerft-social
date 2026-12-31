#!/usr/bin/env python3
"""Film-Pins und Januar-Pins nach STUFE2.tsv freischalten (EIL-SW-513-FILM-PINS). Arbeitet nur in der eigenen Kopie des Repos.
  film_pins.py uebernehmen <STUFE2.tsv> <Live-Feed oder -> [ISO-Zeit]
      Jede Zeile der Liste muss Wort für Wort zur Vorlage passen, geändert werden darf nur „stand“ (OFFEN, FREI, GESPERRT) und
      „kommentar“ (Nummer der Stufe 2). FREI geht in pins.xml und ITEMHASH.tsv, danach wird SOLL_FEED.tsv neu gerechnet.
      Ein Pin, dessen Termin vorbei ist, bleibt draußen, außer er steht schon live. Nichts wird nachgeholt.
      sw-pin-2027-01-06-f1 ist der Ersatz für sw-pin-2027-01-04-f1: es kommt immer nur einer von beiden.
Exit 0 übernommen · 3 kein Pin FREI, nichts geändert · 1 STOPP"""
import re, sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pins_januar import BER, FEED, REF, W, sha, tabelle

VORLAGE = W / "pinterest/STUFE2_VORLAGE.tsv"
ERSATZ = {"sw-pin-2027-01-06-f1": "sw-pin-2027-01-04-f1"}


def lies(p):
    z = [x.split("\t") for x in Path(p).read_text(encoding="utf-8").splitlines() if x.strip()]
    if not z or any(len(x) != 8 for x in z):
        sys.exit("STOPP: STUFE2.tsv hat nicht in jeder Zeile acht Felder, mit Tabulator getrennt")
    return z


def uebernehmen(liste, live, jetzt):
    soll, ist = lies(VORLAGE), lies(liste)
    if [z[:6] for z in soll] != [z[:6] for z in ist]:
        sys.exit("STOPP: STUFE2.tsv passt nicht zur Vorlage dieses Standes")
    da = set() if live == "-" else set(re.findall(r"<guid[^>]*>([^<]+)</guid>", Path(live).read_text(encoding="utf-8")))
    t, ref = FEED.read_text(encoding="utf-8"), REF.read_text(encoding="utf-8")
    vorbei = {z[0] for z in ist[1:] if datetime.fromisoformat(z[1]) <= jetzt}
    frei = []
    for guid, termin, h_item, bild, h_bild, nach, stand, kid in ist[1:]:
        if stand not in ("OFFEN", "FREI", "GESPERRT"):
            sys.exit(f"STOPP: {guid} hat den unbekannten Stand „{stand}“")
        it = [i for i in re.findall(r"<item>.*?</item>", t, re.S) if f">{guid}</guid>" in i]
        if len(it) != 1 or sha(it[0].encode()) != h_item:
            sys.exit(f"STOPP: {guid} ist nicht die geprüfte Fassung oder schon freigegeben")
        if sha((W / bild).read_bytes()) != h_bild:
            sys.exit(f"STOPP: Bild zu {guid} weicht ab")
        if stand != "FREI":
            print(f"{stand}: {guid} bleibt draußen")
            continue
        if not re.fullmatch(r"\d{9,12}", kid) or int(kid) <= int(nach):
            sys.exit(f"STOPP: {guid} steht auf FREI, aber ohne gültige Kommentar-Nummer (muss neuer sein als {nach})")
        erst = ERSATZ.get(guid)
        if guid in vorbei and guid not in da:
            print(f"VORBEI: {guid} wird nicht nachgeholt")
            continue
        if erst and guid not in da and (erst in da or erst in [g for g, _ in frei]):
            print(f"ERSATZ UNNÖTIG: {guid}, der Pin vom 04.01. ist noch rechtzeitig oder schon live")
            continue
        neu = it[0].replace("</guid>\n", f"</guid>\n<freigabe>{kid}</freigabe>\n", 1)
        t = t.replace(it[0], neu)
        ref += "\t".join((guid, termin, kid, sha(neu.encode()), bild, h_bild)) + "\n"
        frei.append((guid, termin))
    if not [g for g, _ in frei if g not in vorbei]:
        print("OFFEN: kein kommender Pin steht auf FREI, nichts geändert")
        sys.exit(3)
    if len({x[:10] for _, x in frei}) != len(frei):
        sys.exit("STOPP: zwei Pins am selben Tag")
    FEED.write_text(t, encoding="utf-8")
    REF.write_text(ref, encoding="utf-8")
    tabelle()
    for g, x in frei:
        print(f"FREI: {g} am {x[8:10]}.{x[5:7]}. um {x[11:16]}")


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) not in (3, 4) or a[0] != "uebernehmen":
        sys.exit(__doc__)
    uebernehmen(a[1], a[2], datetime.fromisoformat(a[3]) if len(a) == 4 else datetime.now(BER))
