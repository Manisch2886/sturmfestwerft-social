#!/bin/bash
# SturmfestWerft: Pinterest-Feed nach einem Livegang wiederherstellen und den Dienst einschalten (EIL-SW-FEED-RETTUNG).
#   sw_feed.sh probe   nur rechnen, keine Verbindung
#   sw_feed.sh live    fälligen Feed samt Bildern hochladen und messen. Nur nach einem gemessenen Livegang, sonst wirft der nächste Tausch ihn wieder weg.
#   sw_feed.sh an      Dienst de.sturmfestwerft.feedupload einschalten: alle 15 Min. abgleichen, fester Stand dieses Commits, kein main, kein Merge
#   sw_feed.sh aus     Dienst ausschalten, der Live-Feed bleibt stehen
# Exit 0 = grün, sonst STOPP/ROT. bash 3.2, kein gh. Arbeitet in der Repo-Kopie, in der es liegt.
set -u
W="$(cd "$(dirname "$0")/../.." && pwd -P)"; M="${1:-}"
H="$HOME/sturmfestwerft_social"; DIENST=de.sturmfestwerft.feedupload; PL="$HOME/Library/LaunchAgents/$DIENST.plist"; F="$H/repo_feed"
stopp() { echo "STOPP: $*"; exit 1; }
[ "$W" != "$(cd "$H/repo" 2>/dev/null && pwd -P)" ] || stopp "nicht im Ordner des Senders starten"
geladen() { launchctl list "$DIENST" >/dev/null 2>&1; }

faellig() { [ "$(python3 -I "$W/scripts/mac/pins_januar.py" soll ${FEED_JETZT:+"$FEED_JETZT"} | cut -d" " -f1)" != KEINER ]; }

livegang() {  # Nachweis: ./hochladen.sh messen war in einem der beiden Paketordner grün
  [ "${LIVEGANG:-}" = keiner ] && { echo "LIVEGANG: heute keiner geplant (von Hand gesetzt)"; return 0; }
  for p in f0fa55f 6c11016; do
    [ -f "$HOME/sturmfestwerft_pakete/$p/sturmfestwerft_paket/.messung_gruen" ] && { echo "LIVEGANG: $p ist gemessen"; return 0; }
  done
  stopp "kein gemessener Livegang (f0fa55f oder 6c11016) gefunden, nichts hochgeladen. Erst den Livegang mit MESSUNG GRÜN. Fällt er heute aus: LIVEGANG=keiner setzen"
}

an() {
  livegang
  N=jetzt; J="${FEED_JETZT:-}"
  if ! faellig; then
    N="$(python3 -I "$W/scripts/mac/pins_januar.py" fenster ${FEED_JETZT:+"$FEED_JETZT"} | head -1)"
    [ -n "$N" ] || stopp "gerade ist kein Pin fällig und es kommt keiner mehr, der Dienst hätte nichts zu tun"
    J="$N"
  fi
  FEED_JETZT="$J" bash "$W/scripts/mac/sw_pins.sh" probe || stopp "Probe nicht grün, Dienst nicht eingeschaltet"
  C="$(git -C "$W" rev-parse HEAD)" || stopp "Commit nicht lesbar"
  if geladen; then launchctl unload "$PL" 2>/dev/null; geladen && stopp "der alte Dienst lässt sich nicht ausschalten"; fi
  if [ "$W" != "$F" ]; then
    [ ! -e "$F" ] || mv "$F" "$F.alt-$(date +%Y%m%d%H%M%S)" || stopp "$F lässt sich nicht beiseitelegen"
    git clone -q --no-hardlinks "$W" "$F" </dev/null && git -C "$F" checkout -q --detach "$C" </dev/null || stopp "Kopie nach $F gescheitert"
  fi
  mkdir -p "$HOME/Library/LaunchAgents" "$H/status"
  A="$H/status/feed_status.txt"; rm -f "$A"
  cp "$F/scripts/feed/$DIENST.plist" "$PL" && launchctl load "$PL" && geladen || stopp "Dienst nicht geladen"
  n=0; while [ ! -s "$A" ] && [ $n -lt "${SW_WARTEN:-90}" ]; do n=$((n+1)); sleep 1; done
  case "$(cat "$A" 2>/dev/null)" in
    GRÜN*) echo "DIENST GRÜN: $DIENST läuft alle 15 Minuten, Stand ${C:0:7}, erster Lauf: $(cat "$A")" ;;
    WARTET*) echo "DIENST GRÜN: $DIENST läuft alle 15 Minuten, Stand ${C:0:7}, heute nichts fällig, der nächste Pin kommt ab $N in den Feed" ;;
    '') echo "DIENST UNGEKLÄRT: geladen, aber nach $n s noch kein Ergebnis. In 15 Minuten nachsehen: cat $A"; exit 3 ;;
    *) echo "DIENST ROT: geladen, erster Lauf: $(cat "$A"). Er versucht es alle 15 Minuten neu, bitte SW melden"; exit 3 ;;
  esac
}

case "$M" in
  probe) bash "$W/scripts/mac/sw_pins.sh" probe || exit 1 ;;
  live) livegang; faellig || { echo "FEED: gerade ist kein Pin fällig, nichts hochgeladen, nichts gemessen"; exit 0; }
    bash "$W/scripts/mac/sw_pins.sh" live || exit 1; echo "FEED GRÜN: wiederhergestellt und gemessen" ;;
  an) an ;;
  aus) if geladen; then launchctl unload "$PL"; fi; geladen && stopp "Dienst läuft noch"; rm -f "$PL"; echo "DIENST AUS: der Live-Feed bleibt stehen" ;;
  *) echo "Aufruf: sw_feed.sh probe | live | an | aus"; exit 2 ;;
esac
