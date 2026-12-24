#!/usr/bin/env python3
"""Gegenproben zu den fünf Karussells des Regelbetriebs (EIL-SW-SOCIAL-REGELBETRIEB) an der Mac-Attrappe aus test_sw_einbau.py.
Aufruf im Repo: python3 -I scripts/mac/test_regel.py   (kein Netz, kein Konto, sendet nichts)"""
import importlib.util, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

sys.dont_write_bytecode = True
_s = importlib.util.spec_from_file_location("t", Path(__file__).with_name("test_sw_einbau.py"))
t = importlib.util.module_from_spec(_s)
_s.loader.exec_module(t)
W, Mac, ok, rot, sh = t.WURZEL, t.Mac, t.ok, t.rot, t.sh
_s = importlib.util.spec_from_file_location("b", W / "scripts/mac/sw_bilder.py")
b = importlib.util.module_from_spec(_s)
_s.loader.exec_module(b)
ALT_MAIN, MITTE, NEU = (c for c, _ in b.KETTE)
HEUTE = "2026-12-24T18:00:00+01:00"
PAKETE = {"IG2512": "2026-12-25", "IG2812": "2026-12-28", "IG0101": "2027-01-01", "IG0801": "2027-01-08", "IG1101": "2027-01-11"}

KI_SATZ = "?\n\nTexte entstehen mit KI-Hilfe."


def datei(p):
    return f"{PAKETE[p]}_1830_ig_sw_k{p[2:]}.json"


def bilder(m, modus, basis, extra=""):
    c = f"""import sys, importlib.util
sys.dont_write_bytecode = True
s = importlib.util.spec_from_file_location("b", {str(W / 'scripts/mac/sw_bilder.py')!r}); b = importlib.util.module_from_spec(s); s.loader.exec_module(b)
b.BASIS, b.WARTEN, b.TAKT = {basis!r}, 1, 0.2
{extra}
sys.argv = ["sw_bilder.py", {modus!r}]
sys.exit(b.main())"""
    r = subprocess.run([sys.executable, "-I", "-c", c], capture_output=True, text=True, env={**os.environ, "HOME": str(m.h)})
    m.aus = r.stdout + r.stderr
    return r.returncode


def fern(m):
    return sh("git", "-C", str(m.remote), "rev-parse", "refs/heads/main").strip()


def setze(m, stand):
    sh("git", "-C", str(m.remote), "update-ref", "refs/heads/main", stand)


def commit(repo, vorher, name):
    """Legt im Repo einen Commit auf „vorher“ an, der genau eine Datei hinzufügt. Kein Zweig ändert sich."""
    env = {**os.environ, "GIT_INDEX_FILE": tempfile.mktemp(), **{f"GIT_{w}_{k}": v for w in ("AUTHOR", "COMMITTER") for k, v in (("NAME", "t"), ("EMAIL", "t@example.org"))}}

    def g(*a, ein=None):
        return subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True, input=ein, env=env, check=True).stdout.strip()
    g("read-tree", vorher)
    g("update-index", "--add", "--cacheinfo", f"100644,{g('hash-object', '-w', '--stdin', ein='fremd')},{name}")
    return g("commit-tree", g("write-tree"), "-p", vorher, "-m", "fremd")


def main():
    B = t.server(W)
    leer = Path(tempfile.mkdtemp())
    shutil.copytree(W / "ig45/sw01", leer / "ig45/sw01")
    L = t.server(leer)

    # Bilder: von beiden möglichen Ständen aus
    m = Mac(L)
    ok("Bilder prüfen ändert main nicht", bilder(m, "pruefen", L) == 0 and "39 neue JPEG" in m.aus and fern(m) == ALT_MAIN, m)
    ok("main rückt von 3bfb0e06 bis zum neuen Bild-Commit vor", bilder(m, "online", L) == 3 and "NOCH NICHT ONLINE: 39 von 39" in m.aus and fern(m) == NEU, m)
    m = Mac(L)
    setze(m, MITTE)
    ok("main rückt von edea9f3f vor (SW05-Block lief schon)", bilder(m, "online", L) == 3 and fern(m) == NEU, m)
    ok("alle 39 online: grün", bilder(m, "online", B) == 0 and "39/39 bytegleich online" in m.aus, m)
    d = sh("git", "-C", str(m.remote), "diff", "--name-only", ALT_MAIN, "main").split()
    ok("auf main kamen nur 39 Bilder dazu", len(d) == 39 and all(x.startswith("ig45/") and x.endswith(".jpg") for x in d))
    m = Mac(L)
    setze(m, "0bbebc9")
    ok("Gegenprobe rot: main steht woanders", bilder(m, "online", L) == 1 and "STOPP: main steht auf 0bbebc9" in m.aus and fern(m).startswith("0bbebc9"), m)
    m = Mac(L)
    ok("Gegenprobe rot: ein Bild-Commit mit falscher Anzahl", bilder(m, "online", L, "b.KETTE[2] = (b.KETTE[2][0], 24)") == 1 and "anderes als 24" in m.aus and fern(m) == ALT_MAIN, m)
    ok("Gegenprobe rot: Zwischenschritt ausgelassen", bilder(m, "online", L, "del b.KETTE[1]") == 1 and "anderen Vorgänger" in m.aus and fern(m) == ALT_MAIN, m)

    # main rückt zwischen Prüfung und Push weiter: GitHub muss ablehnen, nichts wird überschrieben
    m = Mac(L)
    fremd = commit(m.remote, ALT_MAIN, "fremd.txt")
    zwischen = f"""import subprocess
echt = b.main_fern
def weiter():
    b.main_fern, r = echt, echt()
    subprocess.run(["git", "-C", {str(m.remote)!r}, "update-ref", "refs/heads/main", {fremd!r}], check=True)
    return r
b.main_fern = weiter"""
    ok("Gegenprobe rot: main rückt während des Laufs weiter", bilder(m, "online", L, zwischen) == 1 and "STOPP: git push" in m.aus and fern(m) == fremd, m)
    for name in ("warteschlange/fremd.json", "ig45/regel/fremd.txt", "scripts/fremd.jpg"):
        m = Mac(L)
        c = commit(m.r, ALT_MAIN, name)
        ok(f"Gegenprobe rot: Bild-Commit mit {name}", bilder(m, "online", L, f"b.KETTE = [b.KETTE[0], ({c!r}, 1)]") == 1 and "anderes als 1 neue" in m.aus and fern(m) == ALT_MAIN, m)

    # KI-Satz (O129, Übergang): genau einmal, ganz am Ende
    texte = [json.loads((W / "vorrat/regel" / datei(p)).read_text())["text"] for p in PAKETE]
    ok("alle fünf Texte enden mit dem KI-Satz", all(x.endswith(KI_SATZ) and x.count("KI-Hilfe") == 1 for x in texte))

    # Jede Jobdatei einzeln auf einem frischen Mac
    for p, tag in PAKETE.items():
        m = Mac(B)
        setze(m, NEU)
        v = m.stand()
        c = m.lauf("einbauen", p, jetzt=HEUTE)
        ok(f"{p} allein: grün, genau 1 Beitrag", c == 0 and f"TROCKENLAUF: {tag[8:]}.{tag[5:7]}. 18:30 {datei(p)}" in m.aus and "genau 1 Beitrag" in m.aus and "5/5" in m.aus, m)
        n = m.stand()
        ok(f"{p}: zweiter Einbau ändert nichts", m.lauf("einbauen", p, jetzt=HEUTE) == 0 and m.stand() == n, m)
        ok(f"{p}: Rückweg bytegleich", m.lauf("rueckweg", p) == 0 and m.stand() == v, m)

    # Alle zusammen, mit SW05 und JANUAR, in ungünstiger Reihenfolge
    m = Mac(B)
    setze(m, NEU)
    folge = [("IG1101",), ("IG2812",), ("SW05",), ("JANUAR", "--freigabe", "7959689353"), ("IG0101",), ("IG2512",), ("IG0801",)]
    ok("alle sieben Pakete nacheinander grün", all(m.lauf("einbauen", *x, jetzt=HEUTE) == 0 for x in folge), m)
    ok("acht Beiträge in der Schlange, letzter Lauf zeigt alle acht", len(m.schlange()) == 8 and "genau 8 Beitrag" in m.aus, m)
    ok("Rückweg eines Pakets lässt die anderen und die Sperren stehen", m.lauf("rueckweg", "IG1101") == 0 and len(m.schlange()) == 7
       and len(list((m.s / "status/pruefen").glob("*_ig_*.json"))) >= 10 and m.lauf("einbauen", "IG1101", jetzt=HEUTE) == 0, m)
    for f in (m.r / "warteschlange_pausiert").glob("*.json"):  # schlimmster Fall: ein Abruf holt die Altbeiträge zurück
        shutil.copy(f, m.r / "warteschlange" / f.name)
    zeiten = [("2026-12-25T18:29", None), ("2026-12-25T18:30", datei("IG2512")), ("2026-12-25T18:45", None), ("2026-12-26T11:00", "2026-12-26_1100_ig_sw05.json"),
              ("2026-12-28T18:30", datei("IG2812")), ("2026-12-28T18:45", None), ("2027-01-01T18:30", datei("IG0101")), ("2027-01-02T11:00", "2027-01-02_1100_ig_sw_0201.json"),
              ("2027-01-08T18:30", datei("IG0801")), ("2027-01-09T11:00", "2027-01-09_1100_ig_sw_0901.json"), ("2027-01-11T18:30", datei("IG1101")), ("2027-01-12T09:00", None)]
    aus = [m.senden(z + ":00+01:00") for z, _ in zeiten]
    m.aus = "\n".join(aus)
    ok("echter Sender: jeder Beitrag einmal zum Termin, sonst nichts", all((a.count("VEROEFFENTLICHT") == 1 and n + " 200" in a) if n else "VEROEFFENTLICHT" not in a for a, (_, n) in zip(aus, zeiten)), m)
    ok("Beleg grün für alle fünf", all(m.lauf("beleg", p) == 0 for p in PAKETE), m)
    rot("nach dem Versand noch einmal einbauen", m, "einbauen", "IG1101", text="ein zweiter Versand wäre eine Dublette", jetzt="2027-01-11T10:00:00+01:00")

    # STOPP-Fälle
    P, E = "IG2812", ("einbauen", "IG2812")
    m = Mac(L)
    rot("Bilder noch nicht online", m, *E, text="HTTP 404", jetzt=HEUTE)
    m = Mac(B)
    setze(m, NEU)
    rot("weniger als 10 Minuten vorher", m, *E, text="zu spät", jetzt="2026-12-28T18:21:00+01:00")
    q = m.r / "warteschlange"
    job = json.loads((W / "vorrat/regel" / datei(P)).read_text())
    (q / "2026-12-28_1830_ig_sw_2812.json").write_text(json.dumps({**job, "typ": "reel"}))
    rot("das gesperrte Tafelreel liegt am selben Termin", m, *E, text="unbekannte Datei", jetzt=HEUTE)
    rot("das Tafelreel, sogar ausdrücklich erlaubt", m, *E, "--erlaubt", "2026-12-28_1830_ig_sw_2812.json", text="selben Zeitfenster", jetzt=HEUTE)
    (q / "2026-12-28_1830_ig_sw_2812.json").unlink()
    (q / datei("IG0101")).write_text(json.dumps({**json.loads((W / "vorrat/regel" / datei("IG0101")).read_text()), "text": "anders"}))
    rot("ein bekannter Name mit fremdem Inhalt", m, *E, text="unbekannte Datei", jetzt=HEUTE)
    (q / datei("IG0101")).unlink()
    shutil.copy(W / "vorrat/regel" / datei("IG2512"), q)
    rot("ein überfälliger Beitrag liegt noch ungesendet", m, *E, text="unbekannte Datei", jetzt="2026-12-26T12:00:00+01:00")
    (q / datei("IG2512")).unlink()
    (q / datei(P)).write_text("{}")
    rot("eigene Datei liegt mit anderem Inhalt da", m, *E, text="anderem Inhalt", jetzt=HEUTE)
    alt = json.loads((W / "vorrat/regel" / datei(P)).read_text())
    alt["text"] = alt["text"].removesuffix(KI_SATZ[1:])
    (q / datei(P)).write_text(json.dumps(alt, ensure_ascii=False, indent=2) + "\n")
    rot("die frühere Fassung ohne KI-Satz liegt schon in der Schlange", m, *E, text="anderem Inhalt", jetzt=HEUTE)
    print("ERGEBNIS:", "ALLES GRÜN" if not t.fehler else f"{t.fehler} ROT")
    return bool(t.fehler)


if __name__ == "__main__":
    sys.exit(main())
