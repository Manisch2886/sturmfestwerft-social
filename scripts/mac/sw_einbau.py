#!/usr/bin/env python3
"""SturmfestWerft: Instagram-Beiträge am Mac einreihen, mit Auswahlschutz und Rückweg (EIL-SW-01-MACBLOCK, EIL-SW-IG-SW05-UND-PINS, EIL-SW-SOCIAL-REGELBETRIEB).

  sw_einbau.py pruefen  PAKET   nur prüfen, ändert nichts
  sw_einbau.py einbauen PAKET   prüfen, Altbeiträge sperren, Jobdatei(en) einlegen, nachprüfen
  sw_einbau.py rueckweg PAKET   nur die eigenen Änderungen zurücknehmen
  sw_einbau.py beleg    PAKET   nach dem Termin: was der Sender verbucht hat
PAKET: SW01, SW05, JANUAR, IG2512, IG2812, IG0101, IG0801, IG1101. Jedes für sich, Reihenfolge egal.
Optionen: --pull netz|lokal (Standard netz), --freigabe ID (Pflicht bei JANUAR), --erlaubt DATEI (weitere bekannte
Jobdatei, mehrfach), --jetzt ISO und --ohne-netz (nur Tests; --ohne-netz ist beim Einbauen verboten).

Der Trockenlauf bildet die Auswahl nicht nach: Er lädt das social_post.py, das der LaunchAgent wirklich startet, und ruft
dessen main() mit gestellter Uhr in einem Wegwerf-Ordner auf. Senden, Konto und Zugang sind dabei ersetzt. Der Zugang wird
nie gelesen. Exit: 0 grün, 1 STOPP (nichts geändert), 2 zurückgerollt, 3 eingebaut, aber Sender braucht Aufmerksamkeit."""
import argparse, contextlib, hashlib, importlib.util, io, json, os, plistlib, re, shutil, subprocess, sys, tempfile, time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.dont_write_bytecode = True
BER = ZoneInfo("Europe/Berlin")
HOME = Path.home() / "sturmfestwerft_social"
REPO, STATUS = HOME / "repo", HOME / "status"
QUEUE = REPO / "warteschlange"
AGENTEN = Path.home() / "Library" / "LaunchAgents"
SENDER, FEED = "de.sturmfestwerft.socialpost", "de.sturmfestwerft.feedupload"
SENDER_SHA = "06308e7b54931f3a231ec73700548a9ae6cf47ab55c36e79326b6f3c51e12c7c"  # scripts/social_post.py auf main 3bfb0e0
QUELLE = Path(__file__).resolve().parents[2] / "vorrat"
SW01 = "2026-12-23_1830_ig_sw01.json"
PAKETE = {
    "SW01": {"sw01/" + SW01: "982aeaab569ec8bf14dc526f02fd1775b46e77e04e1a30824d684a66dd0cffea"},
    "SW05": {"sw05/2026-12-26_1100_ig_sw05.json": "7ababf57b74dda4afc1d079478dbd6b3d908053ca4249e1e19baf8296b3d5b85"},
    "JANUAR": {"w22-50-51/2027-01-02_1100_ig_sw_0201.json": "89a03df8be48781c84c9d356a9bd6df72b7ec59eb15fd294506400e29b13f9a6",
               "w22-50-51/2027-01-09_1100_ig_sw_0901.json": "856f2d41075c523f25cb1efae102d1eac25b1a0c1fa66e58448d022a96def26e"},
    "IG2512": {"regel/2026-12-25_1830_ig_sw_k2512.json": "f9bba6a239852ee5ffd6c3d67b22f88e00137238fa17dd9c4a568b409ff8d437"},
    "IG2812": {"regel/2026-12-28_1830_ig_sw_k2812.json": "0b3a729583b19464484cac35bd1afd2d6d827cb085fbe98cf7d5427612b59cec"},
    "IG0101": {"regel/2027-01-01_1830_ig_sw_k0101.json": "61b8b6c1e950783f2f1151f345f7d824d95ae9de96120c29d76c577fbedbe7f7"},
    "IG0801": {"regel/2027-01-08_1830_ig_sw_k0801.json": "83173888d548b42874b9d66f4e110e3b6f57299fb8265eb5af914f8ebeed4dad"},
    "IG1101": {"regel/2027-01-11_1830_ig_sw_k1101.json": "b77f35ca13cafda55deabb0f87762a793d9498605f99dc188d6cca68388c0593"},
}
ANTRAG = 7958508732  # Kommentar, mit dem die Stufe 2 beantragt wurde: eine Freigabe kommt danach und hat eine höhere Nummer
ROT_ZEIT = datetime(2026, 12, 23, 18, 30, tzinfo=BER)  # zu dieser Zeit ist ohne Sperre sicher ein Altbeitrag fällig
ALT = re.compile(r"2026-12-(1[3-9]|2[0-6])_ig_(0[2-9]|1[0-5])\.json")


class Stopp(Exception):
    pass


def sha(b):
    return hashlib.sha256(b).hexdigest()


def git(*a, frist=60):
    return subprocess.run(["git", "-C", str(REPO), *a], capture_output=True, text=True, timeout=frist, stdin=subprocess.DEVNULL)


def namen(ordner):
    return {p.name for p in ordner.glob("*.json")} if ordner.is_dir() else set()


def berlin(t):
    return t.astimezone(BER).strftime("%d.%m. %H:%M")


# ---------- Trockenlauf mit dem echten Sender ----------
def lade_sender(pfad):
    spec = importlib.util.spec_from_file_location("sender_echt", pfad)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def trockenlauf(pfad, dateien, verbucht, von):
    """dateien {name: bytes} = Warteschlange, verbucht = Namen in status/. Gibt [(Zeit, Name)] in Sendereihenfolge zurück."""
    termine = {datetime.fromisoformat(json.loads(b)["termin"]) for b in dateien.values()}
    zeiten = sorted({von} | {t + d for t in termine for d in (timedelta(minutes=-1), timedelta(0), timedelta(minutes=15))})
    zeiten = [z for z in zeiten if z >= von]
    folge = []
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        (t / "q").mkdir()
        for d in ("erledigt", "pruefen"):
            (t / "s" / d).mkdir(parents=True)
        for n, b in dateien.items():
            (t / "q" / n).write_bytes(b)
        for n in verbucht:
            (t / "s" / "erledigt" / n).write_text("{}")
        m = lade_sender(pfad)
        uhr, treffer = [von], []

        class Uhr(datetime):
            @classmethod
            def now(cls, tz=None):
                return uhr[0].astimezone(tz)

        def verboten(*a, **k):
            raise Stopp("Trockenlauf wollte ins Netz")
        m.datetime, m.QUEUE, m.STATUS, m.REPO = Uhr, t / "q", t / "s", t / "kein_klon"
        m.env = lambda: ("trocken", "trocken")
        m.call = lambda *a, **k: (200, {"username": m.ERWARTET})
        m.container = m.warte = verboten
        m.posten = lambda job, *a: (treffer.append(job), (200, {"id": "trocken"}))[1]
        for z in zeiten:
            uhr[0] = z
            while True:
                vorher, n = namen(t / "s" / "erledigt"), len(treffer)
                with contextlib.redirect_stdout(io.StringIO()):
                    m.main()
                neu = namen(t / "s" / "erledigt") - vorher
                if len(treffer) == n:
                    break
                if len(neu) != 1:
                    raise Stopp("Trockenlauf: Sender hat nicht genau eine Datei verbucht")
                folge.append((z, neu.pop()))
    return folge


# ---------- Prüfungen ----------
def pruefe_agent():
    p = AGENTEN / f"{SENDER}.plist"
    if not p.is_file():
        raise Stopp(f"{p} fehlt")
    pl = plistlib.loads(p.read_bytes())
    text = " ".join(pl.get("ProgramArguments") or [pl.get("Program", "")]).replace("${HOME}", str(Path.home())).replace("$HOME", str(Path.home())).replace("~/", str(Path.home()) + "/")
    m = re.search(r"([^\s'\";]*social_post\.py)", text)
    cd = re.search(r"(?:^|[\s;&'\"])cd\s+[\"']?([^\s'\";&]+)", text)  # „cd ORDNER && python3 scripts/social_post.py“
    pfad = Path(cd.group(1) if cd else pl.get("WorkingDirectory", "/"), m.group(1)) if m else None
    if not pfad or not pfad.is_file():
        raise Stopp("social_post.py steht nicht im LaunchAgent oder fehlt")
    pfad = pfad.resolve()
    if pfad != (REPO / "scripts" / "social_post.py").resolve():
        raise Stopp(f"LaunchAgent startet ein anderes Skript: {pfad}")
    if not pl.get("StartInterval") or pl["StartInterval"] > 900:
        raise Stopp(f"LaunchAgent läuft nicht alle 15 Minuten (StartInterval {pl.get('StartInterval')})")
    r = subprocess.run(["launchctl", "list", SENDER], capture_output=True, text=True)
    if r.returncode:
        raise Stopp(f"{SENDER} ist nicht geladen")
    e = re.search(r'"LastExitStatus"\s*=\s*(\d+)', r.stdout)
    if subprocess.run(["launchctl", "list", FEED], capture_output=True).returncode == 0:
        f = AGENTEN / f"{FEED}.plist"
        if not f.is_file() or "repo_feed" not in f.read_text(errors="replace"):
            raise Stopp(f"{FEED} ist geladen und arbeitet im Ordner des Senders, er holt pausierte Beiträge zurück")
    return pfad, int(e.group(1)) if e else None


def pull_netz():
    """Genau der Abruf des Senders, zweimal. Gibt die längste Dauer zurück oder None."""
    lang = 0.0
    for _ in range(2):
        t = time.monotonic()
        try:
            r = git("pull", "--ff-only", "-q", frist=120)
        except subprocess.TimeoutExpired:
            print("  git pull: nach 120 s abgebrochen")
            return None
        lang = max(lang, time.monotonic() - t)
        if r.returncode:
            print("  git pull:", (r.stderr.strip().splitlines() or ["Fehler"])[-1][:160])
            return None
    return lang


def lage(a):
    """Alles prüfen, nichts ändern. Gibt das Nötige zum Einbauen zurück."""
    jetzt = datetime.fromisoformat(a.jetzt) if a.jetzt else datetime.now(timezone.utc)
    if a.paket == "JANUAR" and not (re.fullmatch(r"\d{9,12}", a.freigabe or "") and int(a.freigabe) > ANTRAG):
        raise Stopp("Freigabe-ID der Zentrale (Kommentar mit Stufe 2, neuer als der Antrag 7958508732) fehlt")
    neu = {}
    for q, h in PAKETE[a.paket].items():
        b = (QUELLE / q).read_bytes()
        if sha(b) != h:
            raise Stopp(f"Prüfsumme der Jobdatei weicht ab: {q}")
        neu[Path(q).name] = b
    for n, b in neu.items():
        t = datetime.fromisoformat(json.loads(b)["termin"])
        if jetzt > t - timedelta(minutes=10):
            raise Stopp(f"zu spät für {n} (Termin {berlin(t)}), der Sender würde sofort oder verspätet senden")
    if not (REPO / ".git").exists() or git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip() != "main":
        raise Stopp(f"{REPO} ist kein Klon auf main")
    sender, letzter = pruefe_agent()
    if a.pull == "netz" and not a.ohne_netz:
        if git("config", "branch.main.remote").stdout.strip() == ".":
            raise Stopp("Abruf steht noch auf lokal, erst rueckweg oder beleg ausführen")
        s = pull_netz()
        if s is None or s > 60:
            raise Stopp("git pull des Senders klappt nicht zuverlässig, er würde um diese Zeit nichts senden. Block mit PULL=lokal wiederholen")
        print(f"  git pull des Senders: 2 von 2 gut, höchstens {s:.0f} s")
    h = sha(sender.read_bytes())
    if h != SENDER_SHA:
        raise Stopp(f"social_post.py ist nicht die geprüfte Fassung (ist {h[:12]}, soll {SENDER_SHA[:12]})")
    print(f"  Sender: geprüfte Fassung {h[:12]}, Klon {git('rev-parse', '--short', 'HEAD').stdout.strip()}")

    alt = {}
    for z in git("ls-tree", "--name-only", "HEAD", "warteschlange/").stdout.split():
        n = Path(z).name
        if ALT.fullmatch(n):
            alt[n] = subprocess.run(["git", "-C", str(REPO), "show", f"HEAD:{z}"], capture_output=True, check=True).stdout
    if len(alt) != 14:
        raise Stopp(f"erwartet sind 14 Altbeiträge ig_02 bis ig_15 auf main, gefunden {len(alt)}")
    ist = {p.name: p.read_bytes() for p in QUEUE.glob("*.json")}
    verbucht = namen(STATUS / "erledigt") | namen(STATUS / "pruefen")
    bekannt = {Path(q).name: h for p in PAKETE.values() for q, h in p.items()}  # andere Pakete, bytegleich und noch nicht fällig
    erlaubt = set(a.erlaubt) | ({SW01} if a.paket == "JANUAR" else set()) | {
        n for n, b in ist.items() if n not in neu and bekannt.get(n) == sha(b) and datetime.fromisoformat(json.loads(b)["termin"]) > jetzt}
    fremd = sorted(set(ist) - set(alt) - set(neu) - erlaubt - verbucht)  # Verbuchtes sendet der Sender nie wieder
    if fremd:
        raise Stopp(f"unbekannte Datei in der Warteschlange: {', '.join(fremd)}")
    for n, b in neu.items():
        t = datetime.fromisoformat(json.loads(b)["termin"])
        nah = sorted(x for x in set(ist) - set(alt) - {n} - verbucht if abs(datetime.fromisoformat(json.loads(ist[x])["termin"]) - t) < timedelta(hours=3))
        if nah:
            raise Stopp(f"im selben Zeitfenster liegt schon ein Beitrag: {', '.join(nah)}")
        if n in ist and ist[n] != b:
            raise Stopp(f"{n} liegt schon mit anderem Inhalt in der Warteschlange")
        if n in verbucht:
            raise Stopp(f"{n} ist schon verbucht, ein zweiter Versand wäre eine Dublette")
    if a.paket in ("SW01", "SW05") and any(a.paket.lower() in n.lower() for n in verbucht):
        raise Stopp(f"ein Beitrag {a.paket} ist schon verbucht, ein zweiter Versand wäre eine Dublette")
    print(f"  Warteschlange: {len(ist)} Dateien ({', '.join(sorted(ist)) or 'leer'})")
    print(f"  schon verbucht: {', '.join(sorted(verbucht)) or 'nichts'}")
    fehlt = sorted(set(alt) - verbucht)

    # Gegenprobe rot: ohne Sperre und mit zurückgeholten Altbeiträgen muss der Trockenlauf einen Altbeitrag melden.
    # Unabhängig vom Stand am Mac gerechnet, sonst fände die Gegenprobe nichts, wenn schon die meisten gesperrt sind.
    f = trockenlauf(sender, {**alt, **neu}, verbucht - set(alt), ROT_ZEIT)
    if not f or f[0][1] not in alt:
        raise Stopp("Gegenprobe ohne Sperre hat keinen Altbeitrag gewählt, der Trockenlauf misst nicht")
    print(f"  Gegenprobe ohne Sperre: rot wie erwartet, der Sender nähme {f[0][1]}")
    m = lade_sender(sender)
    if not a.ohne_netz:
        for n, b in neu.items():
            job = json.loads(b)
            if len(job.get("sha256") or []) != len(job["medien"]):
                raise Stopp(f"{n}: nicht jedes Bild hat eine Prüfsumme")
            try:
                m.pruefe_medien(job)
            except Exception as e:
                raise Stopp(f"Bild nicht online oder anders: {e}")
            try:
                m.pruefe_medien({**job, "sha256": ["0" * 64] + job["sha256"][1:]})
            except RuntimeError:
                pass
            else:
                raise Stopp("Gegenprobe falsche Bildprüfsumme wurde nicht erkannt")
            print(f"  Bilder online bytegleich: {len(job['medien'])}/{len(job['medien'])} ({n}), Gegenprobe rot")
    return dict(jetzt=jetzt, neu=neu, alt=alt, ist=ist, verbucht=verbucht, fehlt=fehlt, sender=sender, letzter=letzter, erlaubt=erlaubt)


def auswahl(l, ist, verbucht):
    """Der Beweis: Warteschlange plus alle 14 zurückgeholten Altbeiträge. Gesendet werden darf nur Erlaubtes, pünktlich, einmal."""
    f = trockenlauf(l["sender"], {**ist, **l["alt"]}, verbucht, l["jetzt"])
    neu = [(z, n) for z, n in f if n in l["neu"]]
    boese = [n for _, n in f if n not in l["neu"] and n not in l["erlaubt"]]
    if boese:
        raise Stopp(f"Trockenlauf: der Sender nähme {boese[0]}")
    soll = sorted((datetime.fromisoformat(json.loads(b)["termin"]), n) for n, b in l["neu"].items())
    if neu != soll:
        raise Stopp(f"Trockenlauf: erwartet {soll}, gewählt {neu}")
    for z, n in f:
        print(f"  TROCKENLAUF: {berlin(z)} {n}" + ("" if n in l["neu"] else " (war schon eingereiht)"))
    print(f"  TROCKENLAUF: genau {len(f)} Beitrag/Beiträge, 0 von 14 Altbeiträgen")


def logdatei(paket):
    return STATUS / f"sw_einbau_{paket}.log.json"


def zuruecknehmen(paket):
    p = logdatei(paket)
    if not p.is_file():
        return None
    log = json.loads(p.read_text())
    behalten, in_schlange = [], namen(QUEUE)
    andere = [x.name for x in STATUS.glob("sw_einbau_*.log.json") if x != p]
    for n, h in log["jobs"].items():
        f = QUEUE / n
        if f.is_file():
            if sha(f.read_bytes()) == h:
                f.unlink()
            else:
                behalten.append(n)
    for n in log["sperren"]:
        f = STATUS / "pruefen" / n
        if n in in_schlange:
            print(f"  Sperre bleibt, die Datei liegt in der Warteschlange: {n}")
        elif f.is_file() and andere:
            print(f"  Sperre bleibt, ein anderes Paket braucht sie: {n}")
        elif f.is_file():
            f.unlink()
    pull_zurueck(log)
    p.unlink()
    return log, behalten


def pull_zurueck(log):
    if log.get("remote"):
        git("config", "branch.main.remote", log["remote"])
        log["remote"] = None


def einbauen(a):
    l = lage(a)
    ziel = {**l["ist"], **l["neu"]}
    auswahl(l, ziel, l["verbucht"] | set(l["alt"]))
    if a.befehl == "pruefen":
        print(f"PRÜFUNG GRÜN: {a.paket}, nichts geändert")
        return 0
    p = logdatei(a.paket)
    log = json.loads(p.read_text()) if p.is_file() else {"jobs": {}, "sperren": [], "remote": None}
    log["jobs"].update({n: sha(b) for n, b in l["neu"].items()})
    log["sperren"] = sorted(set(log["sperren"]) | set(l["fehlt"]))
    if a.pull == "lokal" and not log["remote"]:
        r = git("config", "branch.main.remote").stdout.strip()
        if r == ".":
            raise Stopp("Abruf steht schon auf lokal, aber ohne eigenes Protokoll")
        log["remote"] = r or "origin"
    (STATUS / "pruefen").mkdir(parents=True, exist_ok=True)
    (STATUS / "erledigt").mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(log, indent=1))  # erst Protokoll, dann Änderung: der Rückweg kennt jede Datei
    try:
        for n in l["fehlt"]:  # erst sperren, dann einlegen
            (STATUS / "pruefen" / n).write_bytes(l["alt"][n])
        if a.pull == "lokal":
            git("config", "branch.main.remote", ".")
            r = git("pull", "--ff-only", "-q", frist=120)
            if r.returncode:
                raise Stopp("git pull auf lokal klappt nicht: " + r.stderr.strip()[-160:])
            print("  Abruf des Senders: vorübergehend lokal, ohne Netz (Rückstellung mit beleg oder rueckweg)")
        for n, b in l["neu"].items():
            t = STATUS / (n + ".neu")
            t.write_bytes(b)
            os.replace(t, QUEUE / n)
        ist = {x.name: x.read_bytes() for x in QUEUE.glob("*.json")}
        if any(ist.get(n) != b for n, b in l["neu"].items()):
            raise Stopp("Jobdatei liegt nicht bytegleich in der Warteschlange")
        auswahl(l, ist, namen(STATUS / "erledigt") | namen(STATUS / "pruefen"))
    except BaseException as e:
        zuruecknehmen(a.paket)
        print(f"ZURÜCKGEROLLT: {e}")
        return 2
    print(f"  neu gesperrt: {len(l['fehlt'])} Altbeiträge, davon keiner gelöscht")
    for n, b in l["neu"].items():
        print(f"  eingelegt: {QUEUE / n} sha256 {sha(b)}")
    if l["letzter"] != 0:
        print(f"EINGEBAUT, ABER: der letzte Lauf des Senders endete mit {l['letzter']}. Nach dem nächsten Lauf (15 Minuten) "
              f"„launchctl list {SENDER}“ prüfen, LastExitStatus muss 0 sein")
        return 3
    print(f"EINBAU GRÜN: {a.paket}")
    return 0


def beleg(a):
    offen = ausstehend = 0
    for q in PAKETE[a.paket]:
        n = Path(q).name
        wo = next((d for d in ("erledigt", "pruefen") if (STATUS / d / n).is_file()), None)
        t = datetime.fromtimestamp((STATUS / wo / n).stat().st_mtime, timezone.utc) if wo else None
        print(f"  {n}: " + ({"erledigt": f"gesendet, verbucht {berlin(t)}", "pruefen": f"UNKLAR seit {berlin(t)}, erst im Profil nachsehen, nie erneut senden"}[wo]
                            if wo else "noch nicht gesendet"))
        offen += wo != "erledigt"
        ausstehend += wo is None
    p = logdatei(a.paket)
    if p.is_file():
        log = json.loads(p.read_text())
        if log.get("remote") and not ausstehend:  # auch bei UNKLAR: der Sender fasst Verbuchtes nicht mehr an
            pull_zurueck(log)
            p.write_text(json.dumps(log, indent=1))
            print("  Abruf des Senders wieder auf Netz gestellt")
    print("BELEG GRÜN" if not offen else f"BELEG OFFEN: {offen}")
    return 0 if not offen else 1


def gleiches_python():
    """Mit demselben Python prüfen, das der LaunchAgent nimmt: Zertifikate und Version können sonst abweichen."""
    if os.environ.get("SW_EINBAU_PY"):
        return
    p = AGENTEN / f"{SENDER}.plist"
    text = " ".join(plistlib.loads(p.read_bytes()).get("ProgramArguments") or []) if p.is_file() else ""
    m = re.search(r"(?:^|[\s'\";])(/[^\s'\";]*/python3?[\d.]*)(?=[\s'\";]|$)", text)
    py = m.group(1) if m else "/usr/bin/python3"
    if Path(py).is_file():
        os.environ["SW_EINBAU_PY"] = py
        os.execv(py, [py, "-I", str(Path(__file__).resolve()), *sys.argv[1:]])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("befehl", choices=("pruefen", "einbauen", "rueckweg", "beleg"))
    ap.add_argument("paket", choices=sorted(PAKETE))
    ap.add_argument("--pull", choices=("netz", "lokal"), default="netz")
    ap.add_argument("--freigabe")
    ap.add_argument("--erlaubt", action="append", default=[])
    ap.add_argument("--jetzt")
    ap.add_argument("--ohne-netz", action="store_true")
    a = ap.parse_args()
    if a.befehl == "einbauen" and a.ohne_netz and not os.environ.get("SW_EINBAU_TEST"):
        ap.error("--ohne-netz nur mit pruefen")
    try:
        if a.befehl == "beleg":
            return beleg(a)
        if a.befehl == "rueckweg":
            weg = namen(STATUS / "erledigt") | namen(STATUS / "pruefen")
            if logdatei(a.paket).is_file() and all(Path(q).name in weg for q in PAKETE[a.paket]):
                raise Stopp("schon gesendet oder unklar verbucht, die Sperren bleiben. Bitte beleg ausführen")
            r = zuruecknehmen(a.paket)
            if r is None:
                print("RÜCKWEG: nichts eingebaut, nichts zu tun")
                return 0
            log, behalten = r
            print(f"RÜCKWEG GRÜN: {len(log['jobs']) - len(behalten)} Jobdatei(en) entfernt, {len([n for n in log['sperren'] if not (STATUS / 'pruefen' / n).is_file()])} eigene Sperren gelöst")
            if behalten:
                print("  NICHT entfernt, weil verändert:", ", ".join(behalten))
                return 1
            return 0
        return einbauen(a)
    except (Stopp, OSError, ValueError, KeyError, subprocess.SubprocessError, SystemExit) as e:
        print(f"STOPP: {e}\nNichts geändert.")
        return 1


if __name__ == "__main__":
    gleiches_python()
    sys.exit(main())
