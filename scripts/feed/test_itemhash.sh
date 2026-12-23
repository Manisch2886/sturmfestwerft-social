#!/bin/bash
# Offline-Gegenprobe EIL-SW-FEED-ITEMHASH. Aufruf: test_itemhash.sh <repo-wurzel>   (kein Netz, kein Upload)
set -u; R="$1"; T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
F="$R/scripts/feed/feed_filter.py"
bau() { # $1 = Zielordner, $2.. = guids mit Freigabe 7895659130
  mkdir -p "$1/pinterest"; cp -r "$R/pinterest/bilder" "$1/pinterest/"; cp "$R/pinterest/ITEMHASH.tsv" "$1/pinterest/"; d="$1"; shift
  python3 - "$R/pinterest/pins.xml" "$d/pinterest/pins.xml" "$@" <<'PY'
import sys
t=open(sys.argv[1],encoding="utf-8").read()
for g in sys.argv[3:]:
    a=f'<guid isPermaLink="false">{g}</guid>'; t=t.replace(a,a+"\n<freigabe>7895659130</freigabe>")
open(sys.argv[2],"w",encoding="utf-8").write(t)
PY
}
lauf() { # $1 Titel $2 jetzt $3 erwartet Items $4 Ordner
  o=$(python3 -I "$F" "$4/pinterest/pins.xml" "$T/out.xml" "$T/b.txt" 24 "$2" 2>&1); n=0; [ -f "$T/out.xml" ] && n=$(grep -c '<item>' "$T/out.xml"); s=ROT; [ "$n" = "$3" ] && s=OK
  sh=-; [ -f "$T/out.xml" ] && sh=$( { shasum -a 256 "$T/out.xml" 2>/dev/null || sha256sum "$T/out.xml"; } | cut -c1-12)
  echo "$s | $1 | Items=$n (erwartet $3) sha=$sh | $(echo "$o" | tr '\n' ' ')"; rm -f "$T/out.xml"
}
A=sw-pin-2026-12-21-01; B=sw-pin-2026-12-22-01; J=2026-12-21T12:31:00+01:00
mkdir "$T/g"; bau "$T/g" $A $B; lauf "0 unveränderter Bestand 21.+22. frei, Lauf 21.12. 12:31" $J 2 "$T/g"
mut() { # $1 Titel $2 sed-Ausdruck auf pins.xml $3 optional: Bild ändern
  rm -rf "$T/m"; mkdir "$T/m"; bau "$T/m" $A $B
  sed -i.bak "$2" "$T/m/pinterest/pins.xml" && rm -f "$T/m/pinterest/pins.xml.bak"
  [ "${3:-}" = bild ] && printf 'x' >> "$T/m/pinterest/bilder/SW_pin_2026-12-22_router.png"
  lauf "$1" $J 1 "$T/m"; }
mut "1 Titel geändert (22.12.)" 's#Router hat Strom. Heißt das auch Internet?#Router hat Strom. Heißt das Internet?#'
mut "2 Termin geändert (21.12. 11:30 -> 11:20 UTC)" 's#Mon, 21 Dec 2026 11:30:00#Mon, 21 Dec 2026 11:20:00#'
mut "3 Ziel geändert (22.12.)" 's#notstrom/anwendung/router-arbeitsplatz/#notstrom/anwendung/router-arbeitsplatz-x/#'
mut "4 Bild getauscht (Datei, gleiche URL)" 's#XXXX#XXXX#' bild
mut "5 Freigabe 0 statt 7895659130 (22.12.)" '/sw-pin-2026-12-22-01/{n;s#7895659130#0#;}'
