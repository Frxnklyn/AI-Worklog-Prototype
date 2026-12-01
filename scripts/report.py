"""Generate daily HTML or JSON; no external libraries or network."""
import argparse
import html
import json
import webbrowser
from datetime import date, datetime, timedelta
from pathlib import Path
import worklog as w

def union(intervals):
    out=[]
    for a,b in sorted(intervals):
        if b<=a: continue
        if out and a<=out[-1][1]: out[-1]=(out[-1][0],max(b,out[-1][1]))
        else: out.append((a,b))
    return out

def total(intervals): return round(sum(b-a for a,b in union(intervals)))
def subtract(interval, others):
    a,b=interval; pos=a; out=[]
    for x,y in union(others):
        if y<=pos or x>=b: continue
        if x>pos: out.append((pos,min(x,b)))
        pos=max(pos,y)
        if pos>=b: break
    if pos<b: out.append((pos,b))
    return out

def fmt(s):
    s=max(0,int(s)); return f'{s//3600:02d}:{s%3600//60:02d}:{s%60:02d}'
def time(s): return w.local(s).strftime('%H:%M:%S')
def stamp(s):
    if not s: return '—'
    try: return w.local(w.parse(s)).strftime('%d.%m.%Y %H:%M:%S')
    except (ValueError,TypeError): return '—'

def build(day,gap_minutes):
    day0=datetime.combine(day,datetime.min.time()).timestamp(); day1=datetime.combine(day+timedelta(days=1),datetime.min.time()).timestamp()
    with w.lock():
        tasks=w.task_rows(); ai=w.read_csv(w.DAILY/(day.isoformat()+'.csv')); manual=w.read_csv(w.WORKTIME/(day.isoformat()+'.csv')); active=w.load_json(w.MANUAL)
    activities=[]; incomplete=[]
    for source, rows in [('ai',ai),('manual',manual)]:
        for r in rows:
            key=(r.get('task_id') or 'UNASSIGNED').upper()
            if key not in tasks: tasks[key]={'task_id':key,'title':r.get('task_name') or key,'project':r.get('project',''),'status':'unknown'}
            v=dict(task_id=key,source=source,kind=r.get('activity_type') or 'Unclassified',description=r.get('description',''),result=r.get('result',''),session_id=r.get('session_id',''),status=r.get('status',''),start_time=r.get('start_time',''),end_time=r.get('end_time',''))
            try:
                a,b=w.parse(v['start_time']),w.parse(v['end_time'])
                if b<a or a>=day1 or b<day0 or v['status']=='incomplete': raise ValueError()
                a,b=max(a,day0),min(b,day1); v.update(start=a,end=b,start_time=w.iso(a),end_time=w.iso(b),duration_seconds=round(b-a)); activities.append(v)
            except (ValueError,TypeError,KeyError): incomplete.append(v)
    ai_acts=sorted([v for v in activities if v['source']=='ai'],key=lambda v:v['start'])
    observed=[(v['start'],v['end']) for v in activities]
    estimates=[]
    # Only adjacent AI activities of the same task, no conflicting observed work in the gap.
    for left,right in zip(ai_acts,ai_acts[1:]):
        a,b=left['end'],right['start']
        if left['task_id']!=right['task_id'] or not 0<b-a<=gap_minutes*60: continue
        if any(x<b and y>a for x,y in observed): continue
        if active and active['start']<b: continue
        estimates.append(dict(task_id=left['task_id'],source='estimated',kind='UNCLASSIFIED_GAP',description='Zwischen zwei KI-Aufträgen derselben Aufgabe; Tätigkeit nicht bestätigt.',result='',session_id='',status='estimated',start=a,end=b,start_time=w.iso(a),end_time=w.iso(b),duration_seconds=round(b-a)))
    activities+=estimates; activities.sort(key=lambda v:(v['start'],v['end']))
    relevant=set(v['task_id'] for v in activities+incomplete)
    if active and active['start']<day1 and w.now()>=day0: relevant.add(active['task_id'])
    def duration(vs,source=None): return total([(v['start'],v['end']) for v in vs if source is None or v['source']==source])
    summaries=[]
    for key in sorted(relevant,key=lambda k:min([v['start'] for v in activities if v['task_id']==k] or [day1])):
        vs=[v for v in activities if v['task_id']==key]; missing=[v for v in incomplete if v['task_id']==key]
        task=tasks.get(key,{'task_id':key,'title':key,'status':'unknown'})
        summaries.append(dict(task=task,activities=vs,incomplete=missing,first_today=w.iso(min(v['start'] for v in vs)) if vs else '',last_today=w.iso(max(v['end'] for v in vs)) if vs else '',ai_seconds=duration(vs,'ai'),manual_seconds=duration(vs,'manual'),estimated_seconds=duration(vs,'estimated'),union_seconds=duration(vs)))
    return dict(schema_version=1,date=day.isoformat(),gap_minutes=gap_minutes,day_start=day0,day_end=day1,tasks=summaries,task_registry=list(tasks.values()),active_manual=active or None,metrics=dict(ai_seconds=duration(activities,'ai'),manual_seconds=duration(activities,'manual'),estimated_seconds=duration(activities,'estimated'),observed_union_seconds=duration([v for v in activities if v['source']!='estimated']),union_seconds=duration(activities),task_sum_seconds=sum(s['union_seconds'] for s in summaries),tasks=len(summaries),activities=len(activities),incomplete=len(incomplete)))

CSS='''*{box-sizing:border-box}body{margin:0;background:#f2f5f8;color:#19283b;font:15px/1.55 system-ui,Segoe UI,sans-serif}main{max-width:1180px;margin:auto;padding:32px 24px}h1{font-size:34px;margin:6px 0}h2{font-size:21px;margin:0 0 12px}h3{margin:0;font-size:18px}p{margin:5px 0}.muted{color:#52647b;font-size:13px}.eyebrow{font-size:12px;letter-spacing:.13em;font-weight:700;color:#176567;text-transform:uppercase}.top{display:flex;justify-content:space-between;align-items:center;gap:12px}button{background:white;border:1px solid #dae3ed;border-radius:8px;padding:8px 14px;cursor:pointer;font:inherit}.metrics{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:22px 0}.metric,section.panel,article{background:white;border:1px solid #dae3ed;border-radius:12px;padding:20px;margin-bottom:16px}.metric strong{display:block;font-size:25px;font-variant-numeric:tabular-nums}.metric span{font-size:13px;color:#52647b}.metric{margin:0}.scroll{overflow-x:auto}.timeline{display:block;width:100%;min-width:650px}.legend{display:flex;gap:16px;flex-wrap:wrap;font-size:13px;margin:8px 0}.dot{display:inline-block;width:11px;height:11px;border-radius:2px;margin-right:5px}.head{display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap}.time{font-size:24px;color:#176567;font-weight:700}.facts{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin:14px 0}.facts strong{display:block;font-size:14px;overflow-wrap:anywhere}table{border-collapse:collapse;width:100%;font-size:13px}th,td{text-align:left;padding:9px 10px;border-bottom:1px solid #dae3ed;vertical-align:top;overflow-wrap:anywhere}th{color:#52647b;font-weight:600}td.nowrap{white-space:nowrap}.warning{color:#925115}details{margin-top:12px}summary{cursor:pointer;color:#176567;font-weight:600}footer{font-size:12px;color:#52647b} @media(max-width:750px){main{padding:18px 12px}.metrics,.facts{grid-template-columns:repeat(2,minmax(0,1fr))}}@media print{body{background:white}main{max-width:none;padding:0}button{display:none}.metric{break-inside:avoid}article{break-inside:auto}.timeline{min-width:0}details{display:block}}'''
COLORS={'ai':'#3978b6','manual':'#148578','estimated':'#c48b2d'}
LABELS={'ai':'KI-Auftrag','manual':'Manuell bestätigt','estimated':'Geschätzt'}
STATUS={'unknown':'Unbekannt','open':'Offen','in_progress':'In Bearbeitung','testing':'Testing','paused':'Pausiert','completed':'Abgeschlossen'}
def esc(s): return html.escape(str(s or ''),quote=True)
def timeline(report,detail=False):
    rows=report['tasks']; allv=[v for r in rows for v in r['activities']]
    if not allv: return '<p class="muted">Keine abgeschlossenen Zeitintervalle vorhanden.</p>'
    day0,day1=report['day_start'],report['day_end']
    # Overview always uses full day, detail zoom fits the documented range.
    lo,hi=day0,day1
    if detail:
        lo=max(day0,min(v['start'] for v in allv)-30); hi=min(day1,max(v['end'] for v in allv)+30)
        if hi-lo<60: hi=min(day1,lo+60)
    left,width=235,815; height=44+max(1,len(rows))*48
    def px(t):return left+(t-lo)/(hi-lo)*width
    bits=[f'<svg class="timeline" viewBox="0 0 1070 {height}" role="img" aria-label="Zeitstrahl nach Aufgaben">']
    for i in range(7 if detail else 13):
        t=lo+(hi-lo)*i/(6 if detail else 12); x=px(t); label='24:00' if not detail and i==12 else w.local(t).strftime('%H:%M:%S' if detail and hi-lo<3600 else '%H:%M')
        bits.append(f'<line x1="{x:.2f}" y1="24" x2="{x:.2f}" y2="{height-4}" stroke="#dae3ed"/><text x="{x:.2f}" y="15" text-anchor="middle" font-size="11" fill="#52647b">{label}</text>')
    for i,r in enumerate(rows):
        y=33+i*48; title=r['task'].get('title') or r['task']['task_id']; short=title[:30]+('…' if len(title)>30 else '')
        bits.append(f'<text x="4" y="{y+18}" font-size="12" fill="#19283b"><title>{esc(title)}</title>{esc(short)}</text>')
        for v in r['activities']:
            a,b=px(v['start']),px(v['end']); sy=y+{'ai':0,'manual':12,'estimated':24}[v['source']]; tooltip=f'{LABELS[v["source"]]} | {time(v["start"])}–{time(v["end"])} | {fmt(v["duration_seconds"])} | {v["description"]}'
            bits.append(f'<rect x="{a:.2f}" y="{sy}" width="{max(.65,b-a):.2f}" height="9" rx="2" fill="{COLORS[v["source"]]}"><title>{esc(tooltip)}</title></rect>')
            if b-a<3: bits.append(f'<circle cx="{a:.2f}" cy="{sy+4.5}" r="2.7" fill="{COLORS[v["source"]]}"><title>{esc(tooltip)}</title></circle>')
    bits.append('</svg>'); return ''.join(bits)

def render(r):
    m=r['metrics']; day=date.fromisoformat(r['date']).strftime('%d.%m.%Y'); parts=[f'<!doctype html><html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>AI Worklog | {day}</title><style>{CSS}</style></head><body><main><header><div class="top"><span class="eyebrow">AI Worklog / Tagesbericht</span><button onclick="window.print()">Drucken / PDF</button></div><h1>{day}</h1><p class="muted">Aufgaben, Arbeitsintervalle und Copilot-Aktivitäten</p></header><div class="metrics">']
    for v,l in [(fmt(m['union_seconds']),'Dokumentiert inkl. Schätzung'),(fmt(m['ai_seconds']),'KI-Auftragszeit'),(fmt(m['manual_seconds']),'Manuell bestätigt'),(fmt(m['estimated_seconds']),'Geschätzte Zwischenzeit')]: parts.append(f'<div class="metric"><strong>{v}</strong><span>{l}</span></div>')
    parts.append(f'</div><p class="muted">{m["tasks"]} Aufgaben heute · {m["activities"]} Intervalle inkl. Schätzungen · {m["incomplete"]} ohne gültige Endzeit</p>')
    if r['active_manual']:
        a=r['active_manual']; parts.append(f'<p class="warning">Offener manueller Timer: {esc(a["task_id"])} seit {stamp(w.iso(a["start"]))}. Erst nach Pause/Abschluss in der Bilanz.</p>')
    parts.append('<section class="panel"><h2>Tageszeitstrahl</h2><div class="legend">'+''.join(f'<span><i class="dot" style="background:{c}"></i>{LABELS[k]}</span>' for k,c in COLORS.items())+'</div><div class="scroll">'+timeline(r)+'</div><details open><summary>Zoom auf dokumentierten Zeitraum</summary><div class="scroll">'+timeline(r,True)+'</div></details><p class="muted">Leere Zeiten sind nicht dokumentiert. Ein Punkt markiert sehr kurze Intervalle.</p></section>')
    parts.append('<div class="eyebrow">Aufgaben im Detail</div>')
    for s in r['tasks']:
        t=s['task']; key=t['task_id']; title=t.get('title') or key
        parts.append(f'<article><div class="head"><div><div class="muted">{esc(key)} · {esc(t.get("project"))} · {esc(STATUS.get(t.get("status"),t.get("status")))}</div><h3>{esc(title)}</h3></div><div class="time">{fmt(s["union_seconds"])}</div></div><div class="facts">')
        for label,val in [('Aufgabe begonnen',stamp(t.get('started_at'))),('Letzte Aktivität gesamt',stamp(t.get('last_activity_at'))),('Aufgabe abgeschlossen',stamp(t.get('completed_at'))),('Erste Aktivität heute',stamp(s['first_today'])),('Letzte Aktivität heute',stamp(s['last_today'])),('Zeitarten heute',f'KI {fmt(s["ai_seconds"])} / Manuell {fmt(s["manual_seconds"])} / Schätzung {fmt(s["estimated_seconds"])}')]: parts.append(f'<div class="muted">{label}<strong>{esc(val)}</strong></div>')
        parts.append('</div><div class="scroll"><table><thead><tr><th>Von – Bis</th><th>Dauer</th><th>Art / Quelle</th><th>Tätigkeit / Ergebnis</th></tr></thead><tbody>')
        for v in s['activities']:
            parts.append(f'<tr><td class="nowrap">{time(v["start"])} – {time(v["end"])}</td><td class="nowrap">{fmt(v["duration_seconds"])}</td><td>{esc(v["kind"])}<br><span class="muted">{LABELS[v["source"]]}</span></td><td>{esc(v["description"] or "Keine Beschreibung")}' + (f'<br><span class="muted">Ergebnis: {esc(v["result"])}</span>' if v['result'] else '')+'</td></tr>')
        for v in s['incomplete']: parts.append(f'<tr><td>{stamp(v["start_time"])} – —</td><td>—</td><td class="warning">Unvollständig</td><td>{esc(v["description"])}</td></tr>')
        parts.append('</tbody></table></div></article>')
    parts.append('<section class="panel"><h2>Tagesbilanz</h2><table>')
    for label,value in [('Gemessene KI-Zeit',m['ai_seconds']),('Manuell bestätigte Zeit',m['manual_seconds']),('Gemessen / bestätigt ohne Überschneidungen',m['observed_union_seconds']),('Geschätzte Zwischenzeit',m['estimated_seconds']),('Summe je Aufgabe inkl. Schätzung',m['task_sum_seconds']),('Abzug Überschneidungen zwischen Aufgaben',m['task_sum_seconds']-m['union_seconds']),('Gesamtdauer inkl. Schätzung, ohne Überschneidungen',m['union_seconds'])]: parts.append(f'<tr><td>{label}</td><td class="nowrap">{fmt(value)}</td></tr>')
    parts.append(f'</table><p class="muted">Schätzregel: maximal {r["gap_minutes"]} Minuten zwischen zwei aufeinanderfolgenden KI-Aufträgen derselben Aufgabe, ohne konkurrierende dokumentierte Intervalle. KI-Zeit ist keine menschliche Arbeitszeit. Ein manueller Timer muss bei Pausen angehalten werden.</p></section><section class="panel"><h2>Alle Aufgaben (tagesübergreifend, aktueller Status)</h2><div class="scroll"><table><thead><tr><th>Aufgabe</th><th>Buchungstext</th><th>Buchungsaufgabe</th><th>Status</th><th>Beginn</th><th>Letzte Aktivität</th><th>Abschluss</th></tr></thead><tbody>')
    for t in sorted(r['task_registry'],key=lambda t:t.get('last_activity_at') or '',reverse=True): parts.append(f'<tr><td>{esc(t.get("title"))}<br><span class="muted">{esc(t["task_id"])}</span></td><td>{esc(t.get("booking_text"))}</td><td>{esc(t.get("booking_task"))}</td><td>{esc(STATUS.get(t.get("status"),t.get("status")))}</td><td>{stamp(t.get("started_at"))}</td><td>{stamp(t.get("last_activity_at"))}</td><td>{stamp(t.get("completed_at"))}</td></tr>')
    parts.append('</tbody></table></div></section><footer>AI Worklog v3 · Lokale Daten · Keine externe Übertragung</footer></main></body></html>'); return ''.join(parts)

def main():
    p=argparse.ArgumentParser(); p.add_argument('day',nargs='?',default=date.today().isoformat()); p.add_argument('--gap-minutes',type=int,default=None); p.add_argument('--json',action='store_true'); p.add_argument('--open',action='store_true'); a=p.parse_args()
    gap=a.gap_minutes
    if gap is None: gap=int(w.load_json(w.ROOT/'settings.json').get('gap_minutes',10))
    if not 0<=gap<=120: p.error('gap-minutes must be 0..120')
    r=build(date.fromisoformat(a.day),gap)
    if a.json: print(json.dumps(r,ensure_ascii=True)); return
    path=w.REPORTS/(r['date']+'.html'); path.write_text(render(r),encoding='utf-8'); print(path)
    if a.open: webbrowser.open(path.resolve().as_uri())
if __name__=='__main__': main()
