#!/usr/bin/env python3
"""SturmfestWerft: loescht genau die 4 genannten Instagram-Beitraege ueber die Graph API (Facebook Login).

Gleicher Zugang wie social_post.py: ~/.config/sturmfestwerft/instagram.env (IG_TOKEN, IG_USER_ID). Nie ins Repo.
Ablauf:  python3 ig_loeschen.py              -> Trockenlauf: Shortcode -> Media-ID, loescht NICHTS
         python3 ig_loeschen.py --nur-lesen  -> liest die 4 Einzelstaende, KEIN DELETE (nach schon versuchtem Lauf)
         python3 ig_loeschen.py --loeschen   -> loescht, liest je Beitrag zurueck, meldet je Beitrag einen Status
Status je Beitrag: entfernt-bestaetigt | noch-vorhanden | ungeprüft | blockiert(Berechtigung) | nicht gefunden
Beleg ist nur das Zuruecklesen (GET auf die Media-ID liefert "existiert nicht" UND der Shortcode fehlt im
Medienbestand); HTTP 200 des DELETE oder die Profilanzahl allein zaehlen nicht.
Ausgabe ist bereinigt: keine Rohantworten, keine URLs, Token nie; Fehler nur als Code + Kurztext.
Exit 0 nur, wenn alle 4 aufgeloest (Trockenlauf) bzw. alle 4 entfernt-bestaetigt (Loeschlauf) sind.
Braucht Berechtigung instagram_manage_contents (DELETE /<media-id>, nur Instagram API mit Facebook Login).
"""
import json, sys, urllib.parse, urllib.request, urllib.error
from pathlib import Path

API = "https://graph.facebook.com/v25.0"
ERWARTET = "sturmfestwerft"
SHORTCODES = {"DhEUXQbIH7U": "05 Gasherd", "DhEPF5LG9rP": "02 Vorrat",
              "DhEQ3BTjz09": "03 Kuehlschrank", "DhESmM7G3Vk": "04 Notgepaeck"}
PERM_CODES = {3, 10, 200, 283}  # Berechtigung fehlt / nicht erlaubt
S_OK, S_DA, S_BLOCK, S_FEHLT = "entfernt-bestaetigt", "noch-vorhanden", "blockiert(Berechtigung)", "nicht gefunden"
S_UNGEPR = "ungeprüft"  # Folgecheck nicht lesbar: weder entfernt noch vorhanden belegt


def env():
    p = Path.home() / ".config" / "sturmfestwerft" / "instagram.env"
    d = dict(l.strip().split("=", 1) for l in p.read_text().splitlines() if "=" in l and not l.startswith("#"))
    return d["IG_TOKEN"], d["IG_USER_ID"]


def kurz(code, text, tok=""):
    """Bereinigte Fehlerzeile: Code + Kurztext, ohne Token und ohne URLs."""
    t = str(text or "").replace("\n", " ")
    if tok:
        t = t.replace(tok, "***")
    t = " ".join(w for w in t.split() if "://" not in w and "access_token" not in w)
    return f"Fehler {code}: {t[:80]}"


def call(method, url, params):
    """Liefert (http_status, antwort). Fehler nur als {'error': {'code', 'text'}}; nie Rohtext, nie URL."""
    data = urllib.parse.urlencode(params)
    req = urllib.request.Request(url + ("?" + data if method != "POST" else ""),
                                 data=data.encode() if method == "POST" else None, method=method)
    tok = params.get("access_token", "")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        code, text, sub = e.code, "", None  # HTTP-Fehler ohne JSON-Koerper: Status 'Fehler <HTTP-Code>'
        try:
            err = json.loads(e.read()).get("error", {})
            if isinstance(err, dict):
                code, text, sub = err.get("code", e.code), err.get("message", ""), err.get("error_subcode")
        except Exception:
            pass
        return e.code, {"error": {"code": code, "subcode": sub, "text": kurz(code, text, tok)}}
    except Exception as e:  # Netzfehler: nur Typ, nie e selbst (kann URL enthalten)
        return 0, {"error": {"code": "netz", "text": type(e).__name__}}


def fehler(j):
    e = j.get("error", {}) if isinstance(j, dict) else {}
    return e.get("code"), e.get("text", "")


def alle_medien(uid, tok, call=call):
    url, p, out = f"{API}/{uid}/media", {"fields": "id,shortcode", "limit": 100, "access_token": tok}, []
    while url:
        s, j = call("GET", url, p)
        if s != 200:
            sys.exit(f"Medienliste fehlgeschlagen: {fehler(j)[1] or s}")
        out += [{"id": m["id"], "shortcode": m.get("shortcode")} for m in j.get("data", [])]
        url, p = j.get("paging", {}).get("next"), {}
    return out


def anzahl(uid, tok, call=call):
    s, j = call("GET", f"{API}/{uid}", {"fields": "username,media_count", "access_token": tok})
    if s != 200 or j.get("username") != ERWARTET:
        sys.exit("Konto nicht pruefbar oder falsches Konto: " + (fehler(j)[1] or "Nutzername weicht ab"))
    return j["media_count"]


def zuruecklesen(mid, code, uid, tok, call):
    """Beleg je Beitrag: GET auf die Media-ID UND Shortcode-Suche im Medienbestand."""
    s, j = call("GET", f"{API}/{mid}", {"fields": "id", "access_token": tok})
    if s == 200:
        return S_DA
    c, _ = fehler(j)
    if c != 100:  # nicht "Object does not exist": Folgecheck nicht lesbar
        return S_UNGEPR
    try:
        noch = any(m["shortcode"] == code for m in alle_medien(uid, tok, call))
    except SystemExit:
        return S_UNGEPR
    return S_DA if noch else S_OK


def nur_lesen(tok, uid, call=call, out=print):
    """Liest die 4 Einzelstaende ohne DELETE (falls ein Lauf schon versucht wurde). Exit 0 nur, wenn alle 4 fehlen."""
    ausgabe, out = out, (lambda z: ausgabe(z.replace(tok, "***")))
    out(f"Profilanzahl: {anzahl(uid, tok, call)}")
    vorhanden = {m["shortcode"] for m in alle_medien(uid, tok, call)}
    st = {c: (S_DA if c in vorhanden else S_FEHLT) for c in SHORTCODES}
    for c, name in SHORTCODES.items():
        out(f"{c} ({name}): {st[c]}" + ("" if st[c] == S_DA else " (nicht im Medienbestand)"))
    out("Nur-lesen, nichts geloescht.")
    return 0 if all(v == S_FEHLT for v in st.values()) else 1


def lauf(loeschen, tok, uid, call=call, out=print):
    ausgabe, out = out, (lambda z: ausgabe(z.replace(tok, "***")))  # zweite Sperre: Token nie in der Ausgabe
    vorher = anzahl(uid, tok, call)
    medien = {m["shortcode"]: m["id"] for m in alle_medien(uid, tok, call)}
    out(f"Profilanzahl vorher: {vorher}")
    status = {}
    for c, name in SHORTCODES.items():
        status[c] = None if c in medien else S_FEHLT
        out(f"{c} ({name}): {'gefunden' if c in medien else S_FEHLT}")
    fehlt = [c for c, s in status.items() if s == S_FEHLT]
    if fehlt:
        out(f"ABBRUCH: {len(fehlt)} von {len(SHORTCODES)} nicht aufgeloest, nichts geloescht.")
        return 2
    if not loeschen:
        out("Trockenlauf, alle 4 aufgeloest, nichts geloescht. Zum Loeschen: --loeschen")
        return 0
    gesperrt = False
    for c in SHORTCODES:
        if gesperrt:
            status[c] = S_BLOCK  # gleiche Berechtigung, nicht erneut versucht
            continue
        s, j = call("DELETE", f"{API}/{medien[c]}", {"access_token": tok})
        code, text = fehler(j)
        if s != 200 and code in PERM_CODES:
            status[c], gesperrt = S_BLOCK, True
            out(f"{c}: {text}")
        elif s != 200:
            out(f"{c}: {text}")
            status[c] = zuruecklesen(medien[c], c, uid, tok, call)
        else:
            status[c] = zuruecklesen(medien[c], c, uid, tok, call)
    for c, name in SHORTCODES.items():
        out(f"{c} ({name}): {status[c]}")
    out(f"Profilanzahl nachher: {anzahl(uid, tok, call)} (Hinweis, kein Beleg)")
    return 0 if all(s == S_OK for s in status.values()) else 1


def main():
    tok, uid = env()
    if "--nur-lesen" in sys.argv:
        sys.exit(nur_lesen(tok, uid))
    sys.exit(lauf("--loeschen" in sys.argv, tok, uid))


if __name__ == "__main__":
    main()
