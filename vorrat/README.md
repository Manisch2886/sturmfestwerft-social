# Vorrat

Geprüfte, noch nicht eingereihte Beiträge. Der Sender liest nur `warteschlange/`, von hier geht nichts von selbst raus.

- `sw01/`: Jobdatei SW 01, bytegleich mit Commit 4c6dc0b
- `sw05/`: Jobdatei SW05 (Sa 26.12.2026, 11:00), wie auf Zweig ddn3y8 freigegeben (7895659130), dazu nur die Bildsummen `sha256`
- `w22-50-51/`: 10 Pins (11. bis 20.01.2027) und 2 Karussells (02.01. und 09.01.2027), bytegleich mit kleinwerft-steuerung 0e3b452e, außer Pin 14.01.: Altersgrenze „bis 64 Jahre“ in Text und Bild ergänzt (Auftrag 7960042958)

Einbau am Mac über `scripts/mac/`, Anleitung in kleinwerft-steuerung unter `zentrale/auftraege/_mac/`.
Diese Jobdateien nicht zusätzlich nach `warteschlange/` auf main legen: Der `git pull` des Senders bricht dann ab, weil die Datei am Mac schon liegt.
