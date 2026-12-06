"""Typed, once-only workflow continuations; no model calls or scientific gate changes."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = (Path(__file__).resolve().parent / '../../..').resolve()


def ensure(db):
    db.execute('CREATE TABLE IF NOT EXISTS workflow_cycles(id TEXT PRIMARY KEY, due TEXT NOT NULL, wakes INTEGER NOT NULL DEFAULT 0)')
    db.execute('CREATE TABLE IF NOT EXISTS workflow_activations(id TEXT PRIMARY KEY, cycle TEXT NOT NULL, continuation INTEGER NOT NULL)')
    db.execute('CREATE TABLE IF NOT EXISTS workflow_waits(source TEXT PRIMARY KEY, lab TEXT NOT NULL, kind TEXT NOT NULL, target TEXT NOT NULL, fingerprint TEXT NOT NULL, status TEXT NOT NULL, event TEXT, resumed_by TEXT)')


def complete(db, activation, due):
    ensure(db)
    previous = db.execute('SELECT c.id FROM workflow_activations a JOIN workflow_cycles c ON c.id=a.cycle WHERE a.id=? AND a.continuation=1', (activation,)).fetchone()
    if previous:
        db.execute('UPDATE workflow_cycles SET due=? WHERE id=?', (due, previous[0]))
        return due  # The final follow-up starts the full cooldown.
    db.execute('INSERT OR IGNORE INTO workflow_cycles(id,due) VALUES(?,?)', (activation, due))
    db.execute('INSERT OR IGNORE INTO workflow_activations VALUES(?,?,0)', (activation, activation))
    return due


def begin(db, lab, activation):
    ensure(db)
    wake = db.execute("SELECT w.source,a.cycle FROM workflow_waits w JOIN workflow_activations a ON a.id=w.source WHERE w.lab=? AND w.status='woken' AND w.resumed_by IS NULL", (lab,)).fetchone()
    if wake:
        db.execute('INSERT INTO workflow_activations VALUES(?,?,1)', (activation, wake['cycle']))
        db.execute('UPDATE workflow_waits SET resumed_by=? WHERE source=?', (activation, wake['source']))
    # A normal scheduled or operator-triggered turn supersedes outstanding waits.
    db.execute("UPDATE workflow_waits SET status='superseded' WHERE lab=? AND status='armed'", (lab,))


def pending(db, lab_id):
    """A registered dependency owns the cycle even after its old deadline passes."""
    return db.execute("SELECT w.* FROM workflow_waits w JOIN research_activations r ON r.id=w.source "
                      "WHERE w.lab=? AND (w.status='armed' OR (w.status='woken' AND w.resumed_by IS NULL)) "
                      "AND r.status='complete' AND r.id=(SELECT id FROM research_activations "
                      "WHERE lab_id=? ORDER BY sequence DESC LIMIT 1)", (lab_id, lab_id)).fetchone()


def context(store, activation):
    with store.transaction() as db:
        ensure(db)
        row = db.execute('SELECT c.due,c.wakes FROM workflow_activations a JOIN workflow_cycles c ON c.id=a.cycle WHERE a.id=? AND a.continuation=1', (activation,)).fetchone()
        event = db.execute('SELECT kind,target,event FROM workflow_waits WHERE resumed_by=?', (activation,)).fetchone()
    return {'mode': 'administrative_continuation', 'substantive_not_before': None, 'cooldown_pending': True,
            'continuations_used': row['wakes'],
            'completion': dict(event) if event else None,
            'instruction': 'Resume the same research workflow after the verified dependency. Finish its related planning, implementation, review, experiment and result filing through all existing gates. Register the next exact asynchronous dependency if needed. Do not open a new campaign or unrelated research cycle. The full selected cooldown starts only after the last follow-up finishes; no cooldown is running during this workflow.'} if row else {'mode': 'substantive_cycle'}


def register(store, root, activation, kind, target):
    if str(root) not in sys.path: sys.path.insert(0,str(root))
    from training import wiki_gate as gate
    if kind == 'filing':
        path = (root / target).resolve()
        if not path.is_relative_to((root / 'wiki/inbox').resolve()) or not path.is_file():
            raise ValueError('Filing wait requires an existing project wiki/inbox handoff')
        data = path.read_bytes()
        if not data.strip() or '.draft.' in path.name:
            raise ValueError('Publish a complete nonempty handoff before registering its wait')
        target = str(path.relative_to(root)); fingerprint = hashlib.sha256(data).hexdigest()
    elif kind == 'experiment':
        if not re.fullmatch(r'MY-\d+', target): raise ValueError('Expected experiment ID')
        record = gate.state(root)['records'][target]
        run = record.get('run', {})
        if record['state'] not in ('running', 'result_pending') or not run.get('started_at'):
            raise ValueError('Wait only on an already accepted experiment')
        fingerprint = run['started_at']
    else: raise ValueError('Unknown wait kind')
    with store.transaction() as db:
        ensure(db)
        control = db.execute("SELECT desired_state,applied_state FROM pipeline_control WHERE id='pipeline'").fetchone()
        if tuple(control) != ('running','running'): raise ValueError('Lab is paused')
        row = db.execute('SELECT lab_id,status FROM research_activations WHERE id=?', (activation,)).fetchone()
        if not row or row['status'] not in ('deciding','applying'): raise ValueError('Register during the current activation')
        old = db.execute('SELECT * FROM workflow_waits WHERE source=?', (activation,)).fetchone()
        if old:
            if (old['kind'],old['target'],old['fingerprint']) != (kind,target,fingerprint):
                raise ValueError('One exact wait per activation; finish before continuing')
            return dict(old)
        cycle = db.execute('SELECT cycle FROM workflow_activations WHERE id=?', (activation,)).fetchone()
        if cycle and db.execute("SELECT 1 FROM workflow_waits w JOIN workflow_activations a ON a.id=w.source WHERE a.cycle=? AND w.status='woken' AND w.kind=? AND w.target=? AND w.fingerprint=?", (cycle[0],kind,target,fingerprint)).fetchone():
            raise ValueError('This dependency was already consumed in the current workflow')
        db.execute("INSERT INTO workflow_waits(source,lab,kind,target,fingerprint,status) VALUES(?,?,?,?,?,'armed')", (activation,row['lab_id'],kind,target,fingerprint))
        store._event(db,'research_lab',row['lab_id'],'workflow.wait_registered','researcher',{'activation':activation,'kind':kind,'target':target,'fingerprint':fingerprint})
    return {'status':'armed','kind':kind,'target':target}


def completion(root, wait):
    if str(root) not in sys.path: sys.path.insert(0,str(root))
    from training import wiki_gate as gate
    ledger = gate.state(root)
    if wait['kind'] == 'filing':
        for ref in reversed(ledger['receipts']):
            receipt = gate.check_receipt(root,ledger,ref['id'],check_pages=False)
            if any(x['path']==wait['target'] and x['sha256']==wait['fingerprint'] for x in receipt['inputs']):
                return 'receipt:' + ref['id']
    else:
        record = ledger['records'].get(wait['target'],{}); run = record.get('run',{})
        if run.get('started_at') != wait['fingerprint']: return None
        if run.get('ended_at') and record.get('state') in ('result_pending','completed'):
            return 'termination:' + run['ended_at'] + ':' + str(run.get('outcome'))
        # A killed launcher may not yet have written ended_at. Wake for recovery, never mark success.
        p = root / '.lab/operations' / (wait['target']+'-workstation-launch.json')
        if p.exists():
            launch = json.loads(p.read_text())
            expected = 'personal-mycelium-'+wait['target'].lower().replace('-','')+'.service'
            if launch.get('phase')=='launched' and launch.get('unit')==expected:
                result=subprocess.run(['systemctl','--user','show',expected,'--property=ActiveState','--value'],capture_output=True,text=True,timeout=5)
                if result.returncode==0 and result.stdout.strip() in ('inactive','failed'):
                    return 'service-terminated:recovery-required'
    return None


def maybe_wake(store, lab, now, root=ROOT, detect=completion):
    with store.transaction() as db:
        ensure(db)
        control = db.execute("SELECT desired_state,applied_state FROM pipeline_control WHERE id='pipeline'").fetchone()
        if tuple(control) != ('running','running'): return False
        if db.execute("SELECT 1 FROM research_operator_requests WHERE lab_id=?",(lab['id'],)).fetchone(): return False
        if db.execute("SELECT 1 FROM research_activations WHERE lab_id=? AND status IN ('observing','deciding','applying')",(lab['id'],)).fetchone(): return False
        ready = pending(db, lab['id'])
        if ready and ready['status'] == 'woken':
            lab['next_activation_at'] = now
            return True  # Resume a committed event after a scheduler restart.
        wait = db.execute("SELECT w.*,a.cycle,c.wakes,c.due FROM workflow_waits w JOIN research_activations r ON r.id=w.source JOIN workflow_activations a ON a.id=w.source JOIN workflow_cycles c ON c.id=a.cycle WHERE w.lab=? AND w.status='armed' AND r.status='complete' ORDER BY r.sequence DESC LIMIT 1",(lab['id'],)).fetchone()
        if not wait: return False
        latest=db.execute('SELECT id FROM research_activations WHERE lab_id=? ORDER BY sequence DESC LIMIT 1',(lab['id'],)).fetchone()
        if latest[0] != wait['source']: return False
        duplicate = db.execute("SELECT 1 FROM workflow_waits old JOIN workflow_activations a ON a.id=old.source WHERE a.cycle=? AND old.status='woken' AND old.kind=? AND old.target=? AND old.fingerprint=?", (wait['cycle'],wait['kind'],wait['target'],wait['fingerprint'])).fetchone()
        if duplicate: return False
        event = detect(root,dict(wait))
        if not event: return False
        db.execute("UPDATE workflow_waits SET status='woken',event=? WHERE source=?",(event,wait['source']))
        db.execute('UPDATE workflow_cycles SET wakes=wakes+1 WHERE id=?',(wait['cycle'],))
        db.execute('UPDATE research_labs SET next_activation_at=?,updated_at=? WHERE id=?',(now,now,lab['id']))
        store._event(db,'research_lab',lab['id'],'workflow.completion_wake','scheduler',{'source':wait['source'],'event':event,'substantive_due':wait['due']})
    lab['next_activation_at']=now
    return True
