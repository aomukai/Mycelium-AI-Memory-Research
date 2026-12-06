"""Persistent operational condition, separate from scientific results and pacing."""
import json
import uuid
from .store import utc_now

KEY='personal_mycelium:operational_condition'


def current(store):
    with store._connect() as db:
        row=db.execute('SELECT value FROM metadata WHERE key=?',(KEY,)).fetchone()
    return json.loads(row[0]) if row else None


def set_condition(store,state,summary,*,action=None,evidence=None,actor='researcher'):
    if state not in ('paused','stopped'): raise ValueError('Expected paused or stopped')
    if not summary.strip() or len(summary)>500: raise ValueError('Provide a short plain-language summary')
    if state=='stopped' and not action: raise ValueError('A stop needs a concrete requested operator action')
    old=current(store)
    if old and old['state']=='stopped' and state=='paused':raise ValueError('Resolve the existing stop explicitly first')
    value={'id':str(uuid.uuid4()),'state':state,'summary':summary,'action_needed':action if state=='stopped' else None,'evidence':evidence,'updated_at':utc_now()}
    with store.transaction() as db:
        db.execute('INSERT INTO metadata(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(KEY,json.dumps(value)))
        store._event(db,'pipeline','pipeline','lab.condition_changed',actor,value)
    if state=='stopped':store.request_pipeline_state('paused',actor=actor+':stop')
    return value


def resolve(store,condition_id,reason,*,actor='researcher'):
    if not reason.strip():raise ValueError('Explain the verified recovery')
    with store.transaction() as db:
        row=db.execute('SELECT value FROM metadata WHERE key=?',(KEY,)).fetchone()
        if not row or json.loads(row[0])['id']!=condition_id:raise ValueError('Condition changed; inspect before clearing it')
        db.execute('DELETE FROM metadata WHERE key=?',(KEY,))
        store._event(db,'pipeline','pipeline','lab.condition_resolved',actor,{'id':condition_id,'reason':reason})
    # Never silently undo a manual pause or restart a stopped lab.
    return {'resolved':condition_id,'pipeline_resumed':False}


def status(store):
    explicit=current(store)
    if explicit:return explicit
    with store._connect() as db:
        request=db.execute("SELECT q.request_json,EXISTS(SELECT 1 FROM research_operator_messages m WHERE m.lab_id=q.lab_id AND m.delivered_at IS NULL) AS replied FROM research_operator_requests q JOIN research_labs l ON l.id=q.lab_id WHERE l.state='active' ORDER BY q.created_at DESC LIMIT 1").fetchone()
        last=db.execute("SELECT a.status,a.failure_json,a.decision_job_id FROM research_activations a JOIN research_labs l ON l.id=a.lab_id WHERE l.state='active' ORDER BY a.created_at DESC LIMIT 1").fetchone()
        waiting=db.execute("SELECT 1 FROM jobs j WHERE j.status='queued' AND EXISTS(SELECT 1 FROM events e WHERE e.entity_id=j.id AND e.event_type='job.provider_outage_wait_scheduled') LIMIT 1").fetchone()
        machine=db.execute("SELECT maintenance_mode FROM machines WHERE id='mission-hub'").fetchone()
        active_config=db.execute("SELECT id FROM config_snapshots WHERE state='active'").fetchone()
        mismatched=db.execute("SELECT 1 FROM deployments WHERE status='active' AND machine_id='mission-hub' AND config_snapshot_id!=? LIMIT 1",(active_config[0],)).fetchone() if active_config else None
        incident=db.execute("SELECT state FROM recovery_incidents WHERE job_id=? AND closed_at IS NULL ORDER BY updated_at DESC LIMIT 1",(last['decision_job_id'],)).fetchone() if last else None
    if mismatched:return {'state':'stopped','summary':'The lab software and its settings do not match. New work cannot start.','action_needed':'Open a Codex session to repair the deployment.','source':'deployment'}
    if last and last['status']=='failed' and incident and incident['state'] in ('blocked','escalated'):
        return {'state':'stopped','summary':'Automatic recovery could not resolve the current problem.','action_needed':'Open a Codex session to inspect the failed task and repair it.','source':'recovery_blocked'}
    if request:
        data=json.loads(request['request_json'])
        if not request['replied']:return {'state':'stopped','summary':'The lab needs your help before it can continue.','action_needed':data.get('question'),'source':'operator_request'}
        return {'state':'paused','summary':'Your reply is waiting for the lab to continue.','action_needed':None,'source':'operator_reply'}
    control=store.pipeline_control()
    if control['effective_state'] in ('paused','pausing'):
        return {'state':'paused','summary':'The current task will finish, then the lab will pause.' if control['effective_state']=='pausing' else 'The lab is paused. Saved work is safe.','action_needed':None,'source':'operator_pause'}
    if machine and machine[0]:return {'state':'paused','summary':'The execution computer is in maintenance mode. New experiments will wait.','action_needed':None,'source':'maintenance'}
    if waiting:return {'state':'paused','summary':'The model service is temporarily unavailable. The lab will retry automatically.','action_needed':None,'source':'provider_wait'}
    if last and last['status']=='failed':
        return {'state':'paused','summary':'The last attempt failed. The lab is waiting for its next recovery attempt.','action_needed':None,'source':'failed_activation'}
    return {'state':'running','summary':'The lab is running normally.','action_needed':None,'source':'normal'}


def require_science_ready(store):
    value=status(store)
    if value['state']!='running':raise ValueError('Scientific work is paused: '+value['summary'])
