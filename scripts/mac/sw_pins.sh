#!/bin/bash
# SturmfestWerft: freigegebene Pins in den Pinterest-Feed, Handlauf am Mac (EIL-SW-01-MACBLOCK, Block B2).
#   sw_pins.sh probe|live   FREIGABE=<Kommentar-ID der Stufe 2> nötig, sobald ein Januar-Pin fällig ist
# Arbeitet in der Repo-Kopie, in der das Skript liegt. Exit 0 grün oder nichts fällig, sonst STOPP/ROT ohne Upload.
set -u
W="$(cd "$(dirname "$0")/../.." && pwd -P)"; M="${1:-probe}"
stopp() { echo "STOPP: $* – nichts hochgeladen"; exit 1; }
case "$M" in probe|live) ;; *) stopp "Modus probe oder live";; esac
[ "$W" != "$(cd "$HOME/sturmfestwerft_social/repo" 2>/dev/null && pwd -P)" ] || stopp "nicht im Ordner des Senders starten"
S=$(python3 -I "$W/scripts/mac/pins_januar.py" soll ${FEED_JETZT:+"$FEED_JETZT"}) || stopp "Sollwert nicht lesbar"
GUID=${S% *}; SOLL=${S#* }
[ "$GUID" != KEINER ] || { echo "PINS: zu dieser Uhrzeit ist kein Pin fällig, nichts getan"; exit 0; }
case "$GUID" in sw-pin-2027-*)
  if ! grep -q "^$GUID	" "$W/pinterest/ITEMHASH.tsv"; then
    [ -n "${FREIGABE:-}" ] || stopp "$GUID ist fällig, aber FREIGABE (Kommentar-ID der Stufe 2) fehlt"
    python3 -I "$W/scripts/mac/pins_januar.py" freigeben "$FREIGABE" ${FREIGABE_1401:+"sw-pin-2027-01-14-01=$FREIGABE_1401"} || stopp "Freigabe nicht eingetragen"
    grep -q "^$GUID	" "$W/pinterest/ITEMHASH.tsv" || stopp "$GUID wurde nach dieser Freigabe geändert und braucht eine neuere Kommentar-ID"
    case "$GUID" in *-01-1[4-9]-01|*-01-2[01]-01)  # der Pin 14.01. bleibt bis 21.01. im Feed
      grep -q "^sw-pin-2027-01-14-01	" "$W/pinterest/ITEMHASH.tsv" || stopp "der geänderte Pin 14.01. braucht FREIGABE_1401 (eigene Stufe 2)";;
    esac
  fi;;
esac
L="$HOME/sturmfestwerft_social/status/feed.lock"
[ -n "$(find "$L" -maxdepth 0 -mmin +30 2>/dev/null)" ] && rmdir "$L" 2>/dev/null && echo "alte Sperre gelöst"   # wie feed_hochladen.sh
[ ! -d "$L" ] || stopp "$L liegt noch da: ein anderer Lauf ist aktiv oder wurde hart abgebrochen. Später wiederholen, nach 30 Minuten löst sie sich von selbst"
echo "PINS: fällig $GUID, Soll $SOLL"
FEED_REPO="$W" FEED_NOPULL=1 FEED_ERWARTE_GUID="$GUID" FEED_SOLL_SHA="$SOLL" bash "$W/scripts/feed/feed_hochladen.sh" "$M" || stopp "Feed-Skript nicht grün (Grund steht darüber)"
A="$HOME/sturmfestwerft_social/status/feed_status.txt"
if [ "$M" = live ]; then grep -qx "GRÜN $SOLL" "$A" || stopp "Status nicht GRÜN mit dem Soll"; fi
echo "PINS GRÜN: $M, $GUID"
