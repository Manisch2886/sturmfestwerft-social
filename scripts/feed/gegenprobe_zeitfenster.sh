#!/bin/bash
# Gegenprobe EIL-SW-FEED-ZEITFENSTER: Sollwert wird zur Laufzeit berechnet; 7 Zeitpunkte (Astra) liefern je den erwarteten sha;
# veralteter fester Sollwert, fremde guid im Bestand und fehlende erwartete guid führen zum Halt. Nur lokal (Testordner), kein Netz.
# Lauf im Repo-Wurzelordner: bash scripts/feed/gegenprobe_zeitfenster.sh
set -u
SRC="$(cd "$(dirname "$0")/../.." && pwd)"; W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
fail=0; ok() { echo "GRÜN  $*"; }; rotv() { echo "ROT   $*"; fail=1; }
run() { # $1 Zeit, Rest = Umgebung; Ausgabe in $W/out
  t="$1"; shift; mkdir -p "$W/h"
  env FEED_REPO="$SRC" FEED_NOPULL=1 FEED_TESTDIR="$W/t" SW_SOCIAL_HOME="$W/h" ${t:+FEED_JETZT="$t"} "$@" bash "$SRC/scripts/feed/feed_hochladen.sh" ${MODUS:-live} > "$W/out" 2>&1; }
paar() { # Zeit | erwarteter sha-Anfang | Items
  rm -rf "$W/t" "$W/h"; MODUS=probe run "$1"; grep -q "pins.xml sha256 $2" "$W/out" && grep -q "^Soll: $3 von" "$W/out" && ok "$1 → $3 Item(s), sha $2" || { rotv "$1 erwartet $2 ($3 Items), bekam: $(grep '^Soll' "$W/out")"; }; }
paar 2026-12-21T12:29:59+01:00 bcc2a37f 1
paar 2026-12-21T12:30:00+01:00 f304f165 2
paar 2026-12-21T18:00:00+01:00 f304f165 2
paar 2026-12-21T23:59:59+01:00 f304f165 2
paar 2026-12-22T00:00:00+01:00 83befc0c 1
paar 2026-12-22T12:29:59+01:00 83befc0c 1
paar 2026-12-22T12:30:00+01:00 a0c6b8f7 2
# Vollzug im Testordner: 21.12. 18:00 (21+22), dann 22.12. 00:00 (nur 22), Wiederholung ohne Neusendung
rm -rf "$W/t" "$W/h"; MODUS=live run 2026-12-21T18:00:00+01:00 FEED_ERWARTE_GUID=sw-pin-2026-12-22-01
grep -q 'LIVE GRÜN' "$W/out" && ok "21.12. 18:00 Vollzug mit erwarteter guid 22.12.: LIVE GRÜN" || rotv "Vollzug 21.12.: $(tail -2 "$W/out")"
MODUS=live run 2026-12-21T18:00:00+01:00 FEED_ERWARTE_GUID=sw-pin-2026-12-22-01
grep -q 'GRÜN unverändert' "$W/out" && ok "Pin 22 schon live: nicht erneut gesendet" || rotv "Wiederholung sendet erneut: $(tail -2 "$W/out")"
MODUS=live run 2026-12-22T00:00:00+01:00 FEED_ERWARTE_GUID=sw-pin-2026-12-22-01
grep -q 'LIVE GRÜN' "$W/out" && grep -q '1 von [0-9]*' "$W/out" && ok "22.12. 00:00: Bestand 21+22 → nur 22, kein Halt" || rotv "00:00-Übergang: $(tail -2 "$W/out")"
# Halt-Fälle
MODUS=live run 2026-12-21T18:00:00+01:00 FEED_SOLL_SHA=bcc2a37f
grep -q 'Halt: fest vorgegebener Sollwert' "$W/out" && ok "veralteter fester Sollwert (bcc2a37f um 18:00) → Halt" || rotv "fester Sollwert löst keinen Halt aus"
MODUS=live run 2026-12-21T12:29:59+01:00 FEED_ERWARTE_GUID=sw-pin-2026-12-22-01
grep -q 'Halt: erwartete guid' "$W/out" && ok "12:29:59 ohne Pin 22 im Soll → Halt (keine falsche Zeit)" || rotv "falsche Zeit löst keinen Halt aus"
mkdir -p "$W/t/live/pinterest"
printf '%s\n' '<rss><channel><item><guid isPermaLink="false">sw-pin-fremd-99</guid></item></channel></rss>' > "$W/t/live/pinterest/pins.xml"
MODUS=live run 2026-12-21T18:00:00+01:00
grep -q 'Halt: Abweichung im Bestand' "$W/out" && ok "fremde guid live → Halt, kein Upload" || rotv "Abweichung im Bestand löst keinen Halt aus: $(tail -2 "$W/out")"
exit $fail
