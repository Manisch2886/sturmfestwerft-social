# Plan B: JPG statt PNG im Pinterest-Feed

Nur nötig, wenn am Fr 25.12. ab 12:30 trotz Feed kein Pin sichtbar ist (Zentrale 7977789966). Der Stand 3968b1e am Mac bleibt bis dahin richtig.

- **Bilder:** 8 JPGs (24. bis 31.12.), gleiche Motive, 1000×1500, 168 bis 194 KB. Mittlere Abweichung zum PNG höchstens 0,5 von 255 je Farbwert.
- **Verweildauer:** JPG-Pins bleiben 7 Tage über ihren Tag hinaus, auch die Januar-Pins. PNG-Pins fallen wie bisher um Mitternacht heraus, die Sollwerte im Dezember sind unverändert.
- **Höchstens ein neuer Eintrag je Tag:** gilt, solange der Mac täglich läuft. War er mehrere Tage aus, kommen die verpassten JPG-Pins zusammen nach.
- **Kennung:** neu mit `-j1`, damit Pinterest den Eintrag als neu liest. Titel, Text und Ziel sind gleich.

**Einschalten (SW, wenige Minuten):** `python3 -I scripts/mac/pins_jpg.py bauen <Kommentar-ID der Stufe 2> 2026-12-26`, Tests, Commit, danach Mac-Block mit diesem Commit. Der Tag ist immer der Pin von morgen: am 25.12. also der 26.12.

**Tests:** `python3 -I scripts/mac/test_pins_jpg.py`, `test_sw_feed.py`, `test_sw_pins.py`
