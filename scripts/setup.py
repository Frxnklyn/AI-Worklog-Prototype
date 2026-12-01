"""Install the owned global hook; preserve other configuration and user data."""
import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
import worklog as w

OWNER='portable-ai-worklog-v1'  # same marker as earlier portable packages
EVENTS={'sessionStart':'session','userPromptSubmitted':'start','agentStop':'stop','sessionEnd':'end'}
def hook_path(): return Path(os.environ.get('COPILOT_HOME') or Path.home()/'.copilot').expanduser().resolve()/'hooks'/'ai-worklog-portable.json'
def config():
    prefix='& '+w.quote_ps(sys.executable)+' '+w.quote_ps(w.PACKAGE/'scripts'/'worklog.py')
    return {'version':1,'hooks':{k:[{'type':'command','powershell':prefix+' '+v,'env':{'AI_WORKLOG_PORTABLE_OWNER':OWNER,'PYTHONUTF8':'1'},'timeoutSec':20}] for k,v in EVENTS.items()}}
def owned(path):
    try:
        obj=json.loads(path.read_text(encoding='utf-8-sig'))
        return set(obj)=={'version','hooks'} and obj['version']==1 and set(obj['hooks'])==set(EVENTS) and all(len(a)==1 and a[0].get('env',{}).get('AI_WORKLOG_PORTABLE_OWNER')==OWNER for a in obj['hooks'].values())
    except (OSError,ValueError,TypeError,KeyError,AttributeError): return False

def test():
    result=subprocess.run([sys.executable,str(w.PACKAGE/'tests'/'smoke.py')],capture_output=True,text=True,encoding='utf-8',env=dict(os.environ,PYTHONUTF8='1'),timeout=90)
    if result.stdout: print(result.stdout.strip())
    if result.returncode: raise RuntimeError('Self-test failed: '+result.stderr)

def main():
    p=argparse.ArgumentParser(); p.add_argument('action',choices=['install','uninstall','status','test']); args=p.parse_args(); path=hook_path()
    if args.action=='test': test(); return
    if path.exists() and not owned(path): raise SystemExit('Safety stop: configuration is not recognized as owned: '+str(path))
    if args.action=='status':
        print('Python:',sys.executable,sys.version.split()[0]); print('Package:',w.PACKAGE); print('Data:',w.ROOT); print('Hook:',path)
        print('[OK] Registered for this package' if path.exists() and json.loads(path.read_text(encoding='utf-8-sig'))==config() else '[WARN] Missing/different registration: run install.cmd')
        with w.lock():
            print('Tasks:',len(w.task_rows())); active=w.load_json(w.MANUAL); print('Manual timer:',json.dumps(active,ensure_ascii=True) if active else 'none')
            for folder in (w.DAILY,w.WORKTIME,w.REPORTS):
                files=sorted(p for p in folder.iterdir() if p.is_file()); print('Latest '+folder.name+':',files[-1] if files else 'none')
        logs=sorted(w.LOGS.glob('*.log'))
        if logs:
            from collections import deque
            print('Latest log:',logs[-1]);
            with logs[-1].open(encoding='utf-8') as f:
                for line in deque(f,maxlen=25): print(line.rstrip())
        else: print('[INFO] No runtime log yet')
        return
    if args.action=='uninstall':
        if path.exists(): path.unlink(); print('[OK] Removed own hook:',path)
        print('Data retained:',w.ROOT); return
    if (path.parent/'worklog.json').exists(): raise SystemExit('Legacy worklog.json found: disable manually to prevent duplicate logging. No changes made.')
    print('=== AI Worklog v3 installation ==='); print('[OK] Python:',sys.executable,sys.version.split()[0]); print('Package:',w.PACKAGE); print('Data:',w.ROOT)
    for rel in ('scripts/worklog.py','scripts/report.py','config/worklog.instructions.md','config/worklog.tasks.instructions.md','tests/smoke.py'):
        if not (w.PACKAGE/rel).is_file(): raise SystemExit('Missing '+rel)
        print('[OK] Found:',rel)
    test()
    w.init(); path.parent.mkdir(parents=True,exist_ok=True)
    for folder in (w.ROOT,w.DAILY,w.WORKTIME,w.SESSIONS,w.REPORTS,w.LOGS,path.parent):
        with tempfile.NamedTemporaryFile(dir=folder): pass
        print('[OK] Writable:',folder)
    with w.lock(): count=w.migrate()
    print('[OK] Task registry:',w.TASKS,'| imported tasks:',count)
    tmp=path.with_suffix('.tmp'); tmp.write_text(json.dumps(config(),indent=2,ensure_ascii=True)+'\n',encoding='utf-8'); tmp.replace(path)
    if json.loads(path.read_text(encoding='utf-8'))!=config(): raise SystemExit('Hook validation failed')
    print('[OK] Registered:',path)
    for event in EVENTS: print('[OK] Configured:',event)
    print('Existing instructions and other hooks unchanged. Existing daily CSV files were not migrated/replaced.')
    print('Start a new local Copilot session. Test a prompt, then run status.cmd and report.cmd.')
    print('[INFO] Self-test simulates events; live VS Code / Windows integration not verified.')
if __name__=='__main__': main()
