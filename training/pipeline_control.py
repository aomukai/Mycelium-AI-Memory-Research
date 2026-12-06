"""Fail closed until the operator selects this profile and resumes its Lab."""
import json
import sqlite3
import socket


def require_running(root):
    profile=json.loads((root/'pipeline/profile.json').read_text())
    if socket.gethostname().split('.')[0] != profile['execution_host']:
        raise ValueError('Personal Mycelium execution belongs on '+profile['execution_host'])
    if not profile.get('selected'):
        raise ValueError('Personal Mycelium pipeline is staged, not selected; no execution authorized')
    db=root/'.lab/mission-hub/mission-hub.sqlite3'
    with sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True) as conn:
        row=conn.execute("SELECT desired_state,applied_state FROM pipeline_control WHERE id='pipeline'").fetchone()
    if row != ('running','running'):
        raise ValueError('Personal Mycelium pipeline is paused')
