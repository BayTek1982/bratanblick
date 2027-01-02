"""Baut lives.html, die öffentliche Lese-Seite zu den Lives.

Aufruf:  python werkzeug/lives.py   (nur am PC, braucht den Nachbarordner bratan-lives)
Die Texte kommen unverändert aus ../bratan-lives/*.md. Nur was nicht öffentlich
gehört, wird ersetzt. Bleibt so etwas übrig, bricht das Skript ab.
Aus ../bratan-lives/privat kommen die neueren Lives und Nachtrag.md dazu (gekürzt).
"""
import html
import importlib.util
import json
import re
import sys
from pathlib import Path

BLICK = Path(__file__).resolve().parent.parent
LIVES = BLICK.parent / "bratan-lives"

spec = importlib.util.spec_from_file_location("seite", LIVES / "werkzeug" / "seite.py")
seite = importlib.util.module_from_spec(spec)
spec.loader.exec_module(seite)

# Was ersetzt wird und wegbleibt, steht nur am PC: Dieses Skript liegt in einer öffentlichen Ablage.
regeln = json.loads((LIVES / "privat" / "regeln.json").read_text(encoding="utf-8"))
ERSETZEN, WEG = regeln["ersetzen"], regeln["weg"]  # WEG: ganze Punkte in Teil B
VERBOTEN = re.compile(regeln["verboten"], re.I)

lives = sorted((p for o in (LIVES, LIVES / "privat") for p in o.glob("*-erklaert.md") if seite.kennung(p.name)),
               key=lambda p: p.name, reverse=True)
ansichten = [("uebersicht", "Übersicht", LIVES / "Uebersicht.md")]
ansichten += [(seite.kennung(p.name), seite.reiter_name(seite.kennung(p.name)), p) for p in lives]

texte = {k: p.read_text(encoding="utf-8") for k, _, p in ansichten}

# Nachträge oben in die Übersicht, der neueste zuerst.
nachtrag = (LIVES / "privat" / "Nachtrag.md").read_text(encoding="utf-8")
teile = [t.strip() for t in re.split(r"^---$", nachtrag, flags=re.M) if t.strip()]
kopf, rest = texte["uebersicht"].split("\n", 1)
texte["uebersicht"] = kopf + "\n\n" + "".join(t + "\n\n---\n\n" for t in reversed(teile)) + rest.lstrip("\n")

for k, titel in WEG:
    texte[k], n = re.subn(r"^### \d+\. %s\n.*?(?=^### |\Z)" % re.escape(titel), "", texte[k], flags=re.M | re.S)
    if n != 1:
        sys.exit("Abbruch: Abschnitt „%s“ in %s nicht gefunden." % (titel, k))
    nr = iter(range(1, 99))
    texte[k] = re.sub(r"^### \d+\.", lambda m: "### %d." % next(nr), texte[k], flags=re.M)

for alt, neu in ERSETZEN:
    if not any(alt in t for t in texte.values()):
        print("Hinweis: Ersetzung nicht mehr gebraucht:", alt.strip()[:60])
    texte = {k: t.replace(alt, neu) for k, t in texte.items()}

# Der Kraken-Satz in der Übersicht zählt nicht mit; hier nach der Tabelle in Abschnitt 4 zählen.
def anzahl(zeile):
    treffer = [z for z in texte["uebersicht"].splitlines() if z.startswith("| " + zeile + " |")]
    return sum(c == "✔" for c in seite.zellen(treffer[0]))


texte["uebersicht"], n = re.subn(
    r"In \w+ Lives sagt er „ich bewerbe keine Börse“, wirbt aber in allen \w+ für Kraken",
    "In %d Lives sagt er „ich bewerbe keine Börse“, wirbt aber in %d von %d für Kraken"
    % (anzahl("„Ich bewerbe keine Börse“"), anzahl("Werbung Kraken"), sum("wolf" not in p.name for p in LIVES.glob("*-erklaert.md"))),
    texte["uebersicht"])
if not n:
    print("Hinweis: Kraken-Satz nicht gefunden, bitte Zahlen von Hand prüfen.")

funde = [(k, z) for k, t in texte.items() for z in t.splitlines() if VERBOTEN.search(z)]
if funde:
    for k, z in funde:
        print("NICHT ÖFFENTLICH:", k, "|", z[:200])
    sys.exit("Abbruch: Diese Stellen erst in ERSETZEN klären.")

reiter = "".join('<a href="#%s">%s</a>' % (k, html.escape(n)) for k, n, _ in ansichten)
inhalt = ""
for nr, (k, _, _) in enumerate(ansichten):
    inhalt += '<section id="%s"%s>\n%s\n</section>\n' % (k, " hidden" if nr else "", seite.wandeln(texte[k]))

vorlage = (BLICK / "werkzeug" / "lives-vorlage.html").read_text(encoding="utf-8")
fertig = vorlage.replace("__REITER__", reiter).replace("__INHALT__", inhalt)
(BLICK / "lives.html").write_text(fertig, encoding="utf-8", newline="\n")
print(len(ansichten), "Ansichten,", len(fertig) // 1024, "KB -> lives.html")
