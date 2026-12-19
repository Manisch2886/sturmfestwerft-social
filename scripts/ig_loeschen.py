#!/usr/bin/env python3
"""SturmfestWerft: loescht genau die 4 genannten Instagram-Beitraege ueber die Graph API (Facebook Login).

Gleicher Zugang wie social_post.py: ~/.config/sturmfestwerft/instagram.env (IG_TOKEN, IG_USER_ID). Nie ins Repo.
Ablauf:  python3 ig_loeschen.py              -> Trockenlauf: nur Liste Shortcode -> Media-ID, loescht NICHTS
         python3 ig_loeschen.py --loeschen   -> loescht die gefundenen Beitraege, danach Profilanzahl pruefen
Braucht Berechtigung instagram_manage_contents (DELETE /<media-id>, nur Instagram API mit Facebook Login).
Fehlt sie, kommt ein Fehler (z. B. #10/#200); dann nichts erzwingen, Handgriff im Browser.
"""
import json, sys, urllib.parse, urllib.request, urllib.error
from pathlib import Path

API = "https://graph.facebook.com/v25.0"
ERWARTET = "sturmfestwerft"
SHORTCODES = {"DhEUXQbIH7U": "05 Gasherd", "DhEPF5LG9rP": "02 Vorrat",
              "DhEQ3BTjz09": "03 Kuehlschrank", "DhESmM7G3Vk": "04 Notgepaeck"}


def env():
    p = Path.home() / ".config" / "sturmfestwerft" / "instagram.env"
    d = dict(l.strip().split("=", 1) for l in p.read_text().splitlines() if "=" in l and not l.startswith("#"))
    return d["IG_TOKEN"], d["IG_USER_ID"]


def call(method, url, params):
    data = urllib.parse.urlencode(params)
    req = urllib.request.Request(url + ("?" + data if method != "POST" else ""),
                                 data=data.encode() if method == "POST" else None, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, {"error": e.read().decode()[:300].replace(params.get("access_token", "~"), "***")}


def alle_medien(uid, tok):
    url, p, out = f"{API}/{uid}/media", {"fields": "id,shortcode,permalink", "limit": 100, "access_token": tok}, []
    while url:
        s, j = call("GET", url, p)
        if s != 200:
            sys.exit(f"Medienliste fehlgeschlagen: {s} {j}")
        out += j.get("data", [])
        url, p = j.get("paging", {}).get("next"), {}
    return out


def anzahl(uid, tok):
    s, j = call("GET", f"{API}/{uid}", {"fields": "username,media_count", "access_token": tok})
    if j.get("username") != ERWARTET:
        sys.exit(f"Falsches Konto: {j}")
    return j["media_count"]


def main():
    tok, uid = env()
    vorher = anzahl(uid, tok)
    medien = {m["shortcode"]: m["id"] for m in alle_medien(uid, tok)}
    print(f"Profilanzahl vorher: {vorher}")
    fehlt = [c for c in SHORTCODES if c not in medien]
    for c, name in SHORTCODES.items():
        print(f"{c} ({name}): {medien.get(c, 'NICHT GEFUNDEN')}")
    if "--loeschen" not in sys.argv:
        print("Trockenlauf, nichts geloescht. Zum Loeschen: --loeschen")
        return
    for c in SHORTCODES:
        if c in medien:
            s, j = call("DELETE", f"{API}/{medien[c]}", {"access_token": tok})
            print(c, s, j)
            if s != 200:
                sys.exit("Abbruch beim ersten Fehler: Berechtigung oder Medientyp pruefen.")
    nachher = anzahl(uid, tok)
    erwartet = vorher - (len(SHORTCODES) - len(fehlt))
    print(f"Profilanzahl nachher: {nachher} (erwartet {erwartet})", "OK" if nachher == erwartet else "ABWEICHUNG")


if __name__ == "__main__":
    main()
