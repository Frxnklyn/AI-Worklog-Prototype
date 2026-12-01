"""Isolated smoke test and read-only status of the installed configuration."""
import csv
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent.parent

def smoke_test():
    script = PACKAGE / 'scripts' / 'worklog.py'
    with tempfile.TemporaryDirectory(prefix='ai-worklog-test-') as tmp:
        env = dict(os.environ, HOME=tmp, USERPROFILE=tmp, PYTHONIOENCODING='utf-8')
        root = Path(tmp) / 'AI-Worklog'
        now = datetime.now().astimezone()
        data = {'sessionId':'diagnostic-test', 'timestamp':int(now.timestamp()*1000), 'cwd':str(PACKAGE), 'prompt':'TEST-123 synthetic test'}
        def call(action, args=(), payload=None):
            proc = subprocess.run([sys.executable, str(script), action, *args], input=json.dumps(payload) if payload is not None else '', capture_output=True, text=True, encoding='utf-8', env=env, timeout=15)
            if proc.returncode: raise RuntimeError(f'{action} failed: {proc.stderr.strip()}')
            return proc.stdout
        response = json.loads(call('session', payload=data))
        if 'additionalContext' not in response: raise RuntimeError('No session context')
        print('[OK] Self-test: sessionStart and instructions')
        json.loads(call('start', payload=data))
        print('[OK] Self-test: userPromptSubmitted')
        call('annotate', ['--session-id','diagnostic-test','--task-id','TEST-123','--task-name','Test','--activity-type','Testing','--description','Synthetic test','--result','OK'])
        print('[OK] Self-test: metadata annotation')
        json.loads(call('stop', payload=data))
        json.loads(call('end', payload=data))
        path = root / 'daily' / (now.date().isoformat()+'.csv')
        with path.open(encoding='utf-8-sig', newline='') as f: rows = list(csv.DictReader(f, delimiter=';'))
        if len(rows) != 1 or rows[0]['task_id'] != 'TEST-123' or rows[0]['description'] != 'Synthetic test': raise RuntimeError('CSV check failed')
        events = [json.loads(line)['event'] for path in (root/'logs').glob('*.log') for line in path.read_text().splitlines()]
        if not {'instructions_loaded','activity_started','metadata_saved','activity_saved'}.issubset(events): raise RuntimeError('Log check failed')
        print('[OK] Self-test: CSV and diagnostic log (temporary data only)')
