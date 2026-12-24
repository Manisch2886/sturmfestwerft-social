#!/usr/bin/env python3
"""Gegenproben zu SW05 und sw_bilder.py an der Mac-Attrappe aus test_sw_einbau.py.
Aufruf im Repo: python3 -I scripts/mac/test_sw05.py   (kein Netz, kein Konto, sendet nichts)"""
import importlib.util, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

sys.dont_write_bytecode = True
_s = importlib.util.spec_from_file_location("t", Path(__file__).with_name("test_sw_einbau.py"))
t = importlib.util.module_from_spec(_s)
_s.loader.exec_module(t)
W, Mac, ok, rot, sh = t.WURZEL, t.Mac, t.ok, t.rot, t.sh
S5 = "2026-12-26_1100_ig_sw05.json"
E = ("einbauen", "SW05")
BILDER = "edea9f3fdaeeffe3704e3fd2ed672a326afb21b2"
ABEND, FRUEH = "2026-12-23T21:00:00+01:00", "2026-12-26T10:49:00+01:00"


def bilder(m, modus, basis, commit=BILDER, warten=1):
    c = f"""import sys, importlib.util
sys.dont_write_bytecode = True
s = importlib.util.spec_from_file_location("b", {str(W / 'scripts/mac/sw_bilder.py')!r}); b = importlib.util.module_from_spec(s); s.loader.exec_module(b)
b.BASIS, b.KETTE, b.WARTEN, b.TAKT = {basis!r}, [b.KETTE[0], ({commit!r}, 14)], {warten}, 0.2
sys.argv = ["sw_bilder.py", {modus!r}]
sys.exit(b.main())"""
    r = subprocess.run([sys.executable, "-I", "-c", c], capture_output=True, text=True, env={**os.environ, "HOME": str(m.h)})
    m.aus = r.stdout + r.stderr
    return r.returncode


def fern(m):
    return sh("git", "-C", str(m.remote), "rev-parse", "refs/heads/main").strip()


def main():
    B = t.server(W)
    alt = subprocess.run(["git", "-C", str(W), "show", f"origin/claude/project-thread-ddn3y8:warteschlange/{S5}"], capture_output=True, text=True)
    neu = json.loads((W / "vorrat/sw05" / S5).read_text())
    if alt.returncode == 0:
        neu_ohne = {k: v for k, v in neu.items() if k != "sha256"}
        ok("Jobdatei gleicht der freigegebenen, nur sha256 kam dazu", neu_ohne == json.loads(alt.stdout) and len(neu["sha256"]) == 5)
    # Bilder
    leer, l2 = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
    for o in (leer, l2):
        shutil.copytree(W / "ig45/sw01", o / "ig45/sw01")
    L = t.server(leer)
    m = Mac(L)
    vor = fern(m)
    rot("SW05, solange die Bilder nicht online sind", m, *E, text="HTTP 404", jetzt=ABEND)
    ok("Bilder prüfen: grün, main unverändert", bilder(m, "pruefen", L) == 0 and "main kann vorrücken" in m.aus and fern(m) == vor, m)
    ok("Bilder online: main rückt vor, ohne Pages Exit 3", bilder(m, "online", L) == 3 and "NOCH NICHT ONLINE: 14" in m.aus and fern(m) == BILDER, m)
    shutil.copytree(W / "ig45", leer / "ig45", dirs_exist_ok=True)
    ok("Wiederholung nach Pages: 14/14 grün", bilder(m, "online", L) == 0 and "14/14 bytegleich online" in m.aus, m)
    d = sh("git", "-C", str(m.remote), "diff", "--name-only", vor, "main").split()
    ok("auf main kamen nur 14 Bilder dazu, Warteschlange und Sender gleich", len(d) == 14 and all(x.startswith("ig45/") for x in d))
    with open(leer / "ig45/sw05/sw05_4.jpg", "ab") as f:
        f.write(b"x")
    ok("Gegenprobe rot: ein Bild online verändert", bilder(m, "online", L) == 3 and "anderer Inhalt" in m.aus, m)
    rot("SW05 mit verändertem Bild", m, *E, text="weicht ab", jetzt=ABEND)
    leer2 = t.server(l2)
    m = Mac(leer2)
    sh("git", "-C", str(m.remote), "update-ref", "refs/heads/main", "0bbebc9")
    ok("Gegenprobe rot: main steht woanders", bilder(m, "online", leer2) == 1 and "erwartet 3bfb0e06" in m.aus and fern(m).startswith("0bbebc9"), m)
    m = Mac(leer2)
    ok("Gegenprobe rot: fremder Commit statt Bild-Commit", bilder(m, "online", leer2, commit=sh("git", "-C", str(W), "rev-parse", "origin/claude/project-thread-dbw306").strip()) == 1 and "STOPP" in m.aus and fern(m) == vor, m)
    ok("Gegenprobe rot: Pages von hier nicht abrufbar, nichts vorgerückt", bilder(m, "online", t.server(tempfile.mkdtemp())) == 1 and "klappt hier nicht" in m.aus and fern(m) == vor, m)
    h = m.remote / "hooks" / "pre-receive"
    h.parent.mkdir(exist_ok=True)
    h.write_text("#!/bin/sh\nexit 1\n")
    h.chmod(0o755)
    ok("Gegenprobe rot: GitHub lehnt ab (kein Schreibrecht)", bilder(m, "online", leer2) == 1 and "STOPP: git push" in m.aus and fern(m) == vor, m)

    # SW05 einreihen, Klon noch auf dem alten main: der Abruf des Senders holt den Bild-Commit
    m = Mac(B)
    for f in (m.r / "warteschlange_pausiert").glob("*.json"):  # Stand nach SW 01: alle 14 gesperrt, SW 01 gesendet
        if not (m.s / "status/erledigt" / f.name).exists():
            shutil.copy(f, m.s / "status/pruefen" / f.name)
    for o in ("repo/warteschlange", "status/erledigt"):
        shutil.copy(W / "vorrat/sw01" / t.SW01, m.s / o / t.SW01)
    sh("git", "-C", str(m.remote), "update-ref", "refs/heads/main", BILDER)
    v = m.stand()
    ok("Prüfen ändert nichts", m.lauf("pruefen", "SW05", jetzt=ABEND) == 0 and "PRÜFUNG GRÜN: SW05" in m.aus and m.stand() == v, m)
    c = m.lauf(*E, jetzt=ABEND)
    ok("SW05 grün nach SW 01, genau 1 Beitrag Sa 11:00", c == 0 and f"TROCKENLAUF: 26.12. 11:00 {S5}" in m.aus and "genau 1 Beitrag" in m.aus and "EINBAU GRÜN: SW05" in m.aus and "neu gesperrt: 0" in m.aus, m)
    ausgabe = m.aus
    ok("Klon des Senders steht auf dem Bild-Commit", sh("git", "-C", str(m.r), "rev-parse", "HEAD").strip() == BILDER)
    n = m.stand()
    ok("zweiter Einbau ändert nichts", m.lauf(*E, jetzt=ABEND) == 0 and m.stand() == n, m)
    ok("Rückweg bytegleich, SW 01 bleibt verbucht", m.lauf("rueckweg", "SW05") == 0 and m.stand() == v, m)
    ok("letzter Moment 10:49 geht noch", m.lauf(*E, jetzt=FRUEH) == 0, m)
    for f in (m.r / "warteschlange_pausiert").glob("*.json"):
        shutil.copy(f, m.r / "warteschlange" / f.name)
    a = [m.senden(f"2026-12-26T{z}:00+01:00") for z in ("10:59", "11:00", "11:15", "18:30")] + [m.senden("2026-12-28T12:00:00+01:00")]
    ok("echter Sender: 10:59 nichts, 11:00 SW05, danach nichts, auch ig_15 nicht", ["VEROEFFENTLICHT" in x for x in a] == [False, True, False, False, False] and S5 + " 200" in a[1])
    ok("Beleg grün", m.lauf("beleg", "SW05") == 0 and "BELEG GRÜN" in m.aus, m)
    rot("Rückweg nach dem Versand", m, "rueckweg", "SW05", text="schon gesendet")
    rot("nach dem Versand noch einmal einbauen", m, *E, text="schon verbucht", jetzt=FRUEH)
    JA = ("einbauen", "JANUAR", "--freigabe", "7959689353")
    ok("Januar danach ohne PR 7: genau 02.01. und 09.01.", m.lauf(*JA, jetzt="2026-12-28T12:00:00+01:00") == 0 and "genau 2 Beitr" in m.aus and "4/4 (2027-01-02" in m.aus and "5/5 (2027-01-09" in m.aus, m)
    # SW05 ohne vorherigen Lauf von SW 01: die Altbeiträge werden trotzdem gesperrt
    m = Mac(B)
    ok("ohne SW-01-Lauf: sperrt die 7 offenen Altbeiträge selbst", m.lauf(*E, jetzt=ABEND) == 0 and "neu gesperrt: 7" in m.aus, m)
    # STOPP-Fälle
    m = Mac(B)
    rot("nach 10:50", m, *E, text="zu spät", jetzt="2026-12-26T10:51:00+01:00")
    shutil.copy(W / "vorrat/sw01" / t.SW01, m.r / "warteschlange" / t.SW01)
    rot("SW 01 liegt noch ungesendet in der Schlange", m, *E, text="unbekannte Datei in der Warteschlange: " + t.SW01, jetzt=ABEND)
    m = Mac(B)
    (m.r / "warteschlange" / S5).write_text(alt.stdout or "{}")
    rot("alte Fassung ohne Bildsummen liegt schon da", m, *E, text="anderem Inhalt", jetzt=ABEND)
    m = Mac(B)
    (m.s / "status/pruefen/2026-12-25_ig_sw05.json").write_text("{}")
    rot("ein anderer SW05-Lauf ist verbucht", m, *E, text="Dublette", jetzt=ABEND)
    if "--ausgabe" in sys.argv:
        print("\n----- Ausgabe SW05\n" + ausgabe)
    print("ERGEBNIS:", "ALLES GRÜN" if not t.fehler else f"{t.fehler} ROT")
    return bool(t.fehler)


if __name__ == "__main__":
    sys.exit(main())
