#!/usr/bin/env python3
"""The measuring hook: one line per event into <project>/.varco/sessions.jsonl, only in Varco projects. It records
when things happen and what kind they are, never what was said: no prompt, no tool input, no answer.
The scripts read it to measure the agent's time and the person's on a card (scripts/timing.py). Never fails, never blocks."""
import json, os, re, sys, datetime

try:
    ev = json.load(sys.stdin)
    root = os.environ.get('CLAUDE_PROJECT_DIR') or ev.get('cwd') or os.getcwd()
    varco = os.path.join(root, '.varco')
    if os.path.isdir(varco):
        row = {'ts': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),
               'event': ev.get('hook_event_name'), 'session_id': ev.get('session_id')}
        for k in ('agent_id', 'agent_type', 'source', 'reason'):
            if ev.get(k) is not None:
                row[k] = ev[k]
        prompt = ev.get('prompt')
        if isinstance(prompt, str):   # the prompt's text is never recorded: a command's name, the name of an opening tag
            if prompt.startswith('/varco:'):
                row['cmd'] = prompt.split()[0]
            m = re.match(r'\s*<([A-Za-z][\w-]*)', prompt)   # a message the harness writes (a subagent reporting back) opens with a tag
            row['tag'] = m.group(1) if m else ''
        if isinstance(ev.get('background_tasks'), list):     # at Stop: work still running in the background
            row['background'] = len(ev['background_tasks'])
        if ev.get('tool_name'):                               # a question to the person inside a turn (hooks.json matches AskUserQuestion only)
            row['tool'] = ev['tool_name']
            if ev.get('tool_use_id'):
                row['tool_use_id'] = ev['tool_use_id']
        with open(os.path.join(varco, 'sessions.jsonl'), 'a', encoding='utf-8') as f:
            f.write(json.dumps(row) + '\n')
except Exception:
    pass
sys.exit(0)
