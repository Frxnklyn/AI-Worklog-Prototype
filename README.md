# AI Worklog v3 – Task & Time Tracking

Ein portables lokales Windows-Werkzeug für den GitHub-Copilot-Harness in VS Code. Python 3.9+ (keine externen Bibliotheken), keine Administratorrechte. Keine VS-Code-Extension enthalten. Die CLI ist als Basis für eine solche Extension gedacht.

## Installation / Update von v1/v2

1. Laufende Copilot-Aufträge beenden. Vorhandenes Worklog-Datenverzeichnis vorsichtshalber sichern.
2. ZIP vollständig an einem beliebigen dauerhaften lokalen Ort entpacken. Empfehlung: neuer eigener Ordner (z.B. `%LOCALAPPDATA%\AI-Worklog-v3`), damit lokal angepasste Programmdateien wie ein eigener HTML-Generator unangetastet bleiben.
3. `install.cmd` starten. Die vorhandene, eindeutig als portable Worklog-Konfiguration erkannte Datei `ai-worklog-portable.json` wird aktualisiert. Andere Hooks und Copilot-Instructions werden nicht bearbeitet. Es wird keine zweite Worklog-Registrierung angelegt. Eine nicht erkannte gleichnamige Datei oder eine alte `worklog.json` stoppt die Installation; manuell prüfen.
4. Neue lokale Copilot-Session mit Session Target **Copilot** starten (nicht Cloud/Legacy Local/anderer Harness). Hook-Liste über `/hooks` bzw. Agent Customizations prüfen. Eine Testaufgabe abschicken.
5. `status.cmd` zeigt Status und Logs, `report.cmd` erstellt und öffnet den aktuellen HTML-Bericht. Für ein bestimmtes Datum im Terminal `report.cmd 2026-12-01` verwenden.

`install.cmd` führt einen isolierten Selbsttest aus und importiert Aufgaben aus vorhandenen Tages-CSV-Dateien. Der Import ist wiederholbar; vorhandene Tages-CSV-Dateien werden dabei nicht verändert. Historische Start-/Endzeiten werden nicht rückwirkend erfunden; der erste/letzte dokumentierte Zeitpunkt ist die einzige Grundlage. Ein alter abgeschlossener KI-Auftrag bedeutet nicht, dass die Aufgabe fachlich abgeschlossen ist. Die Migration erkennt das ursprüngliche semikolongetrennte Worklog-Schema mit `task_id`, `start_time`, `end_time` usw.; ein abweichendes lokales Format muss geprüft werden.

`uninstall.cmd` entfernt ausschließlich die eigene erkannte globale Hook-Datei. Daten bleiben erhalten. Bei einem verschobenen Programmordner erneut `install.cmd` ausführen. Alte Installationen nicht parallel registrieren. Beim SessionStart lädt der Hook `config/worklog.instructions.md` und `config/worklog.tasks.instructions.md`, ohne bestehende Instructions zu bearbeiten.

### Eigene Aufgaben- und Buchungsregeln

Optional `Docs/worklog.rules.md` im Programmordner anlegen. Dort können Nutzer bekannte Aufgaben und ihre Zuordnung pflegen, z. B. „Bei Änderungen am Worklog-Bericht: Buchungsaufgabe `INTERN-42`, Buchungstext `Worklog-Bericht pflegen`“. Die Datei wird in einer neuen Copilot-Session als Kontext geladen; deshalb keine Geheimnisse oder vertraulichen Inhalte eintragen. Git übernimmt aus `Docs` nur den Platzhalter `.gitkeep`. Beim manuellen Übertragen als Ordner oder ZIP `Docs` mitnehmen; eine persönliche Regeldatei nur bei Bedarf separat zur eigenen Installation übertragen.

## Dateien und Datenmodell

Programmdateien (frei wählbarer Pfad):

```
AI-Worklog/
  install.cmd / uninstall.cmd / status.cmd / test.cmd
  report.cmd / task.cmd / activity.cmd
  config/worklog.instructions.md / worklog.tasks.instructions.md
  Docs/                         optionale lokale Regeldatei
  scripts/worklog.py / report.py / setup.py
  tests/smoke.py
  CLI.md
```

Nutzdaten (standardmäßig `%USERPROFILE%\AI-Worklog`):

```
AI-Worklog/
  tasks.csv                  Aufgabenstamm, über mehrere Tage
  daily/YYYY-MM-DD.csv       bisheriges Format: ein KI-Auftrag pro Zeile/Tag
  worktime/YYYY-MM-DD.csv    manuelle Timer und bestätigte Zeitintervalle
  manual-active.json         optional laufender manueller Timer
  sessions/*.json            technischer Zustand der Chat-Aufträge
  reports/YYYY-MM-DD.html    erzeugte Tagesberichte
  logs/YYYY-MM-DD.log        technische Ereignisse
  settings.json              optional, z.B. {"gap_minutes": 10}
  .worklog.lock              gemeinsame Schreibsperre
```

Alle CSV-Dateien verwenden Semikolon und UTF-8 BOM. Aufgaben haben einen stabilen `task_id` (Jira-Key oder LOCAL-ID), Titel, Beschreibung, Projekt, Status, Erfassungsdatum, ersten/letzten Bearbeitungszeitpunkt, explizites Abschlussdatum, optionalen Parent-Task und letztes Ergebnis. Buchungstext und Buchungsaufgabe sind optionale Felder im Aufgabenstamm und stehen im Bericht unter „Alle Aufgaben“. Wenn keine lokale Zuordnung vorliegt, bleiben sie leer. Eine Session kann nacheinander mehrere Aufgaben bearbeiten; verschiedene Sessions können dieselbe Aufgabe bearbeiten. Pro KI-Auftrag wird zunächst nur eine Hauptaufgabe zeitlich erfasst. Eine automatische Aufteilung eines einzelnen Prompts in mehrere fachliche Zeitintervalle ist nicht zuverlässig möglich und daher nicht implementiert. Ohne Annotation und ohne erkennbaren Jira-Key erhält die neue Aufzeichnung eine eigene lokale ID mit dem Kurztitel „KI-Auftrag: Projektname“ (ohne Projektname: „KI-Auftrag“). Der Rohprompt wird nicht als Titel gespeichert.

Der Agent soll auch kurze Rückfragen annotieren und der passenden Aufgabe zuordnen. Eine Aufgabe gilt erst bei klarer Abnahme durch den Nutzer als abgeschlossen, nicht schon nach der Lieferung. Wenn die Arbeit an derselben Aufgabe tatsächlich weitergeht, wird ihre ID wieder auf „In Bearbeitung“ gesetzt; reine Rückfragen ändern den Abschluss nicht.

## Nutzung im Terminal

Im entpackten Programmordner (PowerShell):

```powershell
.\task.cmd list
.\task.cmd create LOCAL-TEST --title "Implementierung testen" --project GenAI
.\task.cmd start LOCAL-TEST --kind THINKING
.\task.cmd switch LOCAL-TEST --kind TESTING --description "Manuelle Tests"
.\task.cmd pause
.\task.cmd resume LOCAL-TEST --kind TESTING
.\task.cmd complete LOCAL-TEST
.\report.cmd
```

Der Timer läuft auch ohne KI; vor einer Pause oder Feierabend anhalten. Nur ein manueller Timer pro Benutzer ist gleichzeitig aktiv. Ein laufender Timer wird im Bericht angezeigt, aber erst nach Pause/Abschluss in die Bilanz eingerechnet. `task switch` beendet den alten Timer und startet den neuen. `task complete ID` ist ein expliziter fachlicher Abschluss. `task set-status ID testing` setzt den Status separat.

Nachträglich bestätigte Zeiten (Datum/Zeit an tatsächliche Arbeit anpassen):

```powershell
.\activity.cmd LOCAL-TEST --start-time "2026-12-01T10:00:00+01:00" --end-time "2026-12-01T10:15:00+01:00" --kind TESTING --description "Manuell getestet"
```

Keine zukünftigen oder negativen Intervalle. Die CLI kann zusätzlich direkt aus einer Extension gestartet werden; siehe `CLI.md`.

## Bericht und Zeiterfassung

- Blaue Zeitintervalle: KI-Auftragslaufzeit (Prompt bis AgentStop, nicht reine Modellrechenzeit).
- Grüne Intervalle: manuell bestätigt.
- Ocker: unbestätigte Zwischenzeit, nur geschätzt. Standard maximal 10 Minuten zwischen unmittelbar aufeinanderfolgenden KI-Aufträgen derselben Aufgabe, sofern kein anderes dokumentiertes Intervall in der Lücke liegt. Wird ein manueller Timer geführt, werden betroffene spätere Lücken vorsichtshalber nicht geschätzt. Schätzungen werden beim Bericht berechnet, nicht als Fakten gespeichert.
- Tagesbilanz ohne doppelte Zeit bei parallelen Aufgaben; Summe pro Aufgabe kann sich zwischen Aufgaben überschneiden. Zeitarten können sich ebenfalls überschneiden (z.B. manuell testen während KI läuft). Gesamtzeit wird als Vereinigungsmenge berechnet.
- HTML zeigt den gesamten Tag, einen Zoom auf den belegten Zeitraum, Start/Ende je Aufgabe und Aktivität, den aktuellen tagesübergreifenden Aufgabenstatus und unvollständige Einträge. Keine unbekannte Zeit wird als Arbeitszeit ausgegeben.
- `report.cmd --gap-minutes 0` deaktiviert Schätzungen für einen Bericht; persistent `settings.json` im Datenverzeichnis mit `{"gap_minutes":0}` anlegen.
- Der Tagesbericht ist ein statischer Snapshot. Zum Aktualisieren erneut `report.cmd` ausführen.

## Grenzen / Datenschutz / Betrieb

Die Skripte wurden in einer isolierten Linux-Testumgebung mit simulierten Copilot-Ereignissen geprüft. Windows-Batchdateien, echte PowerShell-Aufrufe und die Live-Ausführung von Copilot-Hooks sind noch nicht getestet. Organisationsrichtlinien können Hooks/Terminalzugriff einschränken. Der Agent kann eine Annotation vergessen; es bleibt dann eine technische Aktivität ohne fachliche Beschreibung. Unterbrochene Aufträge können unvollständig bleiben. Denken, Lesen und manuelles Testen werden nicht ohne Benutzereingabe als gesicherte Arbeitszeit erfasst. Bei geöffnetem Excel kann die CSV gesperrt sein. Die Dateisperre schützt kooperierende Worklog-Prozesse auf dem lokalen Rechner; keine Datenbanktransaktion über mehrere Dateien, keine automatische Wiederherstellung nach jedem Prozessabbruch, keine Mehrrechner-Synchronisation. CSV-Dateien nicht parallel manuell bearbeiten. Logs und CSV enthalten interne Metadaten; lokale Firmenrichtlinien beachten. Rohprompts werden nicht gespeichert, aus ihnen wird ggf. ein Jira-Key extrahiert. Keine externe Übertragung, keine zusätzlichen KI-APIs.

Quellen: https://code.visualstudio.com/docs/agent-customization/hooks und https://docs.github.com/en/copilot/reference/hooks-reference
