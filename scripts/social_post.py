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
import hashlib, json, os, shutil, sys, time, urllib.parse, urllib.request, urllib.error
from datetime import datetime, timezone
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


def pruefe_hashes(job):
    """Prüft optionales Feld sha256 (Liste, gleiche Reihenfolge wie medien) gegen die Dateien im Repo-Klon."""
    soll = job.get("sha256")
    if not soll:
        return
    if len(soll) != len(job["medien"]):
        raise RuntimeError("sha256 und medien haben unterschiedliche Länge")
    for m, h in zip(job["medien"], soll):
        ist = hashlib.sha256((REPO / m).read_bytes()).hexdigest()
        if ist != h:
            raise RuntimeError(f"Hash falsch bei {m}: {ist} statt {h}")


def main():
    import subprocess
    trocken = "--trocken" in sys.argv
    if (REPO / ".git").exists():
        subprocess.run(["git", "-C", str(REPO), "pull", "--ff-only", "-q"], check=False, timeout=120)
    tok, uid = env()
    s, j = call("GET", f"{API}/{uid}", {"fields": "username", "access_token": tok})
    if j.get("username") != ERWARTET:  # Konto-Prüfung vor jedem Lauf
        sys.exit(f"Falsches Konto: {j}")
    jetzt = datetime.now(timezone.utc)
    for d in ("erledigt", "pruefen"):
        (STATUS / d).mkdir(parents=True, exist_ok=True)
    bekannt = {x.name for d in ("erledigt", "pruefen") for x in (STATUS / d).glob("*.json")}
    for f in sorted(QUEUE.glob("*.json")):
        if f.name in bekannt:
            continue
        job = json.loads(f.read_text())
        if trocken:  # zeigt alle offenen Jobs (auch künftige), prüft Hashes, sendet nichts
            pruefe_hashes(job)
            print("TROCKEN:", f.name, job["typ"], job["termin"], job["medien"], "Hashes OK" if job.get("sha256") else "ohne Hash", "– nichts gesendet")
            continue
        if datetime.fromisoformat(job["termin"]) > jetzt:
            continue
        pruefe_hashes(job)  # bei falschem Hash Abbruch vor jedem Senden
        s, j = posten(job, uid, tok)
        ziel = "erledigt" if s == 200 else "pruefen"
        shutil.copy(str(f), STATUS / ziel / f.name)  # Repo bleibt unverändert, Zustand nur lokal
        print(f.name, s, "OK" if s == 200 else "PRÜFEN: erst im Profil nachsehen, nicht erneut senden", j)
        break  # ein Beitrag je Lauf


if __name__ == "__main__":
    main()
