"""Isolated functional regression test. Never touches real worklog data."""
import csv,json,os,shutil,subprocess,sys,tempfile
from datetime import datetime,timedelta
from pathlib import Path
P=Path(__file__).resolve().parent.parent
with tempfile.TemporaryDirectory(prefix='ai-worklog-v3-') as tmp:
    root=Path(tmp)/'data'; env=dict(os.environ,AI_WORKLOG_DATA=str(root),PYTHONUTF8='1')
    day=(datetime.now()-timedelta(days=2)).date().isoformat(); base=datetime.fromisoformat(day+'T09:00:00').timestamp()
    def run(script,*args,data=None,ok=True,package=P):
        p=subprocess.run([sys.executable,str(package/'scripts'/script),*args],input=json.dumps(data) if data is not None else '',capture_output=True,text=True,encoding='utf-8',env=env,timeout=15)
        if (p.returncode==0)!=ok: raise AssertionError((p.returncode,p.stdout,p.stderr))
        return p.stdout
    def ev(sid,offset,action,**kw): return run('worklog.py',action,data=dict(sessionId=sid,timestamp=int((base+offset)*1000),cwd=str(P),**kw))
    def annotate(sid,key): return run('worklog.py','annotate','--session-id',sid,'--task-id',key,'--task-name','Title '+key,'--activity-type','Analysis','--description','Read <file>','--result','OK')
    package=Path(tmp)/'package'
    for folder in ('config','Docs','scripts'): (package/folder).mkdir(parents=True)
    for rel in ('scripts/worklog.py','config/worklog.instructions.md','config/worklog.tasks.instructions.md'):
        shutil.copyfile(P/rel,package/rel)
    def session(): return json.loads(run('worklog.py','session',data={'sessionId':'A'},package=package))['additionalContext']
    context=session()
    assert '# Worklog task creation' in context and 'Annotation prefix:' in context and '# Local Worklog task mappings' not in context
    (package/'Docs'/'worklog.rules.md').write_text('Example mapping: Example task to Example booking',encoding='utf-8-sig')
    assert 'Example mapping: Example task to Example booking' in session()
    print('[OK] Task instructions and optional local rules are loaded')
    ev('A',0,'start',prompt='TEST-123'); annotate('A','TEST-123'); ev('A',60,'stop')
    ev('B',76,'start',prompt='TEST-123'); annotate('B','TEST-123'); ev('B',136,'stop')
    ev('A',150,'start',prompt='TEST-456'); annotate('A','TEST-456'); ev('A',210,'stop')
    ev('C',160,'start',prompt='TEST-789'); annotate('C','TEST-789'); ev('C',220,'stop')
    print('[OK] Multiple sessions per task and multiple tasks per session')
    assert len(json.loads(run('worklog.py','task','list')))==3
    r=json.loads(run('report.py',day,'--json')); assert r['metrics']['ai_seconds']==190 and r['metrics']['estimated_seconds']==16 and r['metrics']['union_seconds']==206
    assert r['metrics']['task_sum_seconds']==256
    print('[OK] Overlap-safe report and 16-second estimated gap')
    run('worklog.py','activity','TEST-123','--start-time',day+'T09:01:00','--end-time',day+'T09:01:16','--kind','REVIEW','--description','Confirmed review')
    r=json.loads(run('report.py',day,'--json')); assert r['metrics']['estimated_seconds']==0 and r['metrics']['manual_seconds']==16 and r['metrics']['union_seconds']==206
    print('[OK] Confirmed manual interval replaces inferred gap')
    run('worklog.py','task','start','TEST-123','--kind','THINKING'); run('worklog.py','task','switch','TEST-456','--kind','TESTING'); run('worklog.py','task','pause'); run('worklog.py','task','complete','TEST-456')
    tasks={t['task_id']:t for t in json.loads(run('worklog.py','task','list'))}; assert tasks['TEST-456']['completed_at'] and tasks['TEST-123']['status']=='paused'; assert json.loads(run('worklog.py','task','status'))['active'] is None
    print('[OK] Manual timer, task switching, pause and explicit completion')
    original=(root/'daily'/(day+'.csv')).read_bytes(); run('worklog.py','migrate'); run('worklog.py','migrate'); assert original==(root/'daily'/(day+'.csv')).read_bytes(); assert {t['task_id']:t for t in json.loads(run('worklog.py','task','list'))}['TEST-456']['status']=='completed'
    (root/'tasks.csv').unlink(); assert json.loads(run('worklog.py','migrate'))['imported_tasks']==3
    print('[OK] Idempotent import of existing activities; source CSV preserved')
    file=Path(run('report.py',day).strip()); content=file.read_text(encoding='utf-8'); assert 'Tageszeitstrahl' in content and '&lt;file&gt;' in content and 'Alle Aufgaben' in content
    # Cross-midnight intervals split into the corresponding days.
    start=datetime.fromisoformat(day+'T23:59:50').timestamp(); delta=start-base
    ev('D',delta,'start',prompt='TEST-999'); annotate('D','TEST-999'); ev('D',delta+20,'stop'); nextday=(datetime.fromisoformat(day)+timedelta(days=1)).date().isoformat()
    assert json.loads(run('report.py',nextday,'--json'))['metrics']['ai_seconds']==10
    ev('E',300,'start',prompt='TEST-555'); ev('E',310,'end'); assert json.loads(run('report.py',day,'--json'))['metrics']['incomplete']==1
    print('[OK] HTML escaping, day split, incomplete turns and runtime logs')
    fields=['task_id','title','description']
    with (root/'tasks.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f,delimiter=';'); writer.writerow(fields); writer.writerow(['TEST-123','Existing task','Existing goal'])
    task=json.loads(run('worklog.py','task','list'))[0]
    assert task['booking_text']==task['booking_task']==''
    run('worklog.py','task','create','TEST-123','--title','Different title','--booking-text','Review <notes>','--booking-task','BOOK-42')
    run('worklog.py','task','create','TEST-123','--title','Different title','--booking-task','BOOK-84')
    tasks={t['task_id']:t for t in json.loads(run('report.py',day,'--json'))['task_registry']}
    task=tasks['TEST-123']
    assert (task['title'],task['description'],task['booking_text'],task['booking_task'])==('Existing task','Existing goal','Review <notes>','BOOK-84')
    content=Path(run('report.py',day).strip()).read_text(encoding='utf-8')
    assert '<th>Buchungstext</th><th>Buchungsaufgabe</th>' in content and '<td>Review &lt;notes&gt;</td><td>BOOK-84</td>' in content
    print('[OK] Legacy task fields, booking updates and escaped report columns')
    ev('F',400,'start',prompt='PRIVATE TURN TEXT'); ev('F',410,'stop')
    ev('F',420,'start',prompt='Another private turn'); annotate('F','LOCAL-NAMED-TASK'); ev('F',430,'stop')
    tasks={t['task_id']:t for t in json.loads(run('worklog.py','task','list'))}
    fallback=[t for k,t in tasks.items() if k.startswith('LOCAL-KI-AUFTRAG-')]
    assert len(fallback)==1 and fallback[0]['title']==f'KI-Auftrag: {P.name}'
    assert 'LOCAL-NAMED-TASK' in tasks and not any(k.startswith('UNASSIGNED') for k in tasks)
    assert 'PRIVATE TURN TEXT' not in (root/'daily'/(day+'.csv')).read_text(encoding='utf-8-sig')
    print('[OK] Named fallback without storing prompt text; annotation keeps the chosen task')
