# AI Worklog – Portable Starter for VS Code (Windows)

## Voraussetzungen

- Windows, Python 3.9+ (mit `py` oder `python` erreichbar).
- Aktuelles VS Code mit lokalem GitHub Copilot Agent und Session Target Copilot. Hooks sind laut VS-Code-Dokumentation Preview; Organisationsrichtlinien können sie deaktivieren.
- Keine Administratorrechte erforderlich. Nicht für WSL, Remote, Container oder Cloud-Sessions konfiguriert.

## Installation

1. ZIP an einem beliebigen dauerhaften lokalen Ort vollständig entpacken (auch Pfade mit Leerzeichen).
2. `install.cmd` ausführen. Es wird nur die Datei `%USERPROFILE%\.copilot\hooks\ai-worklog-portable.json` (bzw. `$COPILOT_HOME\hooks\...`) registriert. Die absoluten Pfade werden automatisch ermittelt. Es werden keine Copilot-Instructions oder anderen Hooks verändert.
3. Einen neuen Copilot-Chat starten und `/hooks` bzw. den Agent Customizations Editor prüfen (User Hooks, Copilot-Harness). Falls nötig VS Code neu laden.
4. Einen Testauftrag z. B. „Analysiere die README für TEST-123“ durchführen. Terminalfreigaben ggf. normal erteilen; keine globalen Freigaben nötig.
5. `%USERPROFILE%\AI-Worklog\daily\YYYY-MM-DD.csv` prüfen; `summary.cmd` starten. Ein Datum kann aus dem Terminal übergeben werden: `summary.cmd 2026-12-01`.

Die separate Datei `config/worklog.instructions.md` wird über den SessionStart-Hook als zusätzlicher Kontext geladen. Keine Änderung an bestehenden globalen oder Projekt-Instructions. Änderungen an dieser Datei gelten für neu gestartete bzw. wiederaufgenommene Sessions, wenn der Hook ausgelöst wird.

## Speicherort

Die CSV-Dateien (UTF-8 BOM, Semikolon), Sessionzustände und Sperrdatei liegen immer unter `%USERPROFILE%\AI-Worklog`, unabhängig vom Installations- und Projektordner. Die Daten bleiben auch nach Deinstallation erhalten. Alle Projekte desselben lokalen Benutzers teilen den Speicherort. Für andere Rechner/Benutzer gibt es keine automatische Synchronisierung.

## Update, Verschieben, Deinstallation

- Nach Verschieben des entpackten Ordners `install.cmd` am neuen Ort erneut ausführen, bevor neue Chats starten. Die Registrierung wird aktualisiert; Daten bleiben bestehen. Keine laufenden Chats währenddessen.
- `uninstall.cmd` entfernt nur den erkennbar eigenen globalen Hook. Danach neue Chats starten. Der entpackte Programmordner kann anschließend gelöscht werden. Daten separat bei Bedarf löschen.
- Falls die alte Starter-Datei `worklog.json` vorhanden ist, bricht der Installer vorsichtshalber ab. Alte Hooks und ggf. alte Worklog-Instructions manuell prüfen und deaktivieren; keine fremden Dateien werden automatisch bearbeitet. Auch andere manuell eingerichtete Worklog-Hooks auf Duplikate prüfen.
- Eine Installation pro Benutzer bzw. COPILOT_HOME. Eine erneute Registrierung ersetzt nur die eigene Hook-Datei.

## Grenzen

Die Hooks messen Zeit zwischen Prompt und AgentStop, nicht tatsächliche menschliche Arbeitszeit. Bei Abbrüchen können Einträge unvollständig bleiben. Die KI ergänzt Metadaten über einen normalen Terminalaufruf; das ist nicht garantiert. Ohne Metadaten bleibt die technisch erfasste Dauer bestehen. Überlappungen werden für die gesamte Tagesdauer vereinigt; einzelne Task-Summen können sich überschneiden. CSV bei paralleler Nutzung nicht in Excel offen halten, falls Excel das Schreiben sperrt. Die Daten können interne Projektnamen und Tätigkeitsbeschreibungen enthalten; lokal schützen und Firmenrichtlinien beachten. Keine Rohprompts werden gespeichert.

Quellen: https://code.visualstudio.com/docs/agent-customization/hooks und https://docs.github.com/en/copilot/reference/hooks-reference

## Version 2 – Diagnose und Status

- Update: laufende Copilot-Aufträge beenden, Paket vollständig in den bisherigen Programmordner entpacken (Programmdateien ersetzen), `install.cmd` erneut ausführen. Bestehende Tagesdaten und andere Copilot-Konfiguration bleiben erhalten.
- Der Installer zeigt Python-Version, Pfade, Schreibrechte, erkannte Dateien, registrierte Events und einen isolierten Selbsttest. Der Selbsttest verwendet ein temporäres Benutzerverzeichnis und erzeugt keine echten Zeiteinträge.
- `status.cmd` zeigt, ob die Registrierung zum aktuellen Programmordner/Python passt, die letzten 25 Zeilen des neuesten Runtime-Logs und die neueste CSV. Es führt zusätzlich den isolierten Selbsttest aus.
- Runtime-Logs liegen unter `%USERPROFILE%\AI-Worklog\logs\YYYY-MM-DD.log` (JSON Lines). Sie enthalten Ereignisnamen, Zeitstempel, gekürzte Session-Hashes, technische Aktivitäts-IDs, Dauer und Fehlerklassen, aber keine Rohprompts, Code, Beschreibungen oder Ergebnisse. Die Logs werden nicht automatisch gelöscht.
- `instructions_loaded` bedeutet, dass das Skript die Instructions erfolgreich ausgegeben hat, nicht dass das Modell sie befolgt hat. `metadata_present: false` bedeutet, dass keine Beschreibung gespeichert wurde.
- Für den Live-Test in VS Code einen neuen Chat mit Session Target **Copilot** (nicht Legacy Local, Claude, Codex oder Cloud) starten, `/hooks` prüfen, einen harmlosen Testauftrag abschicken, dessen Abschluss abwarten und dann `status.cmd` ausführen. Ein angezeigter Hook allein beweist noch keine Ausführung. Wenn kein Runtime-Log erscheint, Hook-Quelle, Berechtigungen, Runtime und eventuelle VS-Code-Fehler prüfen.
- Wenn ein Hook-Prozess gar nicht gestartet werden kann (z. B. Python fehlt), kann er selbst kein Runtime-Log schreiben. Der Installer testet die Skripte direkt, nicht die tatsächliche Ausführung durch Copilot oder PowerShell.
