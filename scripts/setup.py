"""Register only the portable worklog hook; no instruction files are modified."""
import argparse
import json
import os
import sys
from diagnostics import smoke_test
from datetime import datetime
import tempfile
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent.parent
DATA = Path.home() / 'AI-Worklog'
OWNER = 'portable-ai-worklog-v1'
EVENTS = {'sessionStart': 'session', 'userPromptSubmitted': 'start', 'agentStop': 'stop', 'sessionEnd': 'end'}

def quote(value):
    return "'" + str(value).replace("'", "''") + "'"

def hook_path():
    home = Path(os.environ.get('COPILOT_HOME') or Path.home() / '.copilot').expanduser().resolve()
    return home / 'hooks' / 'ai-worklog-portable.json'

def config():
    return {'version': 1, 'hooks': {event: [{'type': 'command',
        'powershell': '& ' + quote(sys.executable) + ' ' + quote(PACKAGE / 'scripts' / 'worklog.py') + ' ' + action,
        'env': {'AI_WORKLOG_PORTABLE_OWNER': OWNER}, 'timeoutSec': 15}] for event, action in EVENTS.items()}}

def owned(path):
    try:
        obj = json.loads(path.read_text(encoding='utf-8-sig'))
        return (set(obj) == {'version', 'hooks'} and obj['version'] == 1 and set(obj['hooks']) == set(EVENTS)
                and all(len(items) == 1 and items[0].get('env', {}).get('AI_WORKLOG_PORTABLE_OWNER') == OWNER
                        for items in obj['hooks'].values()))
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return False

def main():
    p = argparse.ArgumentParser()
    p.add_argument('action', choices=['install', 'uninstall', 'status'])
    args = p.parse_args()
    path = hook_path()
    if path.exists() and not owned(path):
        raise SystemExit(f'Safety stop: existing file is not recognized as ours: {path}')
    if args.action == 'status':
        print(f'Python: {sys.executable} ({sys.version.split()[0]})\nPackage: {PACKAGE}\nHook: {path}\nData: {DATA}')
        matches = path.is_file() and json.loads(path.read_text(encoding='utf-8-sig')) == config()
        print('[OK] Registration matches this package' if matches else '[WARN] Missing or different registration; run install.cmd')
        logs = sorted((DATA/'logs').glob('*.log'))
        if not logs: print('[INFO] No runtime log yet. Submit a prompt in a new Copilot session.')
        else:
            print(f'Latest log: {logs[-1]}')
            from collections import deque
            with logs[-1].open(encoding='utf-8') as f:
                for line in deque(f, maxlen=25): print(line.rstrip())
        csvs = sorted((DATA/'daily').glob('*.csv'))
        print(f'Latest CSV: {csvs[-1] if csvs else "none"}')
        smoke_test()
        return
    if args.action == 'uninstall':
        if path.exists():
            path.unlink()
            print(f'Removed: {path}')
        else:
            print('No portable worklog hook registered.')
        print(f'Existing worklog data retained: {DATA}')
        return
    # Detect the exact filename used by the earlier starter, but never delete it.
    legacy = path.parent / 'worklog.json'
    if legacy.exists():
        raise SystemExit(f'Existing worklog.json found: {legacy}\nInspect and disable the old worklog hook manually before installing to avoid duplicate tracking. Nothing changed.')
    print('=== AI Worklog installation ===')
    print(f'[OK] Python: {sys.executable} ({sys.version.split()[0]})')
    print(f'[INFO] Package: {PACKAGE}')
    print(f'[INFO] Copilot hook directory: {path.parent}')
    for needed in (PACKAGE / 'scripts' / 'worklog.py', PACKAGE / 'config' / 'worklog.instructions.md', PACKAGE / 'scripts' / 'summarize.py'):
        if not needed.is_file():
            raise SystemExit(f'Missing package file: {needed}')
        print(f'[OK] Found: {needed.relative_to(PACKAGE)}')
    path.parent.mkdir(parents=True, exist_ok=True)
    for folder in ('daily', 'sessions', 'logs'):
        target = DATA / folder
        target.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=target): pass
        print(f'[OK] Writable: {target}')
    smoke_test()
    print('[INFO] Updating existing worklog registration' if path.exists() else '[INFO] Creating worklog registration')
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(config(), indent=2, ensure_ascii=True) + '\n', encoding='utf-8')
    tmp.replace(path)
    if json.loads(path.read_text(encoding='utf-8')) != config(): raise SystemExit('Registration validation failed')
    print('[OK] Hook JSON written and verified')
    for event in EVENTS: print(f'[OK] Configured hook: {event}')
    print(f"Registered: {path}\nScripts: {PACKAGE}\nData: {DATA}\nExisting instructions and other hooks were not changed.\nRuntime logs: {DATA / 'logs'}\n[INFO] Live VS Code execution is not verified by this test.\nStart a new local Copilot session and verify /hooks, then run status.cmd.")

if __name__ == '__main__':
    main()
