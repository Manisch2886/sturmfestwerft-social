#!/bin/bash
# SturmfestWerft: Pinterest-RSS-Feed (pins.xml + Pin-Bilder) selbsttätig live halten. Läuft per launchd (alle 15 Min.), kein Handgriff.
#   feed_hochladen.sh probe   nur prüfen (Quelle, Filter, Format), keine Verbindung
#   feed_hochladen.sh live    abgleichen und bei Abweichung hochladen, dann messen (HTTP 200 + sha256 live = Soll), sonst ROT/Exit 1
# Quelle: EIGENER Klon ~/sturmfestwerft_social/repo_feed (Branch main), nie der Ordner repo des Posting-Agenten (socialpost). Was dort in pinterest/pins.xml steht, ist von der Zentrale freigegeben.
# Items erscheinen live erst FEED_VORLAUF_H (Standard 24 = Pin des Tages (12:30 Berlin) frühestens am Vortag 12:30; nur Items mit <freigabe>, max. 1 je Tag, Rückstand verfällt) Stunden vor ihrer pubDate; alte bleiben. Zugang wie hochladen.sh (Betreiber-Dateien, nie im Repo/Log).
set -uo pipefail
MODUS="${1:-live}"
HOME_SW="${SW_SOCIAL_HOME:-$HOME/sturmfestwerft_social}"
REPO="${FEED_REPO:-$HOME_SW/repo_feed}"
REMOTE="${FEED_REMOTE:-https://github.com/Manisch2886/sturmfestwerft-social.git}"
AF="${SW_AF:-$HOME/affiliatefabrik}"
KONF="${SW_SFTP_KONF:-$AF/werkzeuge/sftp_ziel.conf}"
PW="${SW_PASSWORTDATEI:-$AF/_geheim/ionos_sftp_passwort}"
KH="${SW_KNOWN_HOSTS:-$AF/werkzeuge/known_hosts_ionos}"
LIVE_ORDNER="${FEED_LIVE_ORDNER:-/sturmfestwerft}"
SITE="${FEED_SITE:-https://sturmfestwerft.de}"
VORLAUF="${FEED_VORLAUF_H:-24}"
TESTDIR="${FEED_TESTDIR:-}"      # nur Proben: statt SFTP/HTTP ein lokaler Ordner
HIER="$(cd "$(dirname "$0")" && pwd)"
LOG="$HOME_SW/status/feed.log"; mkdir -p "$HOME_SW/status"
TMP=$(mktemp -d); trap 'rm -rf "$TMP"; rmdir "$HOME_SW/status/feed.lock" 2>/dev/null' EXIT
log() { echo "$(TZ=Europe/Berlin date '+%F %T') $*" | tee -a "$LOG" >&2; }
rot() { log "ROT $*"; echo "ROT $*" > "$HOME_SW/status/feed_status.txt"; exit 1; }
sha() { { shasum -a 256 "$1" 2>/dev/null || sha256sum "$1"; } | cut -c1-64; }
# Sperre eines hart beendeten Laufs (Mac aus, Strom weg) nach 30 Min. lösen, sonst steht der Dienst danach still und meldet nichts
[ -n "$(find "$HOME_SW/status/feed.lock" -maxdepth 0 -mmin +30 2>/dev/null)" ] && rmdir "$HOME_SW/status/feed.lock" 2>/dev/null && log "alte Sperre gelöst"
mkdir "$HOME_SW/status/feed.lock" 2>/dev/null || { echo "läuft schon"; trap - EXIT; rm -rf "$TMP"; exit 0; }

# Schutz: nie im Ordner des Posting-Agenten arbeiten (checkout -f würde pausierte Beiträge zurückholen)
[ "$(cd "$REPO" 2>/dev/null && pwd -P)" = "$(cd "$HOME_SW/repo" 2>/dev/null && pwd -P)" ] && [ -d "$HOME_SW/repo" ] && rot "FEED_REPO zeigt auf den Posting-Klon repo; bitte repo_feed nutzen"
if [ -z "$TESTDIR" ] && [ "${FEED_NOPULL:-0}" != 1 ] && [ ! -d "$REPO/.git" ]; then
  git clone -q --branch main --single-branch "$REMOTE" "$REPO" 2>/dev/null || rot "Klon von main nach repo_feed gescheitert"
fi
if [ -z "$TESTDIR" ] && [ "${FEED_NOPULL:-0}" != 1 ] && [ -d "$REPO/.git" ]; then
  git -C "$REPO" fetch -q origin main && git -C "$REPO" checkout -q -f origin/main 2>/dev/null || rot "git-Abgleich des Social-Repos gescheitert"
fi
QUELLE="$REPO/pinterest/pins.xml"
[ -f "$QUELLE" ] || rot "pinterest/pins.xml fehlt im Repo (noch nicht freigegeben/gemergt)"
python3 -I "$REPO/pinterest/pruefen.py" "$QUELLE" > "$TMP/pruef.txt" 2>&1 || rot "Quellprüfung: $(tail -1 "$TMP/pruef.txt")"
python3 -I "$HIER/feed_filter.py" "$QUELLE" "$TMP/pins.xml" "$TMP/bilder.txt" "$VORLAUF" ${FEED_JETZT:+"$FEED_JETZT"} > "$TMP/filter.txt" 2>&1 \
  || { grep '^MELDUNG' "$TMP/filter.txt" | while read -r z; do log "ROT-MELDUNG $z"; done; grep -q '^LEER' "$TMP/filter.txt" && ! grep -q '^MELDUNG' "$TMP/filter.txt" && { log "nichts fällig ($(cat "$TMP/filter.txt"))"; [ "$MODUS" != live ] || echo "WARTET nichts fällig" > "$HOME_SW/status/feed_status.txt"; exit 0; }; rot "Filter: $(tail -1 "$TMP/filter.txt")"; }
grep '^MELDUNG' "$TMP/filter.txt" | while read -r z; do log "ROT-MELDUNG $z"; done
python3 -I "$REPO/pinterest/pruefen.py" "$TMP/pins.xml" > /dev/null 2>&1 || rot "Live-Fassung besteht Prüfung nicht"
SOLL=$(sha "$TMP/pins.xml")
holen() {   # $1 = Pfad ab Site-Wurzel, $2 = Zieldatei → gibt HTTP-Code aus
  if [ -n "$TESTDIR" ]; then [ -f "$TESTDIR/live$1" ] && { cp "$TESTDIR/live$1" "$2"; echo 200; } || echo 404
  else curl -s -o "$2" -w '%{http_code}' -H 'Cache-Control: no-cache' "$SITE$1?pruefung=$(date +%s)"; fi
}
live_sha() { c=$(holen "$1" "$TMP/live.tmp"); [ "$c" = 200 ] && sha "$TMP/live.tmp" || echo "HTTP$c"; }
echo "Soll: $(cat "$TMP/filter.txt"), pins.xml sha256 $SOLL"
[ -z "${FEED_SOLL_SHA:-}" ] || [ "${SOLL:0:${#FEED_SOLL_SHA}}" = "$FEED_SOLL_SHA" ] || rot "Halt: fest vorgegebener Sollwert $FEED_SOLL_SHA passt nicht zum berechneten ${SOLL:0:12} (veraltet oder falsche Zeit)"
if [ "$MODUS" = probe ]; then log "probe GRÜN, nichts hochgeladen ($(cat "$TMP/filter.txt"), sha ${SOLL:0:12})"; exit 0; fi
[ "$MODUS" = live ] || rot "Modus probe oder live"

# Bestandsprüfung (EIL-SW-FEED-ZEITFENSTER): Sollwert wird oben zur Laufzeit aus Quelle + Filter + aktueller Zeit berechnet, nie fest eingetragen.
# Abweichung vom Bestand (live eine guid, die es in der freigegebenen Quelle nicht gibt) = STOPP ohne Upload.
FREI=$(python3 -I - "$QUELLE" <<'PY'
import re,sys
t=open(sys.argv[1],encoding="utf-8").read()
print("\n".join(g for i in re.findall(r"<item>.*?</item>",t,re.S) if re.search(r"<freigabe>\s*\d+\s*</freigabe>",i) for g in re.findall(r"<guid[^>]*>([^<]+)</guid>",i)))
PY
)
SOLLG=$(grep -o '<guid[^>]*>[^<]*</guid>' "$TMP/pins.xml" | sed 's/<[^>]*>//g')
if [ -n "${FEED_ERWARTE_GUID:-}" ]; then   # z. B. sw-pin-2026-12-22-01: muss im berechneten Soll stehen, sonst Halt (falsche Zeit/Freigabe)
  grep -qx "$FEED_ERWARTE_GUID" <<< "$SOLLG" || rot "Halt: erwartete guid $FEED_ERWARTE_GUID nicht im Soll dieser Uhrzeit (Soll: $(echo $SOLLG))"
fi
c0=$(holen /pinterest/pins.xml "$TMP/bestand.xml")
if [ "$c0" = 200 ]; then
  for g in $(grep -o '<guid[^>]*>[^<]*</guid>' "$TMP/bestand.xml" | sed 's/<[^>]*>//g'); do
    grep -qx "$g" <<< "$FREI" || rot "Halt: Abweichung im Bestand, live steht $g, nicht freigegeben in der Quelle"
  done
  echo "Bestand live: $(grep -o '<guid[^>]*>[^<]*</guid>' "$TMP/bestand.xml" | sed 's/<[^>]*>//g' | tr '\n' ' ')"
elif [ "$c0" != 404 ]; then rot "Halt: Bestand nicht lesbar (HTTP $c0)"; fi
# Handlauf Pin 22 (EIL-SW-FEED-VORPRUEFUNG): nur mit FEED_HANDLAUF=pin22 und FEED_ERWARTE_GUID. Exakte Vorprüfung unmittelbar vor dem Schreiben (Takt C, Schritt 0):
# Bestand live = 404 oder exakt bcc2a37f (nur Pin 21) -> weiter; exakt f304f165 (21+22) mit allen Bildern -> nichts tun (Exit 0); jede andere Abweichung -> Halt, keine stille Reparatur.
# Der reguläre Tageswechsel (LaunchAgent, ohne FEED_HANDLAUF) bleibt davon unberührt.
HL=""
if [ "${FEED_HANDLAUF:-}" = pin22 ]; then
  HSHA_21=bcc2a37fb03675c06e83dc03231b03399ccd4d9b8cfcc41c8ee7247f387e4d7f
  HSHA_2122=f304f165112673889b76f31260904bfc19007f248d74273f8f277b4d6e4d5f17
  [ "${FEED_ERWARTE_GUID:-}" = sw-pin-2026-12-22-01 ] || rot "Halt: Handlauf pin22 verlangt FEED_ERWARTE_GUID=sw-pin-2026-12-22-01"
  if [ "$c0" = 404 ]; then HL=neu
  else
    bs=$(sha "$TMP/bestand.xml")
    if [ "$bs" = "$HSHA_21" ]; then HL=bcc
    elif [ "$bs" = "$HSHA_2122" ]; then HL=f304
    else rot "Halt: Handlauf pin22, Bestand weder 404 noch bcc2a37f noch f304f165 (live sha ${bs:0:12}, guids $(grep -o '<guid[^>]*>[^<]*</guid>' "$TMP/bestand.xml" | sed 's/<[^>]*>//g' | tr '\n' ' '))"; fi
  fi
  if [ "$HL" = f304 ]; then   # Pin 22 schon live: nichts schreiben; fehlt ein Bild, Halt statt Reparatur
    while read -r url; do
      [ -n "$url" ] || continue
      p="${url#$SITE}"; [ "$(live_sha "$p")" = "$(sha "$REPO$p")" ] || rot "Halt: Handlauf pin22, Bestand f304f165, aber Bild $p live fehlt oder weicht ab (keine stille Reparatur)"
    done < "$TMP/bilder.txt"
    log "GRÜN Handlauf pin22: Bestand exakt f304f165 mit allen Bildern, nichts getan"; echo "GRÜN Handlauf pin22 schon live f304f165" > "$HOME_SW/status/feed_status.txt"; exit 0
  fi
fi
# Was fehlt live?
: > "$TMP/hoch.txt"
while read -r url; do
  [ -n "$url" ] || continue
  case "$url" in "$SITE"/pinterest/bilder/*.png|"$SITE"/pinterest/bilder/*.jpg) ;; *) rot "Bild-URL außerhalb pinterest/bilder: $url";; esac
  p="${url#$SITE}"; d="$REPO$p"   # bash-3.2-fest: kein ${p/#...}
  [ -f "$d" ] || rot "Bilddatei fehlt im Repo: $p"
  [ "$(live_sha "$p")" = "$(sha "$d")" ] || echo "$p|$d" >> "$TMP/hoch.txt"
done < "$TMP/bilder.txt"
if [ "$HL" = bcc ]; then   # Bestand nur Pin 21: erlaubt sind allein das Bild von Pin 22 und die XML
  while IFS='|' read -r p d; do case "$p" in /pinterest/bilder/SW_pin_2026-12-22_router.png) ;; *) rot "Halt: Handlauf pin22, unerwartetes Bild $p fehlt live (keine stille Reparatur)";; esac; done < "$TMP/hoch.txt"
fi
[ "$(live_sha /pinterest/pins.xml)" = "$SOLL" ] && [ ! -s "$TMP/hoch.txt" ] && { log "GRÜN unverändert live, sha ${SOLL:0:12}"; echo "GRÜN ${SOLL}" > "$HOME_SW/status/feed_status.txt"; exit 0; }
echo "/pinterest/pins.xml|$TMP/pins.xml" >> "$TMP/hoch.txt"   # XML zuletzt: erst Bilder, dann Feed

if [ -n "$TESTDIR" ]; then
  while IFS='|' read -r p d; do mkdir -p "$TESTDIR/live$(dirname "$p")"; cp "$d" "$TESTDIR/live$p"; done < "$TMP/hoch.txt"
else
  for b in sftp curl python3 git; do command -v "$b" >/dev/null || rot "$b fehlt"; done
  [ -f "$KONF" ] && [ -s "$PW" ] && [ -s "$KH" ] || rot "Bestehender SFTP-Zugang fehlt (Konf, Passwortdatei oder known_hosts)"
  w() { grep -E "^$1=" "$KONF" | head -1 | cut -d= -f2-; }
  HOST=$(w HOST); NUTZER=$(w USER); PORT=$(w PORT); PORT="${PORT:-22}"
  printf '#!/bin/sh\nhead -n 1 "$SW_PW"\n' > "$TMP/askpass.sh"; chmod 700 "$TMP/askpass.sh"
  { printf -- '-mkdir "%s/pinterest"\n-mkdir "%s/pinterest/bilder"\n' "$LIVE_ORDNER" "$LIVE_ORDNER"
    while IFS='|' read -r p d; do printf 'put "%s" "%s%s"\nchmod 644 "%s%s"\n' "$d" "$LIVE_ORDNER" "$p" "$LIVE_ORDNER" "$p"; done < "$TMP/hoch.txt"
  } > "$TMP/hoch.sftp"
  SW_PW="$PW" SSH_ASKPASS="$TMP/askpass.sh" SSH_ASKPASS_REQUIRE=force DISPLAY="${DISPLAY:-:0}" sftp -F /dev/null -oBatchMode=no -oConnectTimeout=20 -oStrictHostKeyChecking=yes -oGlobalKnownHostsFile=/dev/null -oUserKnownHostsFile="$KH" -oPreferredAuthentications=password,keyboard-interactive -oNumberOfPasswordPrompts=1 -oClearAllForwardings=yes -P "$PORT" -b "$TMP/hoch.sftp" "$NUTZER@$HOST" < /dev/null > /dev/null 2> "$TMP/sftp.err" \
    || rot "SFTP-Upload gescheitert (Zugang/Netz, Details nur lokal)"
fi

# Messung: HTTP 200 und sha256 live = Soll (Bilder und Feed)
while IFS='|' read -r p d; do
  if [ "$p" = /pinterest/pins.xml ]; then e="$SOLL"; else e=$(sha "$d"); fi
  i=$(live_sha "$p"); [ "$i" = "$e" ] || rot "Messung $p: live $i, Soll ${e:0:12} (Gegenprobe ROT)"
done < "$TMP/hoch.txt"
log "LIVE GRÜN $SITE/pinterest/pins.xml HTTP 200 sha256 $SOLL ($(wc -l < "$TMP/hoch.txt" | tr -d ' ') Dateien, $(cat "$TMP/filter.txt"))"
echo "GRÜN $SOLL" > "$HOME_SW/status/feed_status.txt"
