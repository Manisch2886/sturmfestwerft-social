# Feed-Upload SturmfestWerft (Pinterest-RSS), ohne Handgriff

`pinterest/pins.xml` und `pinterest/bilder/` auf **main** dieses Repos sind die Freigabe der Zentrale. Ein LaunchAgent auf dem Mac (alle 15 Min.) holt main, baut die Live-Fassung (Items erst 25 h vor ihrer `pubDate`, alte bleiben, eindeutige `guid`), lädt Bilder und Feed per SFTP in `/sturmfestwerft/pinterest/` hoch, wenn live etwas abweicht, und misst: HTTP 200 und SHA-256 live = Soll, sonst ROT (Exit 1, `~/sturmfestwerft_social/status/feed_status.txt` und `feed.log`).
Nach einem Seitenpaket-Upload (Ordnertausch) ist `pinterest/` weg und wird im nächsten Lauf (≤ 15 Min.) selbsttätig neu gelegt.
Zugang: bestehende Betreiberdateien wie `hochladen.sh` (`~/affiliatefabrik/werkzeuge/sftp_ziel.conf`, `known_hosts_ionos`, `_geheim/ionos_sftp_passwort`); nichts davon im Repo oder Log.
Einmalige Einrichtung (Mac, per Mac-Sitzung der Zentrale): `cp scripts/feed/de.sturmfestwerft.feedupload.plist ~/Library/LaunchAgents/ && launchctl load ~/Library/LaunchAgents/de.sturmfestwerft.feedupload.plist`; vorher `bash scripts/feed/feed_hochladen.sh probe` (keine Verbindung).
Neues Item je Slot: Item an `pins.xml` anhängen (neue guid), Bild nach `pinterest/bilder/`, `python3 pinterest/pruefen.py pinterest/pins.xml`, nach Freigabe auf main.
