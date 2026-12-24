#!/usr/bin/env python3
"""SturmfestWerft: Karussellbilder online stellen, ohne Merge (EIL-SW-IG-SW05-UND-PINS, EIL-SW-SOCIAL-REGELBETRIEB).

  sw_bilder.py pruefen   nur nachsehen, ändert nichts
  sw_bilder.py online    main auf den letzten Bild-Commit vorrücken, dann warten, bis alle Bilder bytegleich online sind

Jeder Bild-Commit hat den Stand davor als einzigen Vorgänger und fügt nur JPEG hinzu (14, dann 25). Jobdateien und Sender bleiben gleich.
Exit: 0 grün, 1 STOPP (main unverändert), 3 main ist vorgerückt, aber die Bilder sind noch nicht alle online."""
import hashlib, subprocess, sys, time, urllib.request
from pathlib import Path

REPO = Path.home() / "sturmfestwerft_social" / "repo"
BASIS = "https://manisch2886.github.io/sturmfestwerft-social/"
KETTE = [("3bfb0e063366c3dad06c778bc4291d14e060c6dd", 0),   # main vor den Bildern
         ("edea9f3fdaeeffe3704e3fd2ed672a326afb21b2", 14),  # SW05, 02.01. und 09.01.
         ("ae0c4b592270959244d2c1f86eee702d97bad2be", 25)]  # Regelbetrieb 25.12. bis 11.01.
KONTROLLE = "ig45/sw01/SW01_licht_1.jpg"
WARTEN, TAKT = 600, 15  # Sekunden: GitHub Pages braucht meist 1 bis 2 Minuten


class Stopp(Exception):
    pass


def git(*a, roh=False):
    r = subprocess.run(["git", "-C", str(REPO), *a], capture_output=True, timeout=120, stdin=subprocess.DEVNULL)
    if r.returncode:
        raise Stopp(f"git {a[0]}: " + (r.stderr.decode(errors="replace").strip().splitlines() or ["Fehler"])[-1][:200])
    return r.stdout if roh else r.stdout.decode().strip()


def main_fern():
    return git("ls-remote", "origin", "refs/heads/main").split("\t")[0]


def soll():
    """{Pfad: sha256} aus den Bild-Commits. Zugleich der Beweis, dass sie nur neue JPEG enthalten."""
    aus = {}
    for (vorher, _), (c, anzahl) in zip(KETTE, KETTE[1:]):
        if git("rev-list", "--parents", "-n", "1", c).split() != [c, vorher]:
            raise Stopp(f"der Bild-Commit {c[:8]} hat einen anderen Vorgänger")
        z = [x.split("\t") for x in git("diff", "--name-status", "--no-renames", vorher, c).splitlines()]
        if len(z) != anzahl or any(a != "A" or not p.startswith("ig45/") or not p.endswith(".jpg") for a, p in z):
            raise Stopp(f"der Bild-Commit {c[:8]} enthält anderes als {anzahl} neue JPEG")
        aus.update({p: hashlib.sha256(git("show", f"{c}:{p}", roh=True)).hexdigest() for _, p in z})
    return aus


def fehlend(s):
    """Bilder, die online fehlen oder abweichen, mit Grund."""
    aus = {}
    for p, h in s.items():
        try:
            with urllib.request.urlopen(BASIS + p, timeout=30) as r:
                if hashlib.sha256(r.read()).hexdigest() != h:
                    aus[p] = "anderer Inhalt"
        except Exception as e:
            aus[p] = str(getattr(e, "code", "") or e)[:80]
    return aus


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("pruefen", "online"):
        print(__doc__)
        return 1
    try:
        s = soll()
        ziel, staende = KETTE[-1][0], [c for c, _ in KETTE]
        print(f"  Bild-Commits bis {ziel[:8]}: {len(s)} neue JPEG, sonst nichts")
        try:  # Kontrolle: ein Bild, das schon lange online ist. Scheitert das, liegt es am Netz oder an Python, nicht an GitHub
            urllib.request.urlopen(BASIS + KONTROLLE, timeout=30).close()
        except Exception as e:
            raise Stopp(f"Abruf von GitHub Pages klappt hier nicht: {e}")
        f = fehlend(s)
        if not f:
            print(f"BILDER GRÜN: {len(s)}/{len(s)} bytegleich online, nichts zu tun")
            return 0
        print(f"  online bytegleich: {len(s) - len(f)}/{len(s)}, erstes fehlendes: {next(iter(f.items()))}")
        ist = main_fern()
        if ist not in staende:
            raise Stopp(f"main steht auf {ist[:8]}, erwartet {staende[0][:8]} oder {staende[-2][:8]}. Bitte an SW melden, nichts erzwingen")
        if sys.argv[1] == "pruefen":
            print("PRÜFUNG GRÜN: " + ("main kann vorrücken" if ist != ziel else "main ist schon vorgerückt") + ", nichts geändert")
            return 0
        if ist != ziel:
            git("push", "origin", f"{ziel}:refs/heads/main")  # ohne --force: GitHub nimmt nur ein echtes Vorrücken an
            if main_fern() != ziel:
                raise Stopp("main steht nach dem Vorrücken nicht auf dem Bild-Commit")
            print(f"  main vorgerückt: {ist[:8]} -> {ziel[:8]}")
    except (Stopp, OSError, subprocess.SubprocessError) as e:
        print(f"STOPP: {e}")
        return 1
    ende = time.monotonic() + WARTEN
    while f and time.monotonic() < ende:
        time.sleep(TAKT)
        f = fehlend(s)
    if f:
        print(f"NOCH NICHT ONLINE: {len(f)} von {len(s)}, z. B. {next(iter(f.items()))}. In 10 Minuten „sw_bilder.py online“ wiederholen")
        return 3
    print(f"BILDER GRÜN: {len(s)}/{len(s)} bytegleich online")
    return 0


if __name__ == "__main__":
    sys.exit(main())
