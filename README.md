# Open Beauty Knowledge

Eine deutschsprachige Bibliothek von [Mary4Beauty aus Fellbach](https://mary4.beauty/about-us) für alle, die sich auf ein Gespräch über kosmetische Hautpflege vorbereiten möchten. Die Fragen im ersten Kapitel können Sie ausdrucken und zum Termin mitnehmen.

**[Bibliothek öffnen](https://mary4beauty.github.io/open-beauty-knowledge/)** · [HTML für unterwegs speichern](https://raw.githubusercontent.com/Mary4Beauty/open-beauty-knowledge/main/docs/index.html) · [AI Skill als ZIP](https://mary4beauty.github.io/open-beauty-knowledge/skill.zip)

## Lesen

- [Der erste Besuch im Kosmetikstudio](skills/mary4beauty-open-beauty-knowledge/references/start.md)
- [Was die Hautbarriere leistet](skills/mary4beauty-open-beauty-knowledge/references/barriere.md)
- [Aquafacial und Hydrodermabrasion](skills/mary4beauty-open-beauty-knowledge/references/aqua.md)
- [Mechanisches Microneedling](skills/mary4beauty-open-beauty-knowledge/references/micro.md)
- [Aquafacial oder Microneedling?](skills/mary4beauty-open-beauty-knowledge/references/vergleich.md)
- [Nach dem Besuch](skills/mary4beauty-open-beauty-knowledge/references/nachher.md)

Für die Offline-Nutzung [docs/index.html](docs/index.html) als Datei herunterladen und im Browser öffnen. Suche und Texte funktionieren lokal. Externe Quellen benötigen eine Internetverbindung.

## Installation

Der [Skill](skills/mary4beauty-open-beauty-knowledge/SKILL.md) enthält die Kapitel mit Quellen und Anweisungen für Antworten in der Sprache der fragenden Person. Er enthält keine ausführbaren Programme.

1. [ZIP herunterladen](https://github.com/Mary4Beauty/open-beauty-knowledge/raw/refs/heads/main/docs/skill.zip) und entpacken.
2. Für Codex den vollständigen Ordner `mary4beauty-open-beauty-knowledge` in das Verzeichnis `.agents/skills/` des gewünschten Projekts kopieren. Die Datei `SKILL.md` muss direkt im kopierten Ordner liegen.
3. Das Projekt neu öffnen und den Skill aufrufen, zum Beispiel mit `$mary4beauty-open-beauty-knowledge Was unterscheidet Aquafacial und Microneedling? Bitte nenne die Kapitel und die Ausgabe.`
4. Zum Aktualisieren die bisherige Kopie durch die neue Ausgabe ersetzen. Zum Entfernen nur diesen Skill-Ordner löschen.

Der Download ist kostenlos. Für die verwendete KI gelten die Bedingungen des jeweiligen Anbieters.

## Redaktion und Grenzen

Mary4Beauty bietet die beschriebenen Leistungen selbst an. Die Sammlung wurde mit KI-Unterstützung auf Grundlage der jeweils verlinkten öffentlichen Informationen erstellt. Sie ersetzt keine medizinische Beratung. Bitte nennen Sie bei Korrekturen die Ausgabe und die betroffene Stelle. Veröffentlichen Sie keine Gesundheitsdaten in GitHub Issues.

## Pflege der Bibliothek

1. Texte, Quellen, Verweise, Versionsnummer und Datum in [chapters.json](chapters.json) aktualisieren. Neue Kapitel auch oben verlinken.
2. Bei Bedarf [Leselayout](reader.html) oder [Skill-Anweisungen](skills/mary4beauty-open-beauty-knowledge/SKILL.md) ändern.
3. Mit Python ab 3.10 im Projektordner `python3 build.py` und danach `python3 build.py --check` ausführen. Die generierten Kapitel, HTML und ZIP zusammen prüfen. Bei entfernten Kapiteln die als veraltet gemeldeten Referenzen prüfen und aus dem Paket nehmen.
4. Nur freigegebene Inhalte und die dazugehörigen Ausgabedateien gemeinsam auf `main` übernehmen. GitHub Pages verwendet `/docs`. Die HTML-Datei und das ZIP stammen aus derselben Ausgabe.

[MIT-Lizenz](LICENSE) · [Impressum](https://mary4.beauty/impressum) · [Datenschutz](https://mary4.beauty/datenschutzerklarung)
