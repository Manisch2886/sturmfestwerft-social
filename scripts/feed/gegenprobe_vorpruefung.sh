#!/bin/bash
# Gegenprobe EIL-SW-FEED-VORPRUEFUNG: Handlauf Pin 22 (FEED_HANDLAUF=pin22) schreibt nur bei Bestand 404 oder exakt bcc2a37f.
# Astras 9 Proben + 404 + regulärer Lauf ohne Handlauf-Schalter. Nur lokal (Testordner), kein Netz. Lauf im Repo-Wurzelordner: bash scripts/feed/gegenprobe_vorpruefung.sh
set -u
SRC="$(cd "$(dirname "$0")/../.." && pwd)"; W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
fail=0; ok() { echo "GRÜN  $*"; }; rotv() { echo "ROT   $*"; fail=1; }
J=2026-12-21T16:30:00+01:00
sh_() { { shasum -a 256 "$1" 2>/dev/null || sha256sum "$1"; } | cut -c1-64; }
lauf() { # $1 Testordner, $2 Zeit, Rest = Umgebung; Ausgabe $W/out, Exit in $W/rc
  d="$1"; z="$2"; shift 2; mkdir -p "$W/h"
  env FEED_REPO="$SRC" FEED_NOPULL=1 FEED_TESTDIR="$d" SW_SOCIAL_HOME="$W/h" FEED_JETZT="$z" "$@" bash "$SRC/scripts/feed/feed_hochladen.sh" live > "$W/out" 2>&1; echo $? > "$W/rc"; }
# Bestände erzeugen (regulärer Lauf, ohne Handlauf-Schalter)
mk() { rm -rf "$W/$1"; lauf "$W/$1" "$2"; [ "$(cat "$W/rc")" = 0 ] || { echo "Aufbau $1 gescheitert: $(tail -2 "$W/out")"; exit 2; }; }
mk b21 2026-12-21T12:29:59+01:00   # nur Pin 21 (bcc2a37f)
mk b2122 $J                        # 21+22 (f304f165)
mk b2223 2026-12-22T12:30:00+01:00 # 22+23 (a0c6b8f7)
mk b22 2026-12-22T00:00:00+01:00   # nur 22 (83befc0c)
X="$W/b2122/live/pinterest/pins.xml"
fall() { # $1 Name, $2 Erwartung (schreibt|haelt|nichts), $3 Testordner
  d="$3"; vorher=$(find "$d" -type f -exec cksum {} + 2>/dev/null | sort | cksum)
  lauf "$d" $J FEED_HANDLAUF=pin22 FEED_ERWARTE_GUID=sw-pin-2026-12-22-01
  rc=$(cat "$W/rc"); nachher=$(find "$d" -type f -exec cksum {} + 2>/dev/null | sort | cksum)
  case "$2" in
   schreibt) [ "$rc" = 0 ] && grep -q 'LIVE GRÜN' "$W/out" && [ "$(sh_ "$d/live/pinterest/pins.xml")" = f304f165112673889b76f31260904bfc19007f248d74273f8f277b4d6e4d5f17 ] && ok "$1: schreibt, live f304f165" || rotv "$1: erwartet Schreiben, rc=$rc $(tail -1 "$W/out")";;
   nichts) [ "$rc" = 0 ] && [ "$vorher" = "$nachher" ] && ok "$1: nichts getan, Exit 0" || rotv "$1: erwartet nichts tun, rc=$rc geändert=$([ "$vorher" = "$nachher" ] && echo nein || echo ja)";;
   haelt) [ "$rc" != 0 ] && [ "$vorher" = "$nachher" ] && ok "$1: Halt (Exit $rc), nichts geschrieben" || rotv "$1: erwartet Halt ohne Schreiben, rc=$rc geändert=$([ "$vorher" = "$nachher" ] && echo nein || echo ja)";;
  esac; }
cp -r "$W/b21" "$W/c1"; fall "1 Bestand bcc2a37f (nur Pin 21)" schreibt "$W/c1"
rm -rf "$W/c0"; mkdir -p "$W/c0"; fall "2 Bestand 404" schreibt "$W/c0"
cp -r "$W/b2122" "$W/c2"; fall "3 exakt f304f165 mit Bildern" nichts "$W/c2"
mkdir -p "$W/c3/live/pinterest"; printf '%s\n' '<rss><channel><item><guid isPermaLink="false">sw-pin-fremd-99</guid></item></channel></rss>' > "$W/c3/live/pinterest/pins.xml"; fall "4 fremde Kennung" haelt "$W/c3"
cp -r "$W/b22" "$W/c4"; fall "5 nur Pin 22 (83befc0c)" haelt "$W/c4"
cp -r "$W/b2223" "$W/c5"; fall "6 Pin 22+23 (a0c6b8f7)" haelt "$W/c5"
cp -r "$W/b2122" "$W/c6"; python3 -I - "$W/c6/live/pinterest/pins.xml" <<'PY'
import sys;p=sys.argv[1];t=open(p,encoding="utf-8").read();i=t.index("<title>",t.index("<item>"))+7;open(p,"w",encoding="utf-8").write(t[:i]+"X"+t[i:])
PY
fall "7 geänderter Titel" haelt "$W/c6"
cp -r "$W/b2122" "$W/c7"; python3 -I - "$W/c7/live/pinterest/pins.xml" <<'PY'
import re,sys;p=sys.argv[1];t=open(p,encoding="utf-8").read();it=re.findall(r"<item>.*?</item>",t,re.S);last=it[-1];open(p,"w",encoding="utf-8").write(t.replace(last,last+last,1))
PY
fall "8 doppelte Pin 22" haelt "$W/c7"
mkdir -p "$W/c8/live/pinterest"; printf '%s\n' '<?xml version="1.0"?><rss version="2.0"><channel><title>x</title></channel></rss>' > "$W/c8/live/pinterest/pins.xml"; fall "9 leeres RSS" haelt "$W/c8"
cp -r "$W/b2122" "$W/c9"; rm "$W/c9/live/pinterest/bilder/SW_pin_2026-12-22_router.png"; fall "10 f304f165 mit fehlendem Bild" haelt "$W/c9"
cp -r "$W/b21" "$W/c10"; rm "$W/c10/live/pinterest/bilder/SW_pin_01_licht_2026-12-21.png"; fall "11 bcc2a37f, Bild 21 fehlt (keine stille Reparatur)" haelt "$W/c10"
# Regulärer Tageswechsel ohne Handlauf-Schalter bleibt erhalten: 22+23 -> nur 22 (00:00)
cp -r "$W/b2122" "$W/r1"; lauf "$W/r1" 2026-12-22T00:00:00+01:00
[ "$(cat "$W/rc")" = 0 ] && grep -q 'LIVE GRÜN' "$W/out" && grep -q '1 von [0-9]*' "$W/out" && ok "regulärer Tageswechsel 00:00 ohne Handlauf: schreibt wie bisher" || rotv "regulärer Tageswechsel: $(tail -2 "$W/out")"
# Handlauf ohne erwartete guid -> Halt
cp -r "$W/b21" "$W/c11"; lauf "$W/c11" $J FEED_HANDLAUF=pin22; [ "$(cat "$W/rc")" != 0 ] && ok "Handlauf ohne FEED_ERWARTE_GUID: Halt" || rotv "Handlauf ohne guid läuft"
exit $fail
