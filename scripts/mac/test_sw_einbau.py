#!/usr/bin/env python3
"""Gegenproben zu sw_einbau.py an einer Mac-Attrappe (eigener HOME, launchctl-Ersatz, lokaler Git-Server, lokale Bilder).
Aufruf im Repo: python3 -I scripts/mac/test_sw_einbau.py   (kein Netz, kein Konto, sendet nichts)"""
import functools, hashlib, http.server, json, os, plistlib, shutil, subprocess, sys, tempfile, threading
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[2]
JETZT = "2026-12-22T19:00:00+01:00"
SW01 = "2026-12-23_1830_ig_sw01.json"
J = ["2027-01-02_1100_ig_sw_0201.json", "2027-01-09_1100_ig_sw_0901.json"]
TREIBER = """import sys, pathlib, runpy, importlib.util
sys.dont_write_bytecode = True
s = importlib.util.spec_from_file_location("e", {tool!r}); e = importlib.util.module_from_spec(s); s.loader.exec_module(e)
echt = e.lade_sender
def lade(p):
    m = echt(p); m.BASIS = {basis!r}; return m
e.lade_sender = lade
{extra}
sys.argv = ["sw_einbau.py"] + {args!r}
sys.exit(e.main())
"""


def sh(*a, **k):
    return subprocess.run(a, check=True, capture_output=True, text=True, **k).stdout


class Mac:
    """Ausgangslage wie am Mac belegt: Klon auf main, 14 Altbeiträge verschoben, ig_02–05 gesendet, ig_06–08 geparkt."""

    def __init__(self, basis, exit_status=0, remote=None):
        self.t = Path(tempfile.mkdtemp())
        self.h = self.t / "home"
        self.s = self.h / "sturmfestwerft_social"
        self.basis = basis
        b = self.t / "bin"
        b.mkdir()
        self.lc(exit_status)
        self.remote = self.t / "remote.git"
        sh("git", "clone", "-q", "--bare", str(WURZEL), str(self.remote))
        sh("git", "-C", str(self.remote), "update-ref", "refs/heads/main", MAIN)
        self.s.mkdir(parents=True)
        self.r = self.s / "repo"
        sh("git", "clone", "-q", "-b", "main", str(self.remote), str(self.r))
        (self.r / "warteschlange_pausiert").mkdir()
        for f in (self.r / "warteschlange").glob("*.json"):
            f.rename(self.r / "warteschlange_pausiert" / f.name)
        for d, nn in (("erledigt", range(2, 6)), ("pruefen", range(6, 9))):
            (self.s / "status" / d).mkdir(parents=True)
            for i in nn:
                f = next((self.r / "warteschlange_pausiert").glob(f"*_ig_{i:02d}.json"))
                shutil.copy(f, self.s / "status" / d / f.name)
        self.plist(f'cd "$HOME/sturmfestwerft_social" && {sys.executable} repo/scripts/social_post.py'.replace("repo/", '$HOME/sturmfestwerft_social/repo/'))

    def lc(self, status, geladen=("de.sturmfestwerft.socialpost",)):
        p = self.t / "bin" / "launchctl"
        p.write_text("#!/bin/sh\ncase \"$2\" in " + "|".join(geladen) + f") echo '\"LastExitStatus\" = {status};';; *) exit 113;; esac\n")
        p.chmod(0o755)

    def plist(self, befehl, name="de.sturmfestwerft.socialpost", takt=900):
        d = self.h / "Library" / "LaunchAgents"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{name}.plist").write_bytes(plistlib.dumps({"Label": name, "ProgramArguments": ["/bin/bash", "-c", befehl], "StartInterval": takt}))

    def lauf(self, *args, extra="", jetzt=JETZT):
        f = self.t / "treiber.py"
        f.write_text(TREIBER.format(tool=str(WURZEL / "scripts/mac/sw_einbau.py"), basis=self.basis, args=[*args, "--jetzt", jetzt], extra=extra))
        r = subprocess.run([sys.executable, "-I", str(f)], capture_output=True, text=True,
                           env={**os.environ, "HOME": str(self.h), "PATH": f"{self.t}/bin:{os.environ['PATH']}"})
        self.aus = r.stdout + r.stderr
        return r.returncode

    def stand(self):
        """Fingerabdruck von Warteschlange, Status und Abrufweg."""
        d = {str(p.relative_to(self.s)): hashlib.sha256(p.read_bytes()).hexdigest() for o in (self.r / "warteschlange", self.r / "warteschlange_pausiert", self.s / "status") for p in o.rglob("*") if p.is_file()}
        d["remote"] = sh("git", "-C", str(self.r), "config", "branch.main.remote").strip()
        return d

    def schlange(self):
        return sorted(p.name for p in (self.r / "warteschlange").glob("*.json"))

    def senden(self, jetzt):
        """Den echten Sender mit gestellter Uhr laufen lassen: echter git pull, echte Bildprüfung, nur Meta ersetzt."""
        c = f"""import sys, importlib.util
sys.dont_write_bytecode = True
s = importlib.util.spec_from_file_location("m", {str(self.r / 'scripts/social_post.py')!r}); m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
from datetime import datetime
class U(datetime):
    @classmethod
    def now(cls, tz=None): return datetime.fromisoformat({jetzt!r}).astimezone(tz)
m.datetime, m.BASIS = U, {self.basis!r}
m.env = lambda: ("x", "x")
def call(me, url, p):
    if me == "GET": return 200, {{"username": "sturmfestwerft", "status_code": "FINISHED"}}
    if url.endswith("media_publish"): print("VEROEFFENTLICHT")
    return 200, {{"id": "1"}}
m.call = call
m.main()"""
        r = subprocess.run([sys.executable, "-I", "-c", c], capture_output=True, text=True, env={**os.environ, "HOME": str(self.h)})
        return r.stdout + r.stderr


MAIN = "3bfb0e0"
fehler = 0


def ok(name, bed, m=None):
    global fehler
    fehler += not bed
    print(("GRÜN " if bed else "ROT  ") + name)
    if not bed and m:
        print("     " + m.aus.replace("\n", "\n     "))


def rot(name, m, *args, text, code=1, **k):
    """Der Fall muss scheitern, mit dem richtigen Grund, und nichts verändern."""
    v = m.stand()
    c = m.lauf(*args, **k)
    ok("Gegenprobe rot: " + name, c == code and text in m.aus and m.stand() == v, m)


class Still(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def server(ordner):
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Still, directory=str(ordner)))
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{s.server_port}/"


def main():
    B = server(WURZEL)
    E = ("einbauen", "SW01")
    m = Mac(B)
    v = m.stand()
    ok("Prüfen ändert nichts", m.lauf("pruefen", "SW01") == 0 and "PRÜFUNG GRÜN" in m.aus and m.stand() == v, m)
    c = m.lauf(*E)
    ok("Einbau SW 01 grün, nur SW 01 in der Schlange", c == 0 and "EINBAU GRÜN" in m.aus and m.schlange() == [SW01], m)
    ok("Trockenlauf zeigt genau SW 01 um 18:30", "TROCKENLAUF: 23.12. 18:30 " + SW01 in m.aus and "genau 1 Beitrag" in m.aus and "rot wie erwartet, der Sender nähme 2026-12-1" in m.aus, m)
    ok("alle 14 Altbeiträge verbucht, keiner gelöscht", len(list((m.s / "status").rglob("2026-12-*_ig_[01]*.json"))) == 14 and len(list((m.r / "warteschlange_pausiert").iterdir())) == 14)
    beispiel = m.aus
    n = m.stand()
    ok("zweiter Einbau ändert nichts", m.lauf(*E) == 0 and m.stand() == n, m)
    ok("Rückweg stellt den Ausgang bytegleich her", m.lauf("rueckweg", "SW01") == 0 and m.stand() == v, m)
    ok("zweiter Rückweg tut nichts", m.lauf("rueckweg", "SW01") == 0 and "nichts zu tun" in m.aus)
    # Der echte Sender, auch wenn die Altbeiträge zurückkommen
    m.lauf(*E)
    for f in (m.r / "warteschlange_pausiert").glob("*.json"):
        shutil.copy(f, m.r / "warteschlange" / f.name)
    a = [m.senden(f"2026-12-23T{z}:00+01:00") for z in ("18:29", "18:30", "18:45", "19:00")] + [m.senden("2026-12-27T12:00:00+01:00")]
    ok("echter Sender mit zurückgeholten Altbeiträgen: 18:29 nichts, 18:30 SW 01, danach nichts", ["VEROEFFENTLICHT" in x for x in a] == [False, True, False, False, False] and SW01 in a[1])
    ok("Beleg nach dem Versand grün", m.lauf("beleg", "SW01") == 0 and "BELEG GRÜN" in m.aus, m)
    rot("Rückweg nach dem Versand", m, "rueckweg", "SW01", text="schon gesendet")
    rot("nach dem Versand noch einmal einbauen", m, *E, text="schon verbucht")
    m = Mac(B)
    x = m.r / "warteschlange"
    for f in (m.r / "warteschlange_pausiert").glob("*.json"):
        shutil.copy(f, x / f.name)
    shutil.copy(WURZEL / "vorrat/sw01" / SW01, x / SW01)
    ok("Gegenprobe rot: ohne Schutz sendet der echte Sender am 23.12. einen Altbeitrag", "ig_09.json 200" in m.senden("2026-12-23T18:30:00+01:00"))
    # Abruf
    m = Mac(B)
    v = m.stand()
    sh("git", "-C", str(m.r), "remote", "set-url", "origin", str(m.t / "weg.git"))
    rot("git pull des Senders scheitert", m, *E, text="PULL=lokal")
    ok("ohne Netzabruf sendet der echte Sender nichts", "VEROEFFENTLICHT" not in m.senden("2026-12-23T18:30:00+01:00"))
    c = m.lauf(*E, "--pull", "lokal")
    ok("PULL=lokal: Einbau grün trotz totem Abruf", c == 0 and m.stand()["remote"] == ".", m)
    ok("PULL=lokal: der echte Sender sendet SW 01", SW01 + " 200" in m.senden("2026-12-23T18:30:00+01:00"))
    ok("PULL=lokal: Beleg stellt den Abruf zurück", m.lauf("beleg", "SW01") == 0 and m.stand()["remote"] == "origin", m)
    m = Mac(B)
    v = m.stand()
    m.lauf(*E, "--pull", "lokal")
    ok("PULL=lokal: Rückweg bytegleich", m.lauf("rueckweg", "SW01") == 0 and m.stand() == v, m)
    m = Mac(B)
    m.lauf(*E, "--pull", "lokal")
    shutil.copy(m.r / "warteschlange" / SW01, m.s / "status/pruefen" / SW01)
    ok("PULL=lokal und UNKLAR: Beleg bleibt offen, stellt den Abruf aber zurück", m.lauf("beleg", "SW01") == 1 and "UNKLAR" in m.aus and m.stand()["remote"] == "origin", m)
    m = Mac(B)
    for f in (m.r / "warteschlange_pausiert").glob("*.json"):
        shutil.copy(f, m.r / "warteschlange" / f.name)
    m.lauf(*E)
    ok("Altbeiträge in der Schlange: Rückweg behält die Sperren", m.lauf("rueckweg", "SW01") == 0 and "Sperre bleibt" in m.aus and "0 eigene Sperren gelöst" in m.aus and SW01 not in m.schlange(), m)
    ok("danach sendet der echte Sender keinen Altbeitrag", "VEROEFFENTLICHT" not in m.senden("2026-12-27T12:00:00+01:00"))
    # STOPP-Fälle
    m = Mac(B)
    rot("nach 18:20", m, *E, text="zu spät", jetzt="2026-12-23T18:21:00+01:00")
    (m.r / "warteschlange/2026-12-21_ig_sw01.json").write_text('{"termin":"2026-12-21T18:30:00+01:00"}')
    rot("unbekannte Datei in der Schlange", m, *E, text="unbekannte Datei")
    m = Mac(B)
    (m.r / "warteschlange" / SW01).write_text('{"termin":"2026-12-23T18:30:00+01:00"}')
    rot("SW 01 liegt mit anderem Inhalt da", m, *E, text="anderem Inhalt")
    m = Mac(B)
    (m.s / "status/pruefen/2026-12-21_1830_ig_sw01.json").write_text("{}")
    rot("ein anderer SW-01-Lauf ist verbucht", m, *E, text="Dublette")
    m = Mac(B)
    with open(m.r / "scripts/social_post.py", "a") as f:
        f.write("\n")
    rot("anderer Sender", m, *E, text="nicht die geprüfte Fassung")
    m = Mac(B)
    m.plist("python3 /tmp/social_post.py")
    rot("LaunchAgent startet ein anderes Skript", m, *E, text="STOPP")
    m = Mac(B)
    m.lc(0, ("nichts",))
    rot("Sender nicht geladen", m, *E, text="nicht geladen")
    m = Mac(B)
    m.lc(0, ("de.sturmfestwerft.socialpost", "de.sturmfestwerft.feedupload"))
    m.plist('cd "$HOME/sturmfestwerft_social/repo" && bash scripts/feed/feed_hochladen.sh live', "de.sturmfestwerft.feedupload")
    rot("alter Feed-Dienst arbeitet im Ordner des Senders", m, *E, text="holt pausierte Beiträge zurück")
    leer = Path(tempfile.mkdtemp())
    m = Mac(server(leer))
    rot("Bilder nicht online", m, *E, text="HTTP 404")
    shutil.copytree(WURZEL / "ig45", leer / "ig45")
    with open(leer / "ig45/sw01/SW01_licht_3.jpg", "ab") as f:
        f.write(b"x")
    rot("ein Bild online verändert", m, *E, text="weicht ab")
    m = Mac(B)
    rot("Fehler mitten im Einbau rollt alles zurück", m, *E, text="ZURÜCKGEROLLT", code=2,
        extra="_a = e.auswahl; z = []\ndef k(*a):\n    z.append(1)\n    if len(z) > 1: raise e.Stopp('Probe')\n    return _a(*a)\ne.auswahl = k")
    rot("Sperre ausgebaut", m, *E, text="der Sender nähme", extra="_t = e.trockenlauf\ne.trockenlauf = lambda p, d, v, z: _t(p, d, {n for n in v if '_ig_1' not in n}, z)")
    m = Mac(B)
    for f in sorted((m.r / "warteschlange_pausiert").glob("*.json"))[:11]:
        shutil.copy(f, m.s / "status/pruefen" / f.name)
    ok("nur noch ig_13 bis ig_15 ungesperrt: kein falscher STOPP", m.lauf(*E) == 0 and "neu gesperrt: 3" in m.aus, m)
    m = Mac(B)
    m.plist('cd "$HOME/sturmfestwerft_social/repo" && /usr/bin/env python3 scripts/social_post.py')
    ok("LaunchAgent mit cd und relativem Pfad wird erkannt", m.lauf(*E) == 0, m)
    m = Mac(B)
    for o in ("repo/warteschlange", "status/erledigt"):
        (m.s / o / "2026-12-22_1200_ig_sw05.json").write_text('{"termin":"2026-12-22T12:00:00+01:00"}')
    ok("schon gesendete fremde Datei stört nicht und wird nicht gesendet", m.lauf(*E) == 0 and "genau 1 Beitrag" in m.aus, m)
    m = Mac(B, exit_status=256)
    ok("letzter Senderlauf fehlerhaft: eingebaut, Exit 3 mit Hinweis", m.lauf(*E) == 3 and "EINGEBAUT, ABER" in m.aus, m)
    # Januar
    JA = ("einbauen", "JANUAR", "--freigabe", "7999999999")
    m = Mac(B)
    for i, w in (("7958508732", "der Antrag selbst"), ("7895659130", "die Dezember-Freigabe")):
        rot(f"Januar mit falscher ID ({w})", m, "einbauen", "JANUAR", "--freigabe", i, text="Freigabe-ID")
    rot("Januar ohne Freigabe-ID", m, "einbauen", "JANUAR", text="Freigabe-ID")
    m.lauf(*E)
    m.senden("2026-12-23T18:30:00+01:00")
    v = m.stand()
    c = m.lauf(*JA, jetzt="2026-12-28T12:00:00+01:00")
    ok("Januar: Einbau grün, genau 02.01. und 09.01. um 11:00", c == 0 and all(f"TROCKENLAUF: {d} 11:00 {n}" in m.aus for d, n in zip(("02.01.", "09.01."), J)) and "genau 2 Beitr" in m.aus, m)
    januar = m.aus
    ok("Januar: Rückweg lässt SW 01 und Sperren stehen", m.lauf("rueckweg", "JANUAR") == 0 and m.stand() == v, m)
    m.lauf(*JA, jetzt="2026-12-28T12:00:00+01:00")
    a = [m.senden(z + ":00+01:00") for z in ("2027-01-02T10:59", "2027-01-02T11:00", "2027-01-02T11:15", "2027-01-09T11:00", "2027-01-09T11:15")]
    ok("Januar: echter Sender sendet beide je einmal", [("VEROEFFENTLICHT" in x) for x in a] == [False, True, False, True, False])
    m = Mac(B)
    m.lauf(*E)
    ok("Januar vor dem Versand von SW 01 möglich, SW 01 bleibt am 23.12.", m.lauf(*JA) == 0 and "TROCKENLAUF: 23.12. 18:30 " + SW01 in m.aus and "genau 3 Beitr" in m.aus, m)
    if "--ausgabe" in sys.argv:
        print("\n----- Ausgabe SW01\n" + beispiel + "\n----- Ausgabe JANUAR\n" + januar)
    print("ERGEBNIS:", "ALLES GRÜN" if not fehler else f"{fehler} ROT")
    return bool(fehler)


if __name__ == "__main__":
    sys.exit(main())
