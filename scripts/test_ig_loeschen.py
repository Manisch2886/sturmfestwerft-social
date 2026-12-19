#!/usr/bin/env python3
"""Gegenprobe mit gemockter API (kein Netz, kein echtes Token): python3 scripts/test_ig_loeschen.py"""
import io, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ig_loeschen as m

TOK, UID = "EAAGSECRETTOKEN123", "17841"
IDS = {c: f"id_{i}" for i, c in enumerate(m.SHORTCODES)}


class Mock:
    def __init__(self, fehlt=(), delete="ok", bleibt=False, get="ok"):
        self.live = {c: i for c, i in IDS.items() if c not in fehlt}
        self.delete, self.bleibt, self.n_delete, self.get = delete, bleibt, 0, get

    def __call__(self, method, url, params):
        assert params.get("access_token") == TOK
        if method == "DELETE":
            self.n_delete += 1
            if self.delete == "http500":  # HTTP-Fehler ohne JSON-Koerper
                return 500, {"error": {"code": 500, "text": "Fehler 500: "}}
            if self.delete == "perm":
                return 400, {"error": {"code": 10, "text": f"Fehler 10: Application does not have permission {TOK}"}}
            if not self.bleibt:
                self.live = {c: i for c, i in self.live.items() if i != url.rsplit("/", 1)[1]}
            return 200, {"success": True}
        if url.endswith("/media"):
            return 200, {"data": [{"id": i, "shortcode": c} for c, i in self.live.items()]}
        if url.endswith(UID):
            return 200, {"username": m.ERWARTET, "media_count": len(self.live)}
        mid = url.rsplit("/", 1)[1]
        if self.get == "unlesbar":
            return 503, {"error": {"code": 503, "text": "Fehler 503: "}}
        if mid in self.live.values():
            return 200, {"id": mid}
        return 400, {"error": {"code": 100, "text": "Fehler 100: does not exist"}}


def run(mock, loeschen=True):
    buf = []
    rc = m.lauf(loeschen, TOK, UID, mock, buf.append)
    text = "\n".join(buf)
    assert TOK not in text and "http" not in text and "access_token" not in text, "Leck in Ausgabe"
    return rc, text


ok = True
def check(name, cond):
    global ok
    print(("OK   " if cond else "FAIL ") + name)
    ok &= cond

mk = Mock(); rc, t = run(mk, False)
check("Trockenlauf alle 4 aufgeloest: gruen, kein DELETE", rc == 0 and mk.n_delete == 0)
mk = Mock(fehlt=["DhEQ3BTjz09"]); rc, t = run(mk, False)
check("Trockenlauf fehlender Shortcode: rot, Status 'nicht gefunden'", rc == 2 and "DhEQ3BTjz09 (03 Kuehlschrank): nicht gefunden" in t)
mk = Mock(fehlt=["DhEQ3BTjz09"]); rc, t = run(mk)
check("Loeschlauf fehlender Shortcode: Abbruch vor erstem DELETE", rc == 2 and mk.n_delete == 0)
mk = Mock(); rc, t = run(mk)
check("Loeschlauf ok: 4x entfernt-bestaetigt, gruen", rc == 0 and t.count("entfernt-bestaetigt") == 4 and mk.n_delete == 4)
mk = Mock(bleibt=True); rc, t = run(mk)
check("DELETE 200 aber GET noch vorhanden: rot, noch-vorhanden", rc == 1 and t.count("noch-vorhanden") == 4 and "entfernt-bestaetigt" not in t)
mk = Mock(delete="perm"); rc, t = run(mk)
check("Fehler #10: rot, blockiert(Berechtigung) je Beitrag, nur 1 DELETE", rc == 1 and t.count("blockiert(Berechtigung)") == 4 and mk.n_delete == 1)
mk = Mock(get="unlesbar"); rc, t = run(mk)
check("Folgecheck nicht lesbar: 'ungeprüft', nie 'noch-vorhanden'", rc == 1 and t.count("ungeprüft") == 4 and "noch-vorhanden" not in t)
mk = Mock(delete="http500"); rc, t = run(mk)
check("HTTP-Fehler beim DELETE: Ausgabe laeuft durch, 4 Staende", rc == 1 and mk.n_delete == 4 and "Profilanzahl nachher" in t and t.count("Fehler 500") == 4)
# echter HTTP-Fehler ohne JSON-Koerper durch call() (kein Netz: urlopen gemockt)
import urllib.request, urllib.error
def _boom(req, timeout=0): raise urllib.error.HTTPError("https://x/y?access_token=T", 502, "Bad", {}, io.BytesIO(b"<html>nope</html>"))
_orig = urllib.request.urlopen; urllib.request.urlopen = _boom
try:
    s_, j_ = m.call("DELETE", "https://x/y", {"access_token": "T"})
finally:
    urllib.request.urlopen = _orig
check("call(): HTTP 502 ohne JSON -> 'Fehler 502', kein Absturz", s_ == 502 and j_["error"]["text"].startswith("Fehler 502") and "http" not in j_["error"]["text"])
# --nur-lesen
buf = []; mk = Mock(); rc = m.nur_lesen(TOK, UID, mk, buf.append)
check("nur-lesen: alle vorhanden -> rot, 0 DELETE", rc == 1 and mk.n_delete == 0 and "".join(buf).count("noch-vorhanden") == 4)
buf = []; mk = Mock(fehlt=list(IDS)); rc = m.nur_lesen(TOK, UID, mk, buf.append)
check("nur-lesen: alle weg -> gruen, 0 DELETE", rc == 0 and mk.n_delete == 0 and "".join(buf).count("nicht gefunden") == 4)
mk = Mock(delete="perm"); rc, t = run(mk)
check("Fehlertext bereinigt (Token ersetzt)", "***" in t)
print("GESAMT:", "GRUEN" if ok else "ROT"); sys.exit(0 if ok else 1)
