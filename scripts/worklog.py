"""AI Worklog v3. Local CSV storage and CLI (Python 3.9+, stdlib only)."""
import argparse
import csv
import hashlib
import json
import os
import re
import sys
import tempfile
import uuid
from contextlib import contextmanager
from datetime import datetime, date, timedelta
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent.parent
ROOT = Path(os.environ.get('AI_WORKLOG_DATA') or Path.home() / 'AI-Worklog').resolve()
DAILY, WORKTIME, SESSIONS, LOGS, REPORTS = (ROOT / p for p in ('daily','worktime','sessions','logs','reports'))
TASKS = ROOT / 'tasks.csv'
MANUAL = ROOT / 'manual-active.json'
ACT_FIELDS = ['activity_id','task_id','task_name','project','start_time','end_time','duration_seconds','activity_type','description','result','status','session_id','ide']
TASK_FIELDS = ['task_id','title','description','project','ticket_id','status','created_at','started_at','last_activity_at','completed_at','parent_task_id','result_summary','booking_text','booking_task']
WORK_FIELDS = ['interval_id','task_id','start_time','end_time','duration_seconds','activity_type','description','source','status']
STATUSES = ('open','in_progress','testing','paused','completed')
KINDS = ('THINKING','REVIEW','MANUAL_CODING','TESTING','RESEARCH','OTHER')
KEY = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$')

def init():
    for p in (DAILY, WORKTIME, SESSIONS, LOGS, REPORTS): p.mkdir(parents=True, exist_ok=True)

def now(): return datetime.now().astimezone().timestamp()
def local(ts): return datetime.fromtimestamp(ts).astimezone()
def iso(ts): return local(ts).isoformat(timespec='seconds')
def parse(s):
    v = datetime.fromisoformat(s.replace('Z','+00:00'))
    return v.timestamp()
def task_key(s):
    if not KEY.fullmatch(s): raise ValueError('Invalid task ID (use letters, digits, dot, underscore or hyphen)')
    return s.upper()
def uid(): return uuid.uuid4().hex

def clean(s):
    s = str(s or '')
    return "'" + s if s.lstrip().startswith(('=','+','-','@')) else s

def read_csv(p):
    if not p.exists(): return []
    with p.open(encoding='utf-8-sig', newline='') as f: return list(csv.DictReader(f, delimiter=';'))

def write_csv(p, fields, rows):
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=p.name+'.', suffix='.tmp', dir=p.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f, fieldnames=fields, delimiter=';', extrasaction='ignore'); w.writeheader()
            for row in rows: w.writerow({k:clean(row.get(k,'')) if row.get(k,'') != 0 else '0' for k in fields})
        os.replace(name,p)
    finally:
        if os.path.exists(name): os.unlink(name)

def append_unique(p, fields, row, key):
    rows=read_csv(p)
    if not any(r.get(key)==row[key] for r in rows):
        # Preserve additional columns from locally extended legacy reports.
        fields=list(dict.fromkeys([*fields, *(k for r in rows for k in r if k is not None)]))
        write_csv(p,fields,[*rows,row])

def load_json(p): return json.loads(p.read_text(encoding='utf-8')) if p.exists() else {}
def save_json(p,data):
    tmp=p.with_suffix('.tmp'); tmp.write_text(json.dumps(data,ensure_ascii=True),encoding='utf-8'); tmp.replace(p)

@contextmanager
def lock():
    init()
    with (ROOT/'.worklog.lock').open('a+b') as f:
        if os.fstat(f.fileno()).st_size==0: f.write(b'0'); f.flush()
        f.seek(0)
        if os.name=='nt':
            import msvcrt
            msvcrt.locking(f.fileno(),msvcrt.LK_LOCK,1)
        else:
            import fcntl
            fcntl.flock(f,fcntl.LOCK_EX)
        try: yield
        finally:
            f.seek(0)
            if os.name=='nt': msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
            else: fcntl.flock(f,fcntl.LOCK_UN)

def log(event, sid=None, **details):
    try:
        init(); t=local(now()); entry={'time':t.isoformat(timespec='seconds'),'event':event,**details}
        if sid: entry['session']=hashlib.sha256(sid.encode()).hexdigest()[:12]
        fd=os.open(LOGS/(t.date().isoformat()+'.log'),os.O_WRONLY|os.O_APPEND|os.O_CREAT,0o600)
        try: os.write(fd,(json.dumps(entry,ensure_ascii=True)+'\n').encode())
        finally: os.close(fd)
    except Exception: print('Diagnostic log unavailable',file=sys.stderr)

def session_path(sid): return SESSIONS/(hashlib.sha256(sid.encode()).hexdigest()+'.json')
def task_rows(): return {r['task_id'].upper():{'booking_text':'','booking_task':'',**r} for r in read_csv(TASKS) if r.get('task_id')}
def put_tasks(tasks): write_csv(TASKS,TASK_FIELDS,tasks.values())

def ensure_task(tasks,key,title='',project='',description='',at=None,parent=''):
    key=task_key(key); at=iso(now() if at is None else at)
    if key not in tasks:
        tasks[key]=dict.fromkeys(TASK_FIELDS,''); tasks[key].update(task_id=key,title=title or key,project=project,description=description,status='open',created_at=at,parent_task_id=parent,ticket_id=key if re.fullmatch(r'[A-Z][A-Z0-9_]+-\d+',key) and not key.startswith('LOCAL-') else '')
    else:
        r=tasks[key]
        if title and (not r.get('title') or r['title']==key): r['title']=title
        if project and not r.get('project'): r['project']=project
        if description and not r.get('description'): r['description']=description
    return tasks[key]

def touch(r,start,end,result='',explicit_start=False):
    if start is not None and (not r.get('started_at') or start<parse(r['started_at'])): r['started_at']=iso(start)
    old=r.get('last_activity_at')
    if end is not None and (not old or end>=parse(old)):
        r['last_activity_at']=iso(end)
        if result: r['result_summary']=result
    if r.get('status')=='open' or (explicit_start and r.get('status') in ('paused','completed')):
        r['status']='in_progress'; r['completed_at']=''
    # Never infer task completion from an agent stopping.

def segments(start,end):
    pos=start
    while True:
        day=local(pos).date(); boundary=datetime.combine(day+timedelta(days=1),datetime.min.time()).timestamp(); stop=min(end,boundary)
        yield day.isoformat(),pos,stop
        if stop>=end: break
        pos=stop

def finish_ai(state,end=None):
    a=state.get('active')
    if not a: return
    start=a['start']; valid=end is not None and end>=start
    row={k:a.get(k,'') for k in ACT_FIELDS}; row['status']='completed' if valid else 'incomplete'
    if valid:
        for day,x,y in segments(start,end): append_unique(DAILY/(day+'.csv'),ACT_FIELDS,dict(row,start_time=iso(x),end_time=iso(y),duration_seconds=round(y-x)),'activity_id')
    else: append_unique(DAILY/(local(start).date().isoformat()+'.csv'),ACT_FIELDS,dict(row,start_time=iso(start),end_time='',duration_seconds=''),'activity_id')
    tasks=task_rows(); r=ensure_task(tasks,a['task_id'],a.get('task_name',''),a.get('project',''),at=start)
    touch(r,start,end if valid else start,a.get('result','')); put_tasks(tasks)
    state.pop('active',None)
    log('activity_saved',a.get('session_id'),activity=a['activity_id'],status=row['status'],metadata_present=bool(a.get('description')),duration_seconds=round(end-start) if valid else None)

def quote_ps(s): return "'"+str(s).replace("'","''")+"'"
def hook(action):
    d=json.load(sys.stdin); sid=d.get('sessionId') or d.get('session_id')
    if not isinstance(sid,str) or not sid: raise ValueError('Missing session ID')
    ts=d.get('timestamp'); t=ts/1000 if isinstance(ts,(int,float)) else parse(ts) if isinstance(ts,str) else now()
    log('hook_received',sid,hook=action)
    with lock():
        p=session_path(sid); state=load_json(p)
        if action=='session':
            instructions=(PACKAGE/'config'/'worklog.instructions.md').read_text(encoding='utf-8')
            instructions+='\n\n'+(PACKAGE/'config'/'worklog.tasks.instructions.md').read_text(encoding='utf-8')
            rules=PACKAGE/'Docs'/'worklog.rules.md'
            try: local_rules=rules.read_text(encoding='utf-8-sig')
            except FileNotFoundError: pass
            else: instructions+='\n\n# Local Worklog task mappings\n'+local_rules
            prefix='& '+quote_ps(sys.executable)+' '+quote_ps(Path(__file__).resolve())
            context=instructions+'\nSession ID: '+sid+'\nPowerShell CLI prefix: '+prefix+'\nAnnotation prefix: '+prefix+' annotate --session-id '+quote_ps(sid)
            print(json.dumps({'additionalContext':context})); log('instructions_loaded',sid); return
        if action=='start':
            if state.get('active'): finish_ai(state)
            match=re.search(r'\b[A-Z][A-Z0-9_]+-\d+\b',d.get('prompt') or '')
            project=Path(d.get('cwd') or '.').name
            if match:
                key=match.group()
                title=state.get('task_name','') if state.get('task_id')==key else ''
            else:
                key='LOCAL-KI-AUFTRAG-'+uid()[:8].upper()
                title=f'KI-Auftrag: {project}' if project else 'KI-Auftrag'
            state['active']=dict(activity_id=uid(),task_id=key,task_name=title,project=project,start=t,session_id=sid,ide='VS Code',activity_type='',description='',result='')
            log('activity_started',sid,activity=state['active']['activity_id'])
        elif action in ('stop','end'):
            if state.get('active'): finish_ai(state,t if action=='stop' else None)
            else: log('no_active_activity',sid,hook=action)
        save_json(p,state)
    print('{}')

def migrate():
    tasks=task_rows(); count=0
    for p in sorted(DAILY.glob('????-??-??.csv')):
        for a in read_csv(p):
            try:
                key=task_key(a['task_id']); start=parse(a['start_time']); end=parse(a['end_time']) if a.get('end_time') else start
                if end<start: end=start
            except (KeyError,ValueError,TypeError): continue
            if key not in tasks: count+=1
            r=ensure_task(tasks,key,a.get('task_name',''),a.get('project',''),at=start)
            if not r.get('created_at') or start<parse(r['created_at']): r['created_at']=iso(start)
            touch(r,start,end,a.get('result',''))
    put_tasks(tasks); return count

def manual_finish(end):
    active=load_json(MANUAL)
    if not active: return None
    start=active['start']; end=max(start,end)
    for day,x,y in segments(start,end):
        append_unique(WORKTIME/(day+'.csv'),WORK_FIELDS,dict(interval_id=active['interval_id'],task_id=active['task_id'],start_time=iso(x),end_time=iso(y),duration_seconds=round(y-x),activity_type=active['activity_type'],description=active.get('description',''),source='manual_timer',status='completed'),'interval_id')
    MANUAL.unlink(missing_ok=True); return active

def execute(args):
    if args.cmd in ('session','start','stop','end'): return hook(args.cmd)
    with lock():
        if args.cmd=='migrate': print(json.dumps({'imported_tasks':migrate()})); return
        tasks=task_rows()
        if args.cmd=='annotate':
            p=session_path(args.session_id); state=load_json(p); a=state.get('active')
            if not a: raise ValueError('No active activity for this session')
            key=task_key(args.task_id); a.update(task_id=key,task_name=args.task_name,activity_type=args.activity_type,description=args.description,result=args.result)
            state.update(task_id=key,task_name=args.task_name); save_json(p,state)
            r=ensure_task(tasks,key,args.task_name,a['project'],at=a['start']); touch(r,a['start'],None); put_tasks(tasks)
            log('metadata_saved',args.session_id); print(json.dumps({'ok':True,'task_id':key})); return
        if args.cmd=='activity':
            key=task_key(args.task_id); start,end=parse(args.start_time),parse(args.end_time)
            if end<=start or end>now()+1: raise ValueError('Require start < end <= current time')
            r=ensure_task(tasks,key,at=start); iid=uid()
            for day,x,y in segments(start,end): append_unique(WORKTIME/(day+'.csv'),WORK_FIELDS,dict(interval_id=iid,task_id=key,start_time=iso(x),end_time=iso(y),duration_seconds=round(y-x),activity_type=args.kind,description=args.description,source='manual_entry',status='completed'),'interval_id')
            touch(r,start,end); put_tasks(tasks); print(json.dumps({'ok':True,'interval_id':iid})); return
        action=args.action; t=now(); active=load_json(MANUAL)
        if action=='list': print(json.dumps(list(tasks.values()),ensure_ascii=True)); return
        if action=='status': print(json.dumps({'active':active or None,'tasks':len(tasks)},ensure_ascii=True)); return
        key=task_key(args.id) if getattr(args,'id',None) else active.get('task_id')
        if action=='create':
            r=ensure_task(tasks,key,args.title,args.project,args.description,parent=args.parent or '')
            if args.booking_text is not None: r['booking_text']=args.booking_text
            if args.booking_task is not None: r['booking_task']=args.booking_task
            put_tasks(tasks); print(json.dumps(r)); return
        if action in ('start','switch','resume'):
            r=ensure_task(tasks,key,getattr(args,'title','') or '',getattr(args,'project','') or '')
            if active and active['task_id']==key and active['activity_type']==args.kind:
                print(json.dumps({'active':active,'unchanged':True})); return
            if active and action!='switch': raise ValueError('Another timer is active; use task switch or task pause')
            if active:
                old=manual_finish(t); old_task=ensure_task(tasks,old['task_id']); touch(old_task,old['start'],t)
                if old['task_id']!=key and old_task['status']!='completed': old_task['status']='paused'
            active=dict(interval_id=uid(),task_id=key,start=t,activity_type=args.kind,description=args.description)
            save_json(MANUAL,active); touch(r,t,t,explicit_start=True); put_tasks(tasks); print(json.dumps({'active':active})); return
        if not key or key not in tasks: raise ValueError('No matching task; specify a task ID')
        r=tasks[key]
        if action in ('pause','complete') and active and active['task_id']==key:
            old=manual_finish(t); touch(r,old['start'],t)
        if action=='pause': r['status']='paused'; r['completed_at']=''
        elif action=='complete': r['status']='completed'; r['completed_at']=iso(t)
        elif action=='set-status':
            if args.status in ('paused','completed') and active and active['task_id']==key:
                old=manual_finish(t); touch(r,old['start'],t)
            r['status']=args.status; r['completed_at']=iso(t) if args.status=='completed' else ''
        put_tasks(tasks); print(json.dumps(r))

def parser():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='cmd',required=True)
    for n in ('session','start','stop','end','migrate'): sub.add_parser(n)
    a=sub.add_parser('annotate')
    for n in ('session-id','task-id','task-name','activity-type','description','result'): a.add_argument('--'+n,required=True)
    a=sub.add_parser('activity'); a.add_argument('task_id'); a.add_argument('--start-time',required=True); a.add_argument('--end-time',required=True); a.add_argument('--kind',choices=KINDS,default='OTHER'); a.add_argument('--description',default='')
    t=sub.add_parser('task').add_subparsers(dest='action',required=True)
    for n in ('list','status'): t.add_parser(n)
    a=t.add_parser('create'); a.add_argument('id'); a.add_argument('--title',required=True); a.add_argument('--project',default=''); a.add_argument('--description',default=''); a.add_argument('--parent',default='')
    a.add_argument('--booking-text'); a.add_argument('--booking-task')
    for n in ('start','switch','resume'):
        a=t.add_parser(n); a.add_argument('id'); a.add_argument('--kind',choices=KINDS,default='OTHER'); a.add_argument('--description',default=''); a.add_argument('--title',default=''); a.add_argument('--project',default='')
    for n in ('pause','complete'):
        a=t.add_parser(n); a.add_argument('id',nargs='?')
    a=t.add_parser('set-status'); a.add_argument('id'); a.add_argument('status',choices=STATUSES)
    return p

if __name__=='__main__':
    try: execute(parser().parse_args())
    except Exception as e:
        log('execution_failed',error_type=type(e).__name__); print('Worklog error: '+str(e),file=sys.stderr); sys.exit(1)
