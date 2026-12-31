# Pinterest: zehn statt sieben Pins je Woche ab Mo 11.01.2027 (EIL-SW-FREQUENZ-JANUAR, Punkt 3)

**Nur vorbereitet, nicht im Feed.** Start erst, wenn die Pins im Profil sichtbar sind. Bis dahin `../pins.xml` nicht ergänzen.

- Mit den zehn Pins vom 11. bis 20.01. (Zweig claude/project-thread-r89d86) sind es zehn je Woche bis So 31.01. Der erste Pin am Tag läuft um 12:30 Uhr, ein zweiter um 19:30 Uhr. Film-Pins sind nicht mitgezählt.
- `pins.json`: Texte, Zielseiten, wörtliche Belege. `bilder/`: 20 JPEG, 1000 x 1500, selbst gezeichnet, keine KI-Bilder. `items.xml`: fertige Einträge für den Feed.
- Der Satz „Text mit KI-Unterstützung“ fehlt bei den neuen Pins (O129). Die zehn vorhandenen tragen ihn noch.
- Bauen: `node bauen.js <Repo sturmfestwerft>`, danach `python3 -I pruefen.py --schreiben`. Prüfen: `python3 -I pruefen.py --feed <pins.xml> --seite <Paket>/seite`, Gegenproben mit `--gegenprobe`.

**Einbau beim Start:** Bilder nach `pinterest/bilder/` der Website, Einträge aus `items.xml` in den Feed, Prüfwerte in `ITEMHASH.tsv`. Startet es später als am 11.01., verfallene Tage weglassen, nicht nachholen.

**31.12.2026 (EIL-SW-513):** Am 21. und 24.01. laufen jetzt Film-Pins (`sw-pin-2027-01-21-f1`, `-24-f1`). Die beiden Pins dieser Tage sind auf Mo 01.02. und Di 02.02. gerückt, neue Kennung `sw-pin-2027-02-01-01` und `-02-02-01`, Bilder unverändert. Am 01.02. heißt es im Text jetzt „in unserer Tabelle“, damit er auch nach dem Indevolt-Paket stimmt. Die Übersicht zeigt noch die alte Reihenfolge.

![Übersicht](uebersicht.jpg)

| Tag | Zeit | Titel | Zielseite |
|---|---|---|---|
| 11.01. | 19:30 | Was muss aus dem Kühlschrank? | /notstrom/anwendung/kuehlschrank/ |
| 13.01. | 19:30 | Wie viele Geräte schalten schnell um? | /notstrom/ratgeber/umschaltzeit/ |
| 16.01. | 19:30 | Notfallmappe: Was genügt als Kopie? | /notvorrat/ratgeber/notgepaeck/ |
| 18.01. | 19:30 | Wie lange läuft der Router ohne Netz? | /notstrom/anwendung/router-arbeitsplatz/ |
| 20.01. | 19:30 | Welche Norm hat Ihr CO-Melder? | /notstrom/zubehoer/ |
| 22.01. | 12:30 | Was schalten Sie zuerst aus? | /notstrom/anwendung/stromausfall-erste-24-stunden/ |
| 22.01. | 19:30 | Wie lange läuft eine Heizdecke? | /notstrom/anwendung/stromausfall-im-winter/ |
| 23.01. | 12:30 | Wie oft kochen Sie Bohnen ein? | /notvorrat/ratgeber/vorrat-haltbar-machen/ |
| 25.01. | 12:30 | Watt oder Lumen: Was heißt hell? | /notstrom/anwendung/licht/ |
| 25.01. | 19:30 | Wo lagert der Vorrat am besten? | /notvorrat/ratgeber/lagern-und-wechseln/ |
| 26.01. | 12:30 | Wie weit reicht der Balkonspeicher? | /notstrom/ratgeber/balkonkraftwerk-speicher-notstrom/ |
| 27.01. | 12:30 | Was steht im Brustbeutel? | /notvorrat/ratgeber/notgepaeck/ |
| 27.01. | 19:30 | Volles oder halb volles Gefriergerät? | /notstrom/anwendung/kuehlschrank/ |
| 28.01. | 12:30 | Wie oft lädt die Powerbank? | /notstrom/zubehoer/ |
| 29.01. | 12:30 | Wie schwer sind 1.000 Wattstunden? | /notstrom/anwendung/camping-und-zuhause/ |
| 30.01. | 12:30 | Wie lange fällt der Strom im Jahr aus? | /notstrom/ratgeber/powerstation-stromausfall/ |
| 30.01. | 19:30 | Ohne Strom drinnen kochen: womit? | /notvorrat/ratgeber/kochen-ohne-strom/ |
| 31.01. | 12:30 | Welches Glas taugt nicht zum Einkochen? | /notvorrat/ratgeber/vorrat-haltbar-machen/ |
| 01.02. | 12:30 | Welche Speicher schalten um? | /notstrom/ratgeber/balkonkraftwerk-speicher-usv/ |
| 02.02. | 12:30 | Wie viel Watt trägt Ihre Steckdosenleiste? | /notstrom/zubehoer/ |
