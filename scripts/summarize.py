"""Local daily worklog summary (terminal or standalone HTML). Python 3.9+."""
import argparse
import csv
import html
import shutil
import sys
import textwrap
import webbrowser
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

ROOT = Path.home() / 'AI-Worklog'


def duration(seconds):
    n = max(0, round(seconds))
    return f'{n // 3600:02d}:{n % 3600 // 60:02d}:{n % 60:02d}'


def union(intervals):
    total, end = 0, None
    for a, b in sorted(intervals):
        total += max(0, b - (max(a, end) if end is not None else a))
        end = max(b, end) if end is not None else b
    return total


def stamp(value):
    try:
        return datetime.fromisoformat(value).timestamp() if value else None
    except (ValueError, TypeError, OverflowError):
        return None


def clock(value):
    try:
        dt = datetime.fromisoformat(value)
        return dt.astimezone().strftime('%H:%M:%S')
    except (ValueError, TypeError, OverflowError):
        return 'unbekannt'


def clean(value):
    # Avoid console control sequences and accidental layout corruption.
    return ' '.join(''.join(c if c.isprintable() else ' ' for c in (value or '')).split())


def load(day):
    file = ROOT / 'daily' / (day.isoformat() + '.csv')
    if not file.exists():
        return None, []
    with file.open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f, delimiter=';')
        required = {'task_id', 'task_name', 'start_time', 'end_time', 'description', 'result', 'status'}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError('CSV-Format nicht erkannt: ' + str(file))
        groups = defaultdict(list)
        for row in reader:
            if None in row or any(v is None for v in row.values()):
                raise ValueError('Unvollständige CSV-Zeile. Bitte nach Ende der laufenden Schreibvorgänge erneut versuchen.')
            a, b = stamp(row['start_time']), stamp(row['end_time'])
            valid = a is not None and b is not None and b >= a
            row['_interval'] = (a, b) if valid else None
            groups[clean(row['task_id']) or 'OHNE-ID'].append(row)
    tasks = []
    for key, entries in groups.items():
        entries.sort(key=lambda r: stamp(r['start_time']) if stamp(r['start_time']) is not None else float('inf'))
        intervals = [r['_interval'] for r in entries if r['_interval'] is not None]
        tasks.append(dict(id=key, name=next((clean(r['task_name']) for r in reversed(entries) if clean(r['task_name'])), 'Ohne Bezeichnung'), entries=entries, intervals=intervals, seconds=union(intervals), projects=sorted({clean(r.get('project')) for r in entries if clean(r.get('project'))})))
    tasks.sort(key=lambda t: min((stamp(r['start_time']) for r in t['entries'] if stamp(r['start_time']) is not None), default=float('inf')))
    return file, tasks


def totals(tasks):
    rows = [r for t in tasks for r in t['entries']]
    return dict(elapsed=union([i for t in tasks for i in t['intervals']]), task_sum=sum(t['seconds'] for t in tasks), count=len(rows), incomplete=sum(r['_interval'] is None or r['status'] != 'completed' for r in rows))


def entry_status(r):
    status = r['status']
    if r['_interval'] is None or status == 'incomplete':
        return 'Unvollständig'
    return {'completed': 'Abgeschlossen', 'failed': 'Fehlgeschlagen', 'aborted': 'Abgebrochen'}.get(status, clean(status) or 'Unbekannt')


def interval_label(r):
    return clock(r['start_time']) + ' - ' + (clock(r['end_time']) if r['end_time'] else 'offen')


def entry_duration(r):
    return duration(r['_interval'][1] - r['_interval'][0]) if r['_interval'] else 'nicht messbar'


def terminal(day, file, tasks):
    w = max(44, min(100, shutil.get_terminal_size((100, 24)).columns - 1))
    line = '=' * w
    thin = '-' * w
    m = totals(tasks)
    def out(value, indent=''):
        print(textwrap.fill(value, width=w, initial_indent=indent, subsequent_indent=indent, break_long_words=True, break_on_hyphens=False))
    print('\n' + line)
    print('AI WORKLOG | TAGESÜBERSICHT')
    print(day.strftime('%d.%m.%Y'))
    print(line)
    print(f'  Erfasste Zeit     : {duration(m["elapsed"])}')
    print(f'  Aufgaben          : {len(tasks)}')
    print(f'  Aktivitäten       : {m["count"]}')
    print(f'  Nicht abgeschlossen / ohne Zeit: {m["incomplete"]}')
    if not tasks:
        print('\nKeine gespeicherten Tätigkeiten für diesen Tag.')
    for n, t in enumerate(tasks, 1):
        print('\n' + thin)
        out(f'{n:02d} | {t["name"]}')
        out(f'ID: {t["id"]}', '  ')
        if t['projects']:
            out('Projekt: ' + ', '.join(t['projects']), '  ')
        print(f'  Dauer: {duration(t["seconds"])} | Aktivitäten: {len(t["entries"])}')
        for r in t['entries']:
            print()
            out(f'{interval_label(r)} | {entry_duration(r)} | {entry_status(r)}', '  ')
            if clean(r.get('activity_type')):
                out('Art: ' + clean(r['activity_type']), '    ')
            out('Tätigkeit: ' + (clean(r['description']) or 'Keine Beschreibung gespeichert'), '    ')
            if clean(r['result']):
                out('Ergebnis:  ' + clean(r['result']), '    ')
    print('\n' + line)
    print('TAGESBILANZ')
    print(f'  Summe je Aufgabe  : {duration(m["task_sum"])}')
    print(f'  Überschneidungen  : {duration(m["task_sum"] - m["elapsed"])}')
    print(f'  Gesamt (bereinigt): {duration(m["elapsed"])}')
    print(line)
    out('Erfasst wird die Copilot-Auftragslaufzeit, nicht die tatsächliche menschliche Arbeitszeit.')
    if m['incomplete']:
        out('Fehlende oder ungültige Zeitintervalle werden nicht mitgerechnet.')
    out('CSV: ' + (str(file) if file else 'Noch keine Tagesdatei vorhanden'))
    print()


CSS = '''
:root {color-scheme:light; --ink:#19283b; --muted:#52647b; --line:#dae3ed; --accent:#176567}
*{box-sizing:border-box}body{margin:0;background:#f2f5f8;color:var(--ink);font:15px/1.6 system-ui,Segoe UI,sans-serif}
main{max-width:1060px;margin:auto;padding:40px 24px}header{border-bottom:1px solid var(--line);padding-bottom:22px;margin-bottom:24px}
.eyebrow{font-size:12px;letter-spacing:.14em;font-weight:700;color:var(--accent);text-transform:uppercase}h1{font-size:36px;line-height:1.15;margin:6px 0}h2{font-size:20px;margin:0;line-height:1.4;overflow-wrap:anywhere}p{margin:6px 0}.muted{color:var(--muted)}
.metrics{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:24px 0 32px}.metric,article,.balance{background:white;border:1px solid var(--line);border-radius:12px;padding:20px}.metric strong{display:block;font-size:26px;font-variant-numeric:tabular-nums;line-height:1.2}.metric span{display:block;margin-top:8px;font-size:13px;color:var(--muted)}
article{margin:16px 0;padding:24px}.taskhead{display:flex;justify-content:space-between;align-items:flex-start;gap:16px;flex-wrap:wrap}.time{font-size:24px;font-weight:700;font-variant-numeric:tabular-nums;white-space:nowrap;color:var(--accent)}.meta{font-size:13px;color:var(--muted);overflow-wrap:anywhere}
.activity{padding:16px 0 3px;border-top:1px solid var(--line);margin-top:16px}.activityhead{display:flex;flex-wrap:wrap;gap:10px 18px;font-size:13px;font-weight:600;color:var(--muted)}.activity p{overflow-wrap:anywhere}.status{font-weight:500}.warning{color:#925115}.balance{margin-top:32px}.balance dl{margin:12px 0 0}.balance dl div{display:flex;justify-content:space-between;gap:16px;padding:8px 0;border-bottom:1px solid var(--line)}.balance dd{margin:0;font-variant-numeric:tabular-nums}.balance dl div:last-child{border:0;font-weight:700}.note{font-size:13px;color:var(--muted);margin:18px 0;overflow-wrap:anywhere}button{font:inherit;border:1px solid var(--line);background:white;border-radius:8px;padding:8px 14px;cursor:pointer}header .top{display:flex;justify-content:space-between;align-items:center;gap:12px}
@media(max-width:700px){main{padding:20px 14px}.metrics{grid-template-columns:repeat(2,minmax(0,1fr))}h1{font-size:30px}.metric strong{font-size:22px}article{padding:16px}}
@media print{body{background:white}main{padding:0;max-width:none}button{display:none}.activity,.metric,.balance{break-inside:avoid}article{border-color:#aaa}.metrics{gap:6px}h1{font-size:26px}}
'''


def report(day, file, tasks):
    esc = lambda v: html.escape(str(v), quote=True)
    m = totals(tasks)
    parts = ['<!doctype html><html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>AI Worklog | ' + day.isoformat() + '</title><style>' + CSS + '</style></head><body><main>', '<header><div class="top"><span class="eyebrow">AI Worklog / Tagesbericht</span><button onclick="window.print()">Drucken / PDF</button></div><h1>' + day.strftime('%d.%m.%Y') + '</h1><p class="muted">Aufgaben und dokumentierte Copilot-Aktivitäten</p></header><section class="metrics" aria-label="Kennzahlen">']
    for label, val in [('Erfasste Zeit (bereinigt)', duration(m['elapsed'])), ('Aufgaben', len(tasks)), ('Aktivitäten', m['count']), ('Nicht abgeschlossen / ohne Zeit', m['incomplete'])]:
        parts.append(f'<div class="metric"><strong>{esc(val)}</strong><span>{esc(label)}</span></div>')
    parts.append('</section><div class="eyebrow">Aufgaben im Detail</div>')
    if not tasks:
        parts.append('<p>Keine gespeicherten Tätigkeiten für diesen Tag.</p>')
    for n,t in enumerate(tasks,1):
        parts.append(f'<article><div class="taskhead"><div><div class="meta">{n:02d} / {esc(t["id"])}</div><h2>{esc(t["name"])}</h2><p class="meta">{esc(", ".join(t["projects"]))} &middot; {len(t["entries"])} Aktivität(en)</p></div><div class="time">{duration(t["seconds"])}</div></div>')
        for r in t['entries']:
            cls = 'status' if entry_status(r) == 'Abgeschlossen' else 'status warning'
            parts.append(f'<section class="activity"><div class="activityhead"><span>{esc(interval_label(r))}</span><span>{esc(entry_duration(r))}</span><span class="{cls}">{esc(entry_status(r))}</span></div>')
            if clean(r.get('activity_type')):
                parts.append(f'<p class="meta">{esc(clean(r["activity_type"]))}</p>')
            parts.append(f'<p><strong>Tätigkeit:</strong> {esc(clean(r["description"]) or "Keine Beschreibung gespeichert")}</p>')
            if clean(r['result']):
                parts.append(f'<p><strong>Ergebnis:</strong> {esc(clean(r["result"]))}</p>')
            parts.append('</section>')
        parts.append('</article>')
    parts.append('<section class="balance"><h2>Tagesbilanz</h2><dl>')
    for label, val in [('Summe je Aufgabe',m['task_sum']),('Abzug für Überschneidungen',m['task_sum']-m['elapsed']),('Gesamtdauer ohne Überschneidungen',m['elapsed'])]:
        parts.append(f'<div><dt>{esc(label)}</dt><dd>{duration(val)}</dd></div>')
    parts.append('</dl><p class="note">Erfasst wird die Copilot-Auftragslaufzeit, nicht die tatsächliche menschliche Arbeitszeit. Fehlende oder ungültige Zeitintervalle werden nicht mitgerechnet.</p></section>')
    parts.append('<p class="note">CSV-Quelle: ' + esc(file if file else 'Noch keine Tagesdatei vorhanden') + '</p></main></body></html>')
    target = ROOT / 'reports' / (day.isoformat() + '.html')
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(''.join(parts), encoding='utf-8')
    return target


def main():
    p = argparse.ArgumentParser(description='AI Worklog – Tagesübersicht')
    p.add_argument('day', nargs='?', default=date.today().isoformat(), help='YYYY-MM-DD (Standard: heute)')
    p.add_argument('--html', action='store_true', help='HTML-Bericht erstellen und im Browser öffnen')
    p.add_argument('--no-open', action='store_true', help='HTML-Bericht nur erstellen')
    args = p.parse_args()
    try:
        day = date.fromisoformat(args.day)
        file, tasks = load(day)
        if args.html:
            target = report(day, file, tasks)
            print('HTML-Bericht erstellt: ' + str(target))
            if not args.no_open and not webbrowser.open(target.resolve().as_uri()):
                print('Browser konnte nicht automatisch geöffnet werden. Bitte die Datei manuell öffnen.')
        else:
            terminal(day, file, tasks)
    except (OSError, ValueError, csv.Error) as exc:
        print('Auswertung fehlgeschlagen: ' + str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    # On a redirected stream with a legacy encoding, replace unsupported glyphs.
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(errors='replace')
    sys.exit(main())
