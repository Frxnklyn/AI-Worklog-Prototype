import argparse, csv, hashlib, json, os, re, sys, uuid
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent.parent
ROOT = Path.home() / 'AI-Worklog'
SESSIONS = ROOT / 'sessions'
DAILY = ROOT / 'daily'
LOGS = ROOT / 'logs'
FIELDS = ['activity_id', 'task_id', 'task_name', 'project', 'start_time', 'end_time', 'duration_seconds', 'activity_type', 'description', 'result', 'status', 'session_id', 'ide']
for folder in (SESSIONS, DAILY, LOGS):
    folder.mkdir(parents=True, exist_ok=True)

def log(event, level='INFO', sid=None, **details):
    # Never record prompts, tool arguments, descriptions or full session IDs.
    try:
        now = datetime.now().astimezone()
        entry = {'time': now.isoformat(timespec='seconds'), 'level': level, 'event': event}
        if sid:
            entry['session'] = hashlib.sha256(sid.encode()).hexdigest()[:12]
        entry.update(details)
        line = (json.dumps(entry, ensure_ascii=True) + '\n').encode('utf-8')
        fd = os.open(LOGS / (now.date().isoformat() + '.log'), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        try: os.write(fd, line)
        finally: os.close(fd)
    except Exception:
        print('AI Worklog: diagnostic log unavailable', file=sys.stderr)

@contextmanager
def locked():
    with (ROOT / '.worklog.lock').open('a+b') as f:
        if os.fstat(f.fileno()).st_size == 0:
            f.write(b'0'); f.flush()
        f.seek(0)
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(f.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield
        finally:
            f.seek(0)
            if os.name == 'nt':
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(f, fcntl.LOCK_UN)

def state_path(sid):
    import hashlib
    return SESSIONS / (hashlib.sha256(sid.encode()).hexdigest() + '.json')

def load(sid):
    p = state_path(sid)
    return json.loads(p.read_text(encoding='utf-8')) if p.exists() else {}

def save(sid, state):
    p = state_path(sid)
    tmp = p.with_suffix('.tmp')
    tmp.write_text(json.dumps(state, ensure_ascii=False), encoding='utf-8')
    tmp.replace(p)

def local(ts):
    return datetime.fromtimestamp(ts).astimezone()

def cell(value):
    # Mit Excel geoeffnete CSV vor Formel-Injektion schuetzen.
    s = str(value)
    return "'" + s if s.lstrip().startswith(('=', '+', '-', '@')) else s

def append(day, row):
    p = DAILY / (day + '.csv')
    if p.exists() and p.stat().st_size:
        with p.open(encoding='utf-8-sig', newline='') as f:
            if any(r['activity_id'] == row['activity_id'] for r in csv.DictReader(f, delimiter=';')):
                return
    new = not p.exists() or not p.stat().st_size
    with p.open('a', encoding='utf-8-sig' if new else 'utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, delimiter=';')
        if new: writer.writeheader()
        writer.writerow({k: cell(row.get(k, '')) for k in FIELDS})

def finish(state, end=None, status='completed'):
    a = state.get('active')
    if not a: return
    start = a['start']
    row = {k: v for k, v in a.items() if k in FIELDS}
    row['status'] = 'incomplete' if end is None or end < start else status
    if end is None or end < start:
        day = local(start).date().isoformat()
        append(day, dict(row, start_time=local(start).isoformat(timespec='seconds'), end_time='', duration_seconds=''))
    else:
        pos = start
        while True:
            day = local(pos).date()
            midnight = datetime.combine(day + timedelta(days=1), datetime.min.time()).timestamp()
            stop = min(end, midnight)
            append(day.isoformat(), dict(row, start_time=local(pos).isoformat(timespec='seconds'), end_time=local(stop).isoformat(timespec='seconds'), duration_seconds=round(stop-pos)))
            if stop >= end: break
            pos = stop
    state.pop('active', None)

def hook(event):
    data = json.load(sys.stdin)
    sid = data.get('sessionId') or data.get('session_id')
    if not isinstance(sid, str) or not sid: raise ValueError('Missing session ID')
    log('hook_received', sid=sid, hook=event)
    ts = data.get('timestamp')
    now = ts/1000 if isinstance(ts, (int, float)) else datetime.fromisoformat(ts.replace('Z','+00:00')).timestamp() if isinstance(ts, str) else datetime.now().timestamp()
    with locked():
        state = load(sid)
        if event == 'session':
            instructions = (PACKAGE / 'config' / 'worklog.instructions.md').read_text(encoding='utf-8')
            def psquote(value):
                return "'" + str(value).replace("'", "''") + "'"
            command = '& ' + psquote(sys.executable) + ' ' + psquote(Path(__file__).resolve()) + ' annotate --session-id ' + psquote(sid)
            log('instructions_loaded', sid=sid)
            print(json.dumps({'additionalContext': instructions + '\n\nWorklog session ID: ' + sid + '\nPowerShell command prefix (append metadata arguments):\n' + command}))
            return
        if event == 'start':
            if state.get('active'): log('previous_activity_incomplete', 'WARN', sid)
            finish(state, status='incomplete')
            match = re.search(r'\b[A-Z][A-Z0-9_]+-\d+\b', data.get('prompt') or '')
            task = match.group() if match else state.get('task_id', 'LOCAL-' + uuid.uuid4().hex[:8])
            name = state.get('task_name', '') if state.get('task_id') == task else ''
            state.update(task_id=task, task_name=name)
            state['active'] = dict(activity_id=uuid.uuid4().hex, task_id=task, task_name=name,
                start=now, project=Path(data.get('cwd') or '.').name, session_id=sid, ide='VS Code',
                activity_type='', description='', result='')
        elif event in ('stop', 'end'):
            active = state.get('active')
            finish(state, now if event == 'stop' else None, 'completed' if event == 'stop' else 'incomplete')
        save(sid, state)
        if event == 'start':
            log('activity_started', sid=sid, activity=state['active']['activity_id'])
        elif active:
            valid_end = event == 'stop' and now >= active['start']
            log('activity_saved', 'INFO' if valid_end else 'WARN', sid,
                activity=active['activity_id'], duration_seconds=round(now-active['start']) if valid_end else None,
                day=local(active['start']).date().isoformat(), metadata_present=bool(active.get('description')),
                status='completed' if valid_end else 'incomplete')
        else:
            log('no_active_activity', 'WARN' if event == 'stop' else 'INFO', sid, hook=event)
    print('{}')

def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest='action', required=True)
    for event in ('session','start','stop','end'): sub.add_parser(event)
    meta = sub.add_parser('annotate')
    for field in ('session-id','task-id','task-name','activity-type','description','result'):
        meta.add_argument('--'+field, required=True)
    args = parser.parse_args()
    if args.action != 'annotate': return hook(args.action)
    with locked():
        state = load(args.session_id)
        if not state.get('active'):
            log('annotation_without_activity', 'WARN', args.session_id)
            raise SystemExit('No active worklog activity for this session')
        fields = {k: getattr(args, k) for k in ('task_id','task_name','activity_type','description','result')}
        state['active'].update(fields)
        state.update(task_id=args.task_id, task_name=args.task_name)
        save(args.session_id, state)
    log('metadata_saved', sid=args.session_id)
    print('Worklog metadata saved.')

if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        log('execution_failed', 'ERROR', error_type=type(exc).__name__, action=sys.argv[1] if len(sys.argv)>1 and sys.argv[1] in ('session','start','stop','end','annotate') else 'unknown', errno=getattr(exc, 'errno', None))
        print('AI Worklog failed: ' + type(exc).__name__ + '; check diagnostic log.', file=sys.stderr)
        sys.exit(1)
