#!/usr/bin/env python3
"""SturmfestWerft: arbeitet die Instagram-Warteschlange ab (Graph API, Unified Login).

Nachbau des Aufsatzfinder-Wegs (Meta-Übergabe 12.12.2026). Läuft auf dem Mac per LaunchAgent alle 15 Minuten.
Zugang: ~/.config/sturmfestwerft/instagram.env (chmod 600) mit IG_TOKEN und IG_USER_ID. Nie ins Repository.
Medien liegen öffentlich unter BASIS (GitHub Pages des Social-Repos), Instagram holt sie dort selbst ab.

Warteschlange: warteschlange/*.json im Social-Repo (Mac-Klon ~/sturmfestwerft_social/repo), je Beitrag:
  {"termin": "2026-12-15T18:30:00+01:00", "typ": "karussell|bild|reel",
   "medien": ["datei1.jpg", "datei2.jpg"], "text": "…", "ki": true}
Nach Erfolg wird die Datei nach marketing/warteschlange/erledigt/ verschoben.
Bei Fehler 500 beim Veröffentlichen wird NICHT erneut versucht: Datei wird nach pruefen/ verschoben,
erst im Profil nachsehen (Reel kann trotz 500 live sein), sonst Doppelpost.
Es gibt kein KI-Label in der API: bei "ki": true wird der Hinweis an den Text gehängt.
"""
import json, os, shutil, sys, time, urllib.parse, urllib.request, urllib.error
from datetime import datetime, timedelta, timezone
from pathlib import Path

API = "https://graph.facebook.com/v25.0"
BASIS = "https://manisch2886.github.io/sturmfestwerft-social/"
ERWARTET = "sturmfestwerft"
KI_HINWEIS = "\n\nBild: KI-generiert."
HOME = Path.home() / "sturmfestwerft_social"
REPO = HOME / "repo"                  # Klon von github.com/Manisch2886/sturmfestwerft-social (öffentlich)
QUEUE = REPO / "warteschlange"
STATUS = HOME / "status"              # lokal: erledigt/ und pruefen/ (Namen der Beitragsdateien)


def env():
    p = Path.home() / ".config" / "sturmfestwerft" / "instagram.env"
    d = dict(l.strip().split("=", 1) for l in p.read_text().splitlines() if "=" in l and not l.startswith("#"))
    return d["IG_TOKEN"], d["IG_USER_ID"]


def call(method, url, params):
    data = urllib.parse.urlencode(params).encode()
    req = urllib.request.Request(url if method == "POST" else url + "?" + data.decode(),
                                 data=data if method == "POST" else None, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, {"error": e.read().decode()[:300]}


def container(uid, tok, **kw):
    s, j = call("POST", f"{API}/{uid}/media", {**kw, "access_token": tok})
    if s != 200:
        raise RuntimeError(f"Container {s}: {j}")
    return j["id"]


def warte(cid, tok):
    for _ in range(40):
        s, j = call("GET", f"{API}/{cid}", {"fields": "status_code", "access_token": tok})
        if j.get("status_code") == "FINISHED":
            return
        if j.get("status_code") == "ERROR":
            raise RuntimeError(f"Verarbeitung fehlgeschlagen: {j}")
        time.sleep(15)
    raise RuntimeError("Zeitüberschreitung bei der Verarbeitung")


def posten(job, uid, tok):
    text = job["text"] + (KI_HINWEIS if job.get("ki") else "")
    url = lambda f: BASIS + f
    if job["typ"] == "reel":
        cid = container(uid, tok, media_type="REELS", video_url=url(job["medien"][0]), caption=text)
    elif job["typ"] == "bild":
        cid = container(uid, tok, image_url=url(job["medien"][0]), caption=text)
    else:
        kinder = [container(uid, tok, image_url=url(f), is_carousel_item="true") for f in job["medien"]]
        cid = container(uid, tok, media_type="CAROUSEL", children=",".join(kinder), caption=text)
    warte(cid, tok)
    return call("POST", f"{API}/{uid}/media_publish", {"creation_id": cid, "access_token": tok})


MIN_ABSTAND = timedelta(hours=20)   # Mindestabstand zwischen zwei Ausgaben (Instagram-Takt Mo/Mi/Fr, nie Serie)
MAX_ALTER = timedelta(minutes=45)   # älter als der Termin + 45 min = verpasst, wird nie nachgeholt


def lies_ledger(status):
    p = status / "ledger.json"
    return json.loads(p.read_text()) if p.exists() else {"letzte": None, "termine": []}


def schreibe_ledger(status, led):
    p = status / "ledger.json"
    p.write_text(json.dumps(led, indent=1))


def auswahl(jobs, jetzt, bekannt, led):
    """jobs: [(dateiname, job)] sortiert. Gibt (wahl, verpasst, doppelt) zurück; wahl = (name, job) oder None.
    Regeln: nur fällige Termine, höchstens 45 min alt (sonst verpasst, nie nachholen); Mindestabstand 20 h zur
    letzten Ausgabe; je Termin höchstens eine Datei (auch über Dateinamen hinweg)."""
    verpasst, doppelt, wahl = [], [], None
    belegt = set(led["termine"])
    letzte = datetime.fromisoformat(led["letzte"]) if led["letzte"] else None
    for name, job in jobs:
        if name in bekannt:
            continue
        t = datetime.fromisoformat(job["termin"])
        if t > jetzt:
            continue
        if jetzt - t > MAX_ALTER:
            verpasst.append(name)
            continue
        if job["termin"] in belegt:
            doppelt.append(name)
            continue
        if letzte and jetzt - letzte < MIN_ABSTAND:
            continue  # bleibt liegen; ist nach 45 min ohnehin verpasst, kein Nachholen
        if wahl is None:
            wahl = (name, job)
        else:
            doppelt.append(name)  # zweite Datei für denselben fälligen Lauf: nicht ausgeben
    return wahl, verpasst, doppelt


def main():
    import subprocess
    if (REPO / ".git").exists():
        r = subprocess.run(["git", "-C", str(REPO), "pull", "--ff-only", "-q"], check=False, timeout=120)
        if r.returncode != 0:  # Stand unbekannt: nichts ausgeben
            sys.exit(f"git pull fehlgeschlagen ({r.returncode}): keine Ausgabe")
    tok, uid = env()
    s, j = call("GET", f"{API}/{uid}", {"fields": "username", "access_token": tok})
    if j.get("username") != ERWARTET:  # Konto-Prüfung vor jedem Lauf
        sys.exit(f"Falsches Konto: {j}")
    jetzt = datetime.now(timezone.utc)
    for d in ("erledigt", "pruefen", "verpasst"):
        (STATUS / d).mkdir(parents=True, exist_ok=True)
    bekannt = {x.name for d in ("erledigt", "pruefen", "verpasst") for x in (STATUS / d).glob("*.json")}
    jobs = [(f.name, json.loads(f.read_text())) for f in sorted(QUEUE.glob("*.json"))]
    led = lies_ledger(STATUS)
    wahl, verpasst, doppelt = auswahl(jobs, jetzt, bekannt, led)
    for n in verpasst:
        shutil.copy(str(QUEUE / n), STATUS / "verpasst" / n)
        print(n, "VERPASST (nicht nachgeholt)")
    for n in doppelt:
        print(n, "DOPPELT/SERIE: nicht ausgegeben, Zentrale informieren")
    if not wahl:
        return
    name, job = wahl
    # Sperre VOR dem Senden: bei Timeout/Absturz bleibt die Datei unter pruefen/, nie blinder Zweitversuch
    shutil.copy(str(QUEUE / name), STATUS / "pruefen" / name)
    led["letzte"] = jetzt.isoformat()
    led["termine"].append(job["termin"])
    schreibe_ledger(STATUS, led)
    s, j = posten(job, uid, tok)
    if s == 200:
        shutil.move(str(STATUS / "pruefen" / name), STATUS / "erledigt" / name)
    print(name, s, "OK" if s == 200 else "PRÜFEN: erst im Profil nachsehen, nicht erneut senden", j)


if __name__ == "__main__":
    main()
