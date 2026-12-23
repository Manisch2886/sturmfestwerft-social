#!/usr/bin/env python3
"""Gegenproben zu sw_feed.sh (EIL-SW-FEED-RETTUNG): eigener HOME, lokaler Ordner statt Server, gestellte Uhr, launchctl nachgestellt. Kein Netz.
Aufruf im Repo: python3 -I scripts/mac/test_sw_feed.py [<bash>]     (<bash> z. B. eine selbst gebaute bash 3.2, wie am Mac)"""
import hashlib, os, plistlib, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from email.utils import parsedate_to_datetime
from pathlib import Path

W = Path(__file__).resolve().parents[2]
BASH = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else shutil.which("bash")
FRUEH = "2026-12-23T06:30:00"
# launchctl: „load“ startet den Befehl aus der Startdatei einmal, wie RunAtLoad; „list“ kennt nur geladene Dienste
LCTL = """#!PYTHON
import os, plistlib, subprocess, sys
m = os.environ["HOME"] + "/geladen"
if sys.argv[1] == "list": sys.exit(0 if os.path.exists(m) else 113)
if sys.argv[1] == "unload": os.path.exists(m) and not os.environ.get("KLEMMT") and os.remove(m); sys.exit(0)
a = plistlib.load(open(sys.argv[2], "rb"))["ProgramArguments"]
open(m, "w").close()
if not os.environ.get("STUMM"): subprocess.run(a, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
"""


class Fall:
    def __init__(self, livegang="f0fa55f"):
        self.t = Path(tempfile.mkdtemp())
        self.h, self.r, self.s = self.t / "home", self.t / "kopie", self.t / "server/live/pinterest"
        self.h.mkdir()
        subprocess.run(["git", "init", "-q", str(self.r)], check=True)
        for d in ("pinterest", "scripts"):
            shutil.copytree(W / d, self.r / d, ignore=shutil.ignore_patterns("__pycache__"))
        self.commit()
        (self.t / "bin").mkdir()
        p = self.t / "bin/launchctl"
        p.write_text(LCTL.replace("PYTHON", sys.executable + " -I", 1))
        p.chmod(0o755)
        (self.t / "bin/bash").symlink_to(BASH)
        if livegang:
            d = self.h / f"sturmfestwerft_pakete/{livegang}/sturmfestwerft_paket"
            d.mkdir(parents=True)
            (d / ".messung_gruen").write_text("MESSUNG GRÜN\n")

    def commit(self):
        g = ["git", "-C", str(self.r), "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false"]
        subprocess.run(g + ["add", "-A"], check=True)
        subprocess.run(g + ["commit", "-qm", "x", "--allow-empty"], check=True)

    def lauf(self, modus, zeit=FRUEH, **env):
        # Umgebung so karg wie unter launchd: kein LANG, kurzer PATH
        e = {"HOME": str(self.h), "PATH": f"{self.t}/bin:{Path(sys.executable).parent}:/usr/bin:/bin", "FEED_TESTDIR": str(self.t / "server"), "FEED_JETZT": zeit + "+01:00", "SW_WARTEN": "2", **env}
        r = subprocess.run([BASH, str(self.r / "scripts/mac/sw_feed.sh"), modus], capture_output=True, text=True, env=e)
        self.aus = r.stdout + r.stderr
        return r.returncode

    def pins(self):
        p = self.s / "pins.xml"
        return re.findall(r"<guid[^>]*>sw-pin-2026-([^<]+)<", p.read_text()) if p.is_file() else []

    def bilder(self):
        return sorted(x.name[7:17] for x in (self.s / "bilder").glob("*")) if (self.s / "bilder").is_dir() else []

    def dienstlauf(self, zeit):
        a = plistlib.load(open(self.h / "Library/LaunchAgents/de.sturmfestwerft.feedupload.plist", "rb"))["ProgramArguments"]
        e = {"HOME": str(self.h), "PATH": f"{self.t}/bin:{Path(sys.executable).parent}:/usr/bin:/bin", "FEED_TESTDIR": str(self.t / "server"), "FEED_JETZT": zeit + "+01:00"}
        r = subprocess.run([BASH] + a[1:], capture_output=True, text=True, env=e)
        self.aus = r.stdout + r.stderr
        return r.returncode


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def zukunft(filter_datei=W / "scripts/feed/feed_filter.py"):
    """Datumsangaben im Live-Feed, die in der Zukunft liegen, und lastBuildDate: beim Feed des Aufsatzfinders, der ankommt, gibt es beides nicht."""
    funde, laeufe = [], 0
    with tempfile.TemporaryDirectory() as d:
        for tag in range(23, 32):
            for uhr in ("00:00:00", "06:30:00", "12:29:59", "12:30:00", "23:59:59"):
                j = datetime.fromisoformat(f"2026-12-{tag}T{uhr}+01:00")
                subprocess.run([sys.executable, "-I", str(filter_datei), str(W / "pinterest/pins.xml"), d + "/x", d + "/b", "24", j.isoformat()], check=True, capture_output=True)
                x = Path(d + "/x").read_text(encoding="utf-8")
                laeufe += 1
                funde += [f"{j}: {z}" for z in re.findall(r"<pubDate>([^<]+)<", x) if parsedate_to_datetime(z) > j]
                funde += [f"{j}: lastBuildDate"] * ("<lastBuildDate>" in x)
    return funde, laeufe


def rettung():
    f, e = Fall(), []
    funde, n = zukunft()
    e.append((f"kein Datum aus der Zukunft im Feed ({n} Zeitpunkte 23. bis 31.12.)", not funde and n == 45, "\n".join(funde)))
    alt = f.t / "ohne_datum.py"
    alt.write_text((W / "scripts/feed/feed_filter.py").read_text(encoding="utf-8").replace('>= "2026-12-23"', '>= "2099"'), encoding="utf-8")
    e.append(("Gegenprobe: alte Datumsregel wird rot", len(zukunft(alt)[0]) > 45, ""))
    e.append(("probe ändert nichts", f.lauf("probe") == 0 and not f.s.exists(), f.aus))
    c = f.lauf("live")
    e.append(("23.12. 06:30 nach 404: nur Pin 23, keine abgelaufenen", c == 0 and f.pins() == ["12-23-01"] and f.bilder() == ["2026-12-23"], f.aus))
    e.append(("Feed hat den festen Sollwert 8016ef71", sha(f.s / "pins.xml").startswith("8016ef71"), f.aus))
    e.append(("ohne <freigabe> im Live-Feed", "<freigabe>" not in (f.s / "pins.xml").read_text(), ""))
    e.append(("zweiter Lauf: unverändert", f.lauf("live") == 0 and "unverändert live" in f.aus, f.aus))
    f = Fall("6c11016")
    e.append(("auch nach 6c11016, 13:00: Pins 23 und 24", f.lauf("live", "2026-12-23T13:00:00") == 0 and f.pins() == ["12-23-01", "12-24-01"], f.aus))
    s = f.h / "sturmfestwerft_social/status/feed.lock"
    s.mkdir()
    os.utime(s, (1, 1))
    e.append(("alte Sperre blockiert live nicht", f.lauf("live", "2026-12-23T13:00:00") == 0 and "alte Sperre gelöst" in f.aus, f.aus))
    e.append(("02.01.: nichts fällig, kein falsches Grün", f.lauf("live", "2027-01-02T13:00:00") == 0 and "FEED GRÜN" not in f.aus and "nichts hochgeladen" in f.aus, f.aus))
    f = Fall(None)
    e.append(("ohne Livegang nur mit LIVEGANG=keiner", f.lauf("live", LIVEGANG="keiner") == 0 and f.pins() == ["12-23-01"], f.aus))
    return e


def dienst():
    f, e = Fall(), []
    c = f.lauf("an")
    e.append(("Dienst an: erster Lauf grün, Pin 23 live", c == 0 and "DIENST GRÜN" in f.aus and f.pins() == ["12-23-01"], f.aus))
    kopf = subprocess.run(["git", "-C", str(f.r), "rev-parse", "HEAD"], capture_output=True, text=True).stdout
    e.append(("Dienst hängt am festen Commit", (f.h / "sturmfestwerft_social/repo_feed/.git").exists() and subprocess.run(["git", "-C", str(f.h / "sturmfestwerft_social/repo_feed"), "rev-parse", "HEAD"], capture_output=True, text=True).stdout == kopf, ""))
    e.append(("Dienst holt nichts von GitHub", "FEED_NOPULL=1 " in (f.h / "Library/LaunchAgents/de.sturmfestwerft.feedupload.plist").read_text(), ""))
    soll = {23: "12-23-01", 24: "12-24-01", 25: "12-25-01", 26: "12-26-01", 27: "12-27-02", 28: "12-28-01", 29: "12-29-01", 30: "12-30-01", 31: "12-31-02"}
    for d in range(23, 32):
        c = f.dienstlauf(f"2026-12-{d}T12:45:00")
        n = [soll[x] for x in (d, d + 1) if x in soll]
        e.append((f"Dienst {d}.12. 12:45: {', '.join(n)}", c == 0 and f.pins() == n, f.aus))
    e.append(("Dienst 01.01.: nichts fällig, Exit 0", f.dienstlauf("2027-01-01T12:45:00") == 0 and "nichts fällig" in f.aus, f.aus))
    shutil.rmtree(f.s)
    e.append(("Livegang wirft den Feed weg: nächster Dienstlauf legt ihn neu", f.dienstlauf("2026-12-28T18:00:00") == 0 and f.pins() == ["12-28-01", "12-29-01"], f.aus))
    s = f.h / "sturmfestwerft_social/status/feed.lock"
    s.mkdir()
    shutil.rmtree(f.s)
    e.append(("frische Sperre: Lauf wartet", f.dienstlauf("2026-12-28T18:00:00") == 0 and not f.pins(), f.aus))
    os.utime(s, (1, 1))
    e.append(("alte Sperre wird gelöst", f.dienstlauf("2026-12-28T18:00:00") == 0 and f.pins() == ["12-28-01", "12-29-01"], f.aus))
    b = f.h / "sturmfestwerft_social/repo_feed/pinterest/ITEMHASH.tsv"
    t = b.read_text()
    b.write_text(t.splitlines()[0] + "\n")
    st = f.h / "sturmfestwerft_social/status/feed_status.txt"
    e.append(("alle Pins weichen ab: Status wird ROT", f.dienstlauf("2026-12-28T18:00:00") == 1 and st.read_text().startswith("ROT"), f.aus))
    b.write_text(t)
    e.append(("Dienst noch einmal an: Stand wird ersetzt, alter bleibt liegen", f.lauf("an", "2026-12-28T18:00:00") == 0 and len(list((f.h / "sturmfestwerft_social").glob("repo_feed.alt-*"))) == 1, f.aus))
    e.append(("Dienst aus: Feed bleibt", f.lauf("aus") == 0 and not (f.h / "geladen").exists() and f.pins() == ["12-28-01", "12-29-01"], f.aus))
    return e


def rot(name, text, modus="live", zeit=FRUEH, vor=None, livegang="f0fa55f", exit_=None, **env):
    f = Fall(livegang)
    if vor:
        vor(f)
    vorher = f.pins()
    c = f.lauf(modus, zeit, **env)
    return [("Gegenprobe rot: " + name, (c != 0 if exit_ is None else c == exit_) and text in f.aus and f.pins() == vorher, f.aus)]


def ersetze(datei, alt, neu):
    def tu(f):
        p = f.r / datei
        t = p.read_text(encoding="utf-8")
        assert alt in t, alt
        p.write_text(t.replace(alt, neu, 1), encoding="utf-8")
        f.commit()
    return tu


def alt_in_quelle(f):
    """Rückfall auf die alte Fassung -01 vom 27.12.: eine Kennung ohne Zeile in ITEMHASH.tsv."""
    ersetze("pinterest/pins.xml", "sw-pin-2026-12-27-02", "sw-pin-2026-12-27-01")(f)


def fremd(f):
    f.s.mkdir(parents=True)
    (f.s / "pins.xml").write_text('<guid isPermaLink="false">sw-pin-2026-12-27-01</guid>')


def bild(f):
    with open(f.r / "pinterest/bilder/SW_pin_2026-12-23_konserve.png", "ab") as x:
        x.write(b"x")


def posting(f):
    (f.h / "sturmfestwerft_social").mkdir()
    (f.h / "sturmfestwerft_social/repo").symlink_to(f.r)


def verspaetet():
    """Ohne die Datumsregel im Filter kämen die abgelaufenen Pins 21 und 22 mit: der feste Sollwert hält das auf."""
    return rot("abgelaufene Pins im Feed", "passt nicht zum berechneten", vor=ersetze("scripts/feed/feed_filter.py", "tag + timedelta(days=bleibt) < heute or ", ""))


FAELLE = [
    rettung, dienst, verspaetet,
    lambda: rot("kein gemessener Livegang", "kein gemessener Livegang", livegang=None),
    lambda: rot("Dienst ohne Livegang", "kein gemessener Livegang", "an", livegang=None),
    lambda: rot("alte Fassung -01 am 26.12.", "STOPP", zeit="2026-12-26T13:00:00", vor=alt_in_quelle),
    lambda: rot("alte Fassung -01 schon live", "Abweichung im Bestand", zeit="2026-12-26T13:00:00", vor=fremd),
    lambda: rot("Bild geändert", "STOPP", vor=bild),
    lambda: rot("Freigabe geändert", "STOPP", vor=ersetze("pinterest/pins.xml", "12-23-01</guid>\n<freigabe>7895659130", "12-23-01</guid>\n<freigabe>7895659131")),
    lambda: rot("Freigabe fehlt", "STOPP", vor=ersetze("pinterest/pins.xml", "12-23-01</guid>\n<freigabe>7895659130</freigabe>\n", "12-23-01</guid>\n")),
    lambda: rot("Dienst ohne fälligen Pin", "kein Pin fällig", "an", zeit="2027-01-02T13:00:00"),
    lambda: rot("Januar-Pin ohne Freigabe", "FREIGABE", zeit="2027-01-10T13:00:00"),
    lambda: rot("im Ordner des Senders", "nicht im Ordner des Senders", vor=posting),
    lambda: rot("Dienst liefert nichts", "DIENST UNGEKLÄRT", "an", exit_=3, STUMM="1"),
    lambda: rot("alter Dienst klemmt", "nicht ausschalten", "an", vor=lambda f: (f.h / "geladen").touch(), KLEMMT="1"),
    lambda: rot("falscher Aufruf", "Aufruf:", "hoch", exit_=2),
]
if __name__ == "__main__":
    with ThreadPoolExecutor(4) as p:
        alle = [x for r in p.map(lambda f: f(), FAELLE) for x in r]
    for n, gut, aus in alle:
        print(("GRÜN " if gut else "ROT  ") + n + ("" if gut else "\n     " + aus.replace("\n", "\n     ")))
    schlecht = sum(not g for _, g, _ in alle)
    print("ERGEBNIS:", f"ALLES GRÜN ({len(alle)})" if not schlecht else f"{schlecht} ROT")
    sys.exit(bool(schlecht))
