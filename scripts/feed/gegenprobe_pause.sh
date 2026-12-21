#!/bin/bash
# Gegenprobe EIL-SW-FEED-AUTOMATIK: Pause (warteschlange_pausiert/) darf durch den Feed-Agenten nie in warteschlange/ zurückkehren.
# Lauf im Repo-Wurzelordner: bash scripts/feed/gegenprobe_pause.sh   (nur lokal, keine Netzverbindung, keine Zugangsdaten)
set -u
SRC="$(cd "$(dirname "$0")/../.." && pwd)"; W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@t GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@t
fail=0; ok() { echo "GRÜN  $*"; }; rotv() { echo "ROT   $*"; fail=1; }
# main ALT = Stand ohne Pause (alle ig_* in warteschlange/), main NEU = mit Pause
git init -q --bare -b main "$W/origin.git"; git init -q "$W/seed"; cd "$W/seed"; git checkout -q -b main
mkdir warteschlange; for n in 02 03 04 05 11 12 15; do echo '{}' > warteschlange/2026-12-xx_ig_$n.json; done; echo '{}' > warteschlange/2026-12-26_1100_ig_sw05.json
mkdir -p scripts/feed pinterest; cp "$SRC/scripts/feed/"* scripts/feed/; echo x > pinterest/pins.xml
git add -A; git commit -qm alt; git remote add origin "$W/origin.git"; git push -q origin main 2>/dev/null
# Mac-Stand: Posting-Klon "repo" mit unkommittierter Pause
H="$W/home/sturmfestwerft_social"; mkdir -p "$H"; git clone -q --branch main "$W/origin.git" "$H/repo"; cd "$H/repo"
mkdir warteschlange_pausiert; for f in warteschlange/*_ig_[01][0-9].json; do case "$f" in *sw05*) ;; *) mv "$f" warteschlange_pausiert/;; esac; done
n0=$(ls warteschlange | wc -l); echo "Mac-Stand: warteschlange/ hat $n0 Datei(en), pausiert $(ls warteschlange_pausiert | wc -l)"
# 1) ROTE Gegenprobe: alte plist (checkout -f im Posting-Klon) gegen main ALT
( cd "$H/repo" && git fetch -q origin main && git checkout -q -f origin/main )
n1=$(ls "$H/repo/warteschlange" | wc -l)
[ "$n1" -gt "$n0" ] && echo "ROT (erwartet)  alte plist holt Pause zurück ($n0 → $n1 Dateien in warteschlange/): Fehler reproduziert, Gegenprobe wirkt" || ok "alte plist: kein Rückholen (unerwartet)"
# Stand wiederherstellen
( cd "$H/repo" && for f in warteschlange/*_ig_[01][0-9].json; do mv "$f" warteschlange_pausiert/ 2>/dev/null; done; true )
rm -f "$H"/repo/warteschlange/2026-12-xx_ig_*.json; mkdir -p "$H/repo/warteschlange_pausiert"
echo '{}' > "$H/repo/warteschlange_pausiert/p.json"; before=$(cd "$H/repo" && git status --short | md5sum; ls warteschlange | md5sum)
# 2) neue Anordnung: Feed-Agent in repo_feed
( cd "$W/seed" && mkdir -p warteschlange_pausiert && for f in warteschlange/*_ig_[01][0-9].json; do case "$f" in *sw05*) ;; *) git mv "$f" warteschlange_pausiert/;; esac; done; git commit -qam "Pause festgeschrieben" && git push -q origin main 2>/dev/null )
FEED_REMOTE="$W/origin.git" HOME="$W/home" SW_SOCIAL_HOME="$H" bash "$SRC/scripts/feed/feed_hochladen.sh" live > /dev/null 2>&1
[ -d "$H/repo_feed/.git" ] && ok "repo_feed angelegt (eigener Klon)" || rotv "repo_feed fehlt"
after=$(cd "$H/repo" && git status --short | md5sum; ls warteschlange | md5sum)
[ "$before" = "$after" ] && ok "Posting-Klon repo unberührt" || rotv "Posting-Klon repo verändert"
[ "$(ls "$H/repo_feed/warteschlange")" = "2026-12-26_1100_ig_sw05.json" ] && ok "repo_feed/warteschlange nur SW05, Pause bleibt in warteschlange_pausiert" || rotv "repo_feed/warteschlange enthält mehr"
# 3) Schutz: FEED_REPO = Posting-Klon wird abgelehnt
FEED_REPO="$H/repo" SW_SOCIAL_HOME="$H" HOME="$W/home" bash "$SRC/scripts/feed/feed_hochladen.sh" probe > /dev/null 2>&1 && rotv "Schutz greift nicht" || ok "Schutz: Lauf im Posting-Klon wird abgelehnt (ROT)"
# 4) social_post liest nur warteschlange/*.json, nicht rekursiv
grep -q 'QUEUE.glob("\*.json")' "$SRC/scripts/social_post.py" && ok "social_post.py: QUEUE.glob(*.json), pausiert nicht gelesen" || rotv "social_post.py liest evtl. anders"
exit $fail
