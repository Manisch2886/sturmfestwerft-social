#!/bin/bash
# SturmfestWerft: Film-Pins (und Januar-Pins) nach Stufe 2 in einem Zug einschalten (EIL-SW-513-FILM-PINS).
#   sw_film.sh probe|an <STUFE2.tsv>
# probe: Liste prüfen, übernehmen, jeden Pin zu seiner Uhrzeit ohne Upload rechnen. an: danach den Dienst auf diesen Stand setzen.
# Nur in einer frischen Kopie starten. Exit 0 grün · 3 nichts FREI oder Dienst noch ohne Ergebnis · 1 STOPP. bash 3.2, kein gh.
set -u
W="$(cd "$(dirname "$0")/../.." && pwd -P)"; M="${1:-}"; L="${2:-}"
stopp() { echo "STOPP: $*"; exit 1; }
case "$M" in probe|an) ;; *) echo "Aufruf: sw_film.sh probe|an <STUFE2.tsv>"; exit 2;; esac
[ -s "$L" ] || stopp "STUFE2.tsv fehlt"
[ -z "$(git -C "$W" status --porcelain)" ] || stopp "die Kopie ist nicht frisch, Block neu starten"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
if [ -n "${FEED_TESTDIR:-}" ]; then
  if [ -f "$FEED_TESTDIR/live/pinterest/pins.xml" ]; then cp "$FEED_TESTDIR/live/pinterest/pins.xml" "$T/live.xml"; c=200; else c=404; fi
else c=$(curl -s -o "$T/live.xml" -w '%{http_code}' "https://sturmfestwerft.de/pinterest/pins.xml?pruefung=$(date +%s)"); fi
case "$c" in 200) B="$T/live.xml";; 404) B=-;; *) stopp "Live-Feed nicht lesbar (HTTP $c)";; esac
python3 -I "$W/scripts/mac/film_pins.py" uebernehmen "$L" "$B" ${FEED_JETZT:+"$FEED_JETZT"}; c=$?
[ $c = 0 ] || exit $c
git -C "$W" -c user.name=sw -c user.email=sw@localhost -c commit.gpgsign=false commit -qam "Stufe 2 übernommen (nur am Mac)" || stopp "Stand nicht gesichert"
for z in $(python3 -I "$W/scripts/mac/pins_januar.py" fenster ${FEED_JETZT:+"$FEED_JETZT"}); do
  FEED_JETZT="$z" bash "$W/scripts/mac/sw_pins.sh" probe > "$T/p" 2>&1 || { cat "$T/p"; stopp "Probe für $z nicht grün"; }
  grep '^PINS: fällig' "$T/p"
done
echo "PROBE GRÜN: alle Pins gerechnet, nichts hochgeladen"
[ "$M" = an ] || exit 0
# Der Livegang nimmt den Feed seit 23.12. selbst mit, ein Nachweis ist hier nicht nötig
LIVEGANG=keiner bash "$W/scripts/mac/sw_feed.sh" an
