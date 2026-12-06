"""Manual Luna filing receipts and a fail-closed experiment launcher (stdlib only).

This enforces the documented CLI workflow, not a security boundary against someone
editing the workspace or calling training primitives directly. Luna identity is an
orchestrator requirement; the local receipt records that attestation, not proof of it.
"""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
PLAN_FIELDS=('id','page','page_sha256','command','configuration','controls','implementation_hashes','inputs','input_hashes','target_alignment')


def now():return datetime.now(timezone.utc).isoformat()
def digest(data):return hashlib.sha256(data).hexdigest()
def encoded(value):return (json.dumps(value,ensure_ascii=False,indent=2,sort_keys=True)+'\n').encode()


def implementation_hashes(root):
    paths=list((root/'training').glob('*.py'))+list((root/'mycelium').glob('*.py'))+[p for p in (root/'eval').glob('*.py') if not p.name.startswith(('test_','report_','compare_','summarize_'))]
    return {str(p.relative_to(root)):digest(p.read_bytes()) for p in paths}


def durable(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(prefix='.'+path.name+'-',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f:f.write(data);f.flush();os.fsync(f.fileno())
        os.replace(name,path)
        d=os.open(path.parent,os.O_RDONLY)
        try:os.fsync(d)
        finally:os.close(d)
    finally:
        if os.path.exists(name):os.unlink(name)


def state(root):
    p=root/'wiki/registry.json'
    return json.loads(p.read_text()) if p.exists() else {'schema':1,'revision':0,'records':{},'active':None,'receipts':[]}


def escaped(s):return str(s).replace('|','\\|').replace('\n',' ')


def render(s):
    lines=['# Personal Mycelium wiki','',
           'Canonical experiment ledger, maintained by Luna. Generated from `registry.json`; edit through librarian intake.',
           '[Workflow](WORKFLOW.md) · [Librarian contract](CONTRACT.md) · [Findings](#findings)', '',
           '| ID | Status | Campaign | Result | Tags |','| --- | --- | --- | --- | --- |']
    for rid,r in sorted(s['records'].items()):
        if r['kind']=='finding':continue
        page=r['page'].removeprefix('wiki/')
        lines.append(f"| [{rid}]({page}) | {r['state']} | {escaped(r['campaign'])} | {escaped(r.get('result') or 'Not run / awaiting results')} | {escaped(', '.join(r.get('tags',[])))} |")
    lines+=['','## Findings','', '| ID | Finding | Tags |','| --- | --- | --- |']
    for rid,r in sorted(s['records'].items()):
        if r['kind']=='finding':
            lines.append(f"| [{rid}]({r['page'].removeprefix('wiki/')}) | {escaped(r['campaign'])} | {escaped(', '.join(r.get('tags',[])))} |")
    lines+=['',f"Registry revision: {s['revision']}. Active/result-pending campaign: {s['active'] or 'none'}.",
            'Ideas are not launch approvals. An empty inbox is not a filing receipt.','']
    return '\n'.join(lines).encode()


def save(root,s):
    durable(root/'wiki/registry.json',encoded(s))
    durable(root/'wiki/README.md',render(s))


@contextmanager
def locked(root):
    (root/'wiki').mkdir(parents=True,exist_ok=True)
    with (root/'wiki/.gate.lock').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX);yield


def inside(root,value,subdir=None):
    p=(root/value).resolve()
    base=(root/subdir).resolve() if subdir else root.resolve()
    if p==base or not p.is_relative_to(base):raise ValueError(f'path outside {subdir or root}: {value}')
    return p


def check_receipt(root,s,receipt_id,check_pages=True):
    ref=next((r for r in s['receipts'] if r['id']==receipt_id),None)
    if ref is None:raise ValueError('missing filing receipt')
    raw=inside(root,ref['path'],'wiki/receipts').read_bytes()
    if digest(raw)!=ref['sha256']:raise ValueError('receipt revision changed')
    receipt=json.loads(raw)
    if receipt['revision']>s['revision']:raise ValueError('uncommitted receipt')
    for entry in receipt['inputs']:
        p=inside(root,entry['path'],'wiki/inbox')
        if not p.exists() or p.stat().st_size!=0:raise ValueError('inbox cut not completed; use finish-cut')
    if check_pages:
        for item in receipt['pages']:
            if digest(inside(root,item['path'],'wiki').read_bytes())!=item['sha256']:
                raise ValueError('filed page revision changed; Luna must refile it')
    return receipt


def cut(root,receipt):
    # Preflight every source before cutting any: preserve later edits instead of deleting them.
    for entry in receipt['inputs']:
        raw=inside(root,entry['path'],'wiki/inbox').read_bytes()
        if raw and digest(raw)!=entry['sha256']:raise ValueError('inbox changed after receipt; preserve it for Luna')
    for entry in receipt['inputs']:
        p=inside(root,entry['path'],'wiki/inbox')
        if p.stat().st_size:durable(p,b'')


def ingest(root,inbox,metadata):
    with locked(root):
        s=state(root);source=inside(root,inbox,'wiki/inbox');meta=inside(root,metadata,'wiki/inbox')
        if source==meta:raise ValueError('source and metadata must differ')
        raw=source.read_bytes();meta_raw=meta.read_bytes()
        if not raw or not meta_raw:raise ValueError('nonempty source and metadata required')
        package=json.loads(meta_raw)
        if package.get('librarian')!='gpt-6-luna' or not package.get('agent_id'):raise ValueError('Luna librarian attestation required')
        records=package.get('records',[])
        if not records:raise ValueError('no records')
        receipt_id=secrets.token_hex(12);pages=[];seen=set()
        for supplied in records:
            r=dict(supplied);kind=r.pop('kind',package.get('kind'));rid=r['id']
            if rid in seen:raise ValueError('duplicate record in intake')
            seen.add(rid)
            if not re.fullmatch(r'MY-(?:N)?\d{4}',rid):raise ValueError('stable MY-NNNN or MY-NNNNN ID required')
            if kind not in ('history','idea','plan','result','finding','amend'):raise ValueError('unknown intake kind')
            old=s['records'].get(rid)
            is_finding=kind=='finding' or (kind=='amend' and old and old['kind']=='finding')
            expected='wiki/findings' if is_finding else 'wiki/campaigns'
            page=inside(root,r['page'],expected);content=page.read_bytes()
            if not content.strip() or rid not in content.decode():raise ValueError('nonempty identified wiki page required')
            if not is_finding and b'## Campaign' not in content:raise ValueError('Campaign section required')
            if kind in ('history','result') and (not r.get('result','').strip() or b'## Result' not in content):raise ValueError('result summary and Result section required')
            if not r.get('campaign','').strip():raise ValueError('campaign/finding summary required')
            if not r.get('sources'):raise ValueError('evidence paths required')
            for path in r['sources']:
                if not inside(root,path).exists():raise ValueError(f'missing evidence: {path}')
            if old and kind not in ('plan','result','finding','amend'):raise ValueError('ID already used')
            if old and kind in ('result','amend') and 'command' in r and r['command']!=old.get('command'):raise ValueError('cannot rewrite the recorded command')
            if 'campaign_alignment' in r:
                from training.campaign_alignment import validate as validate_alignment
                if not is_finding:raise ValueError('successor campaign alignment belongs in a Luna finding')
                validate_alignment(root,r['campaign_alignment'],successor=True)
                if r['campaign_alignment']['reviewer_run_id']!=package['agent_id']:raise ValueError('alignment must be written by this Luna invocation')
            if kind=='plan':
                from training.campaign_alignment import validate as validate_alignment
                validate_alignment(root,r.get('target_alignment'),require_aligned=True)
                if r['target_alignment']['reviewer_run_id']!=package['agent_id']:raise ValueError('plan alignment must be written by this Luna invocation')
                if s['active']:raise ValueError('file the previous result before deciding another plan')
                if old and old['state'] not in ('idea','ready'):raise ValueError('cannot replan a run already started')
                command=r.get('command')
                if not isinstance(command,list) or len(command)<2 or command[0]!='-m' or not all(isinstance(x,str) for x in command):raise ValueError('exact Python -m command array required')
                if not re.fullmatch(r'(?:training|eval)\.[a-z][a-z0-9_]*',command[1]) or command[1]=='training.wiki_gate':raise ValueError('invalid training module')
                module=root/(command[1].replace('.','/')+'.py')
                if not module.is_file():raise ValueError('missing training module')
                if not isinstance(r.get('configuration'),dict) or not r['configuration']:raise ValueError('explicit configuration object required')
                if not isinstance(r.get('controls'),list) or not r['controls']:raise ValueError('explicit controls list required')
                r['implementation_hashes']=implementation_hashes(root)
                if not isinstance(r.get('inputs',[]),list):raise ValueError('inputs must list dataset/checkpoint files')
                r['inputs']=r.get('inputs',[])
                r['input_hashes']={path:digest(inside(root,path).read_bytes()) for path in r['inputs']}
                r['state']='ready'
            elif kind=='result':
                if r.get('phase')=='prelaunch':
                    if not old or old['state']!='ready' or s['active'] is not None or 'run' in old:
                        raise ValueError('prelaunch failure requires an unstarted ready plan and no active run')
                    if r.get('outcome')!='failed' or 'run' in r:
                        raise ValueError('prelaunch result must be failed without fabricated run metadata')
                    receipt=check_receipt(root,s,old['plan_receipt'],check_pages=False)
                    approved=next((p for p in receipt['pages'] if p['id']==rid),{})
                    if approved.get('authorization')!={key:old.get(key) for key in PLAN_FIELDS}:
                        raise ValueError('prelaunch plan authorization does not match its receipt')
                    for key in (*PLAN_FIELDS,'plan_receipt'):
                        if key not in ('page_sha256',) and key in r and r[key]!=old.get(key):
                            raise ValueError('prelaunch result cannot rewrite the recorded plan')
                elif r.get('phase') is not None:
                    raise ValueError('unknown result phase')
                elif not old or old['state']!='result_pending' or s['active']!=rid:
                    raise ValueError('no pending run result for this ID')
                if r.get('outcome') not in ('successful','negative','inconclusive','failed','interrupted'):raise ValueError('explicit scientific/run outcome required')
                r={**old,**r,'state':'completed'};s['active']=None
            elif kind=='history':r['state']='completed';r['retrospective']=True
            elif kind=='idea':r['state']='idea'
            elif kind=='amend':
                if not old or old['state'] not in ('completed','idea','filed'):raise ValueError('amend only filed history/findings/ideas; refile ready plans as plan')
                r={**old,**r}
                if old['state']=='completed' and (not r.get('result') or b'## Result' not in content):raise ValueError('preserve the result when amending')
            else:r['state']='filed'
            r['kind']='finding' if is_finding else 'campaign'
            r['last_receipt']=receipt_id;r['page_sha256']=digest(content);r['filed_at']=now()
            r['page']=str(page.relative_to(root));r['librarian']=package['librarian']
            if kind=='plan':r['plan_receipt']=receipt_id
            if kind in ('result','history') or (kind=='amend' and r['state']=='completed'):r['result_receipt']=receipt_id
            s['records'][rid]=r;entry={'id':rid,'path':r['page'],'sha256':digest(content)}
            if 'campaign_alignment' in r:entry['campaign_alignment']=r['campaign_alignment']
            if kind=='plan':entry['authorization']={key:r.get(key) for key in PLAN_FIELDS}
            pages.append(entry)
        s['revision']+=1
        receipt={'schema':1,'id':receipt_id,'revision':s['revision'],'filed_at':now(),
                 'librarian':package['librarian'],'agent_id':package['agent_id'],'pages':pages,
                 'inputs':[{'path':str(source.relative_to(root)),'sha256':digest(raw)},
                           {'path':str(meta.relative_to(root)),'sha256':digest(meta_raw)}]}
        path=f'wiki/receipts/{receipt_id}.json';payload=encoded(receipt)
        durable(root/path,payload)
        s['receipts'].append({'id':receipt_id,'path':path,'sha256':digest(payload)})
        save(root,s)
        # Verify durable records and pages before any source content is removed.
        saved=state(root)
        if saved!=s or (root/'wiki/README.md').read_bytes()!=render(s):raise ValueError('registry/index verification failed')
        for p in pages:
            if digest((root/p['path']).read_bytes())!=p['sha256']:raise ValueError('page changed while filing')
        if digest((root/path).read_bytes())!=digest(payload):raise ValueError('receipt verification failed')
        cut(root,receipt)
        return receipt


def validate_filed_plan(root,s,rid):
    if s['active']:raise ValueError(f"previous campaign {s['active']} is running or awaiting a result")
    if (root/'wiki/README.md').read_bytes()!=render(s):raise ValueError('index does not match registry revision')
    busy=[str(p.relative_to(root)) for p in (root/'wiki/inbox').rglob('*') if p.is_file() and p.stat().st_size]
    if busy:raise ValueError('unfiled inbox: '+', '.join(busy))
    r=s['records'].get(rid)
    if not r or r['state']!='ready':raise ValueError('campaign has no filed, unconsumed plan')
    # A missing/corrupted prior result receipt must not silently grant green light.
    for previous in s['records'].values():
        if previous['state']=='completed':
            check_receipt(root,s,previous['result_receipt'],check_pages=False)
            if digest(inside(root,previous['page'],'wiki/campaigns').read_bytes())!=previous['page_sha256']:raise ValueError('completed result page changed; Luna must file an amendment')
    receipt=check_receipt(root,s,r['plan_receipt'],check_pages=False)
    if not any(p['id']==rid and p['sha256']==r['page_sha256'] for p in receipt['pages']):raise ValueError('plan receipt does not identify this revision')
    approved=next(p for p in receipt['pages'] if p['id']==rid)
    if approved.get('authorization')!={key:r.get(key) for key in PLAN_FIELDS}:raise ValueError('plan command/configuration does not match its receipt')
    if digest(inside(root,r['page'],'wiki/campaigns').read_bytes())!=r['page_sha256']:raise ValueError('plan page revision changed; Luna must refile it')
    if implementation_hashes(root)!=r['implementation_hashes']:
        raise ValueError('implementation changed since plan filing; Luna must refile the plan')
    for path,sha in r['input_hashes'].items():
        if digest(inside(root,path).read_bytes())!=sha:raise ValueError('dataset/checkpoint changed since plan filing')
    from training.campaign_alignment import validate as validate_alignment
    validate_alignment(root,r.get('target_alignment'),require_aligned=True)
    return r


def validate_ready(root,s,rid):
    db=root/'.lab/mission-hub/mission-hub.sqlite3'
    if db.exists():
        runtime=str(root/'pipeline/runtime')
        if runtime not in sys.path:sys.path.insert(0,runtime)
        from mission_hub.store import MissionHubStore
        from mission_hub.lab_condition import require_science_ready
        require_science_ready(MissionHubStore(db))
    from training.research_review import require_approval
    record=validate_filed_plan(root,s,rid)
    require_approval(root,record)
    return record


def audit(root,s):
    if (root/'wiki/README.md').read_bytes()!=render(s):raise ValueError('index differs from registry')
    for ref in s['receipts']:check_receipt(root,s,ref['id'],check_pages=False)
    for rid,r in s['records'].items():
        receipt=check_receipt(root,s,r['last_receipt'],check_pages=False)
        if not any(p['id']==rid and p['sha256']==r['page_sha256'] for p in receipt['pages']):raise ValueError('record revision not identified by receipt: '+rid)
        if digest(inside(root,r['page'],'wiki').read_bytes())!=r['page_sha256']:raise ValueError('unfiled page revision: '+rid)
    active=[rid for rid,r in s['records'].items() if r['state'] in ('running','result_pending')]
    if active!=([s['active']] if s['active'] else []):raise ValueError('active campaign state inconsistent')
    return {'revision':s['revision'],'verified_records':len(s['records']),'verified_receipts':len(s['receipts']),'active':s['active']}


def process_identity(pid):
    try:return Path(f'/proc/{pid}/stat').read_text().rsplit(')',1)[1].split()[19]
    except (OSError,IndexError):return None


def handoff(root,rid,r):
    p=root/f'wiki/inbox/{rid}-result.md'
    if not p.exists() or not p.stat().st_size:
        durable(p,(f"# Results handoff — {rid}\n\nCommand: {json.dumps(r['command'])}\n"
                   f"Exit code: {r['run'].get('exit_code')}\nOutcome: {r['run'].get('outcome')}\n"
                   f"Scientific review: {r['run'].get('scientific_review_id')} in .lab/research-review/journal.json\n\n"
                   'Researcher: add measured results, evidence paths, failures and limitations; then call Luna.\n'
                   'This execution status alone is not a filed scientific result.\n').encode())


def require_execution_host():
    if socket.gethostname().split('.')[0] != 'mycelium':
        raise ValueError('Personal Mycelium execution belongs on trainbox (mycelium)')


def require_pipeline_running():
    from training.pipeline_control import require_running
    require_running(ROOT)


def launch(root,rid):
    require_execution_host()
    require_pipeline_running()
    with locked(root):
        s=state(root);r=validate_ready(root,s,rid);token=secrets.token_hex(24)
        from training.research_review import require_approval
        review=require_approval(root,r)
        r['state']='running';r['run']={'token':token,'launcher_pid':os.getpid(),'process_identity':process_identity(os.getpid()),'started_at':now(),
            'command':r['command'],'plan_sha256':r['page_sha256'],
            'scientific_review_id':review['id'],'scientific_review_sha256':digest(encoded(review)),
            'source_hashes':implementation_hashes(root)}
        s['active']=rid;s['revision']+=1;save(root,s)
    env=os.environ.copy();env['MYCELIUM_WIKI_RUN_TOKEN']=token;env['MYCELIUM_WIKI_CAMPAIGN']=rid
    code=None;outcome='interrupted'
    try:
        with subprocess.Popen([sys.executable,*r['command']],cwd=root,env=env) as child:
            with locked(root):
                s=state(root);s['records'][rid]['run'].update(child_pid=child.pid,child_identity=process_identity(child.pid))
                s['revision']+=1;save(root,s)
            try:code=child.wait()
            except BaseException:
                child.kill();child.wait();raise
        outcome='finished' if code==0 else 'failed'
        return code
    finally:
        with locked(root):
            s=state(root);r=s['records'][rid]
            r['state']='result_pending';r['run'].update(exit_code=code,outcome=outcome,ended_at=now())
            r['run'].pop('token',None);s['revision']+=1;save(root,s);handoff(root,rid,r)
        if code != 0 and (root/'.lab/mission-hub/mission-hub.sqlite3').exists():
            runtime=str(root/'pipeline/runtime')
            if runtime not in sys.path:sys.path.insert(0,runtime)
            from mission_hub.store import MissionHubStore
            from mission_hub.lab_condition import current, set_condition
            store=MissionHubStore(root/'.lab/mission-hub/mission-hub.sqlite3')
            if not current(store):
                set_condition(store,'paused','An experiment stopped unexpectedly. The lab will diagnose the problem before starting another experiment.',evidence=f'wiki/inbox/{rid}-result.md',actor='experiment-service')
        print(f'{rid}: result pending. Hand wiki/inbox/{rid}-result.md to Luna before any new training.',file=sys.stderr)


def guard(module):
    require_execution_host()
    require_pipeline_running()
    # Help is read-only; all current guarded entry points use argparse.
    if sys.argv[1:] in (['--help'],['-h']):return
    s=state(ROOT);rid=os.environ.get('MYCELIUM_WIKI_CAMPAIGN');r=s['records'].get(rid,{})
    run=r.get('run',{})
    valid=(r.get('state')=='running' and s['active']==rid and run.get('token') and
           secrets.compare_digest(run['token'],os.environ.get('MYCELIUM_WIKI_RUN_TOKEN','')) and
           run.get('launcher_pid')==os.getppid() and r.get('command')==['-m',module,*sys.argv[1:]])
    if not valid:raise SystemExit('Training blocked: Luna must file a plan receipt; launch with python -m training.wiki_gate run --id MY-NNNN')
    receipt=check_receipt(ROOT,s,r['plan_receipt'],check_pages=False)
    if not any(p['id']==rid and p['sha256']==run['plan_sha256'] for p in receipt['pages']):raise SystemExit('Training blocked: plan receipt mismatch')
    approved=next(p for p in receipt['pages'] if p['id']==rid)
    if approved.get('authorization')!={key:r.get(key) for key in PLAN_FIELDS}:raise SystemExit('Training blocked: plan authorization changed')
    if digest(inside(ROOT,r['page'],'wiki/campaigns').read_bytes())!=run['plan_sha256']:raise SystemExit('Training blocked: plan revision changed')
    from training.research_review import require_approval
    review=require_approval(ROOT,r)
    if run.get('scientific_review_id')!=review['id'] or run.get('scientific_review_sha256')!=digest(encoded(review)):
        raise SystemExit('Training blocked: scientific review changed')
    for path,sha in run['source_hashes'].items():
        if digest(inside(ROOT,path).read_bytes())!=sha:raise SystemExit('Training blocked: implementation revision changed')
    for path,sha in r['input_hashes'].items():
        if digest(inside(ROOT,path).read_bytes())!=sha:raise SystemExit('Training blocked: dataset/checkpoint changed')


def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='action',required=True)
    q=sub.add_parser('ingest');q.add_argument('--inbox',required=True);q.add_argument('--metadata',required=True)
    q=sub.add_parser('run');q.add_argument('--id',required=True)
    q=sub.add_parser('check');q.add_argument('--id',required=True)
    sub.add_parser('status')
    sub.add_parser('audit')
    q=sub.add_parser('finish-cut');q.add_argument('--receipt',required=True)
    q=sub.add_parser('recover');q.add_argument('--id',required=True)
    a=p.parse_args()
    try:
        if a.action=='ingest':print(json.dumps(ingest(ROOT,a.inbox,a.metadata),ensure_ascii=False,indent=2))
        elif a.action=='run':raise SystemExit(launch(ROOT,a.id))
        elif a.action=='status':
            from training.research_review import status as review_status
            s=state(ROOT);print(json.dumps({'research_review':review_status(ROOT),'revision':s['revision'],'active':s['active'],'records':len(s['records']),
              'ready':[k for k,v in s['records'].items() if v['state']=='ready'],
              'nonempty_inbox':[str(p.relative_to(ROOT)) for p in (ROOT/'wiki/inbox').rglob('*') if p.is_file() and p.stat().st_size]},indent=2))
        elif a.action=='audit':
            with locked(ROOT):print(json.dumps(audit(ROOT,state(ROOT)),indent=2))
        elif a.action=='check':
            with locked(ROOT):validate_ready(ROOT,state(ROOT),a.id)
            print('Ready: filed plan and current scientific review verified; run still must reserve the gate.')
        elif a.action=='finish-cut':
            with locked(ROOT):
                s=state(ROOT);ref=next(r for r in s['receipts'] if r['id']==a.receipt)
                payload=(ROOT/ref['path']).read_bytes()
                if digest(payload)!=ref['sha256']:raise ValueError('receipt changed')
                receipt=json.loads(payload)
                for page in receipt['pages']:
                    if digest((ROOT/page['path']).read_bytes())!=page['sha256']:raise ValueError('filed page changed')
                save(ROOT,s);cut(ROOT,receipt);check_receipt(ROOT,s,a.receipt)
            print('Verified receipt; inbox cut completed.')
        elif a.action=='recover':
            with locked(ROOT):
                s=state(ROOT);r=s['records'][a.id]
                if r['state']!='running':raise ValueError('campaign is not running')
                run=r['run'];identity=process_identity(run['launcher_pid'])
                if identity is not None and identity==run.get('process_identity'):raise ValueError('launcher is still alive')
                if run.get('child_pid'):
                    child_identity=process_identity(run['child_pid'])
                    if child_identity is not None and child_identity==run.get('child_identity'):raise ValueError('training child is still alive')
                r['state']='result_pending';run.update(outcome='interrupted',exit_code=None,ended_at=now());run.pop('token',None)
                s['revision']+=1;save(ROOT,s);handoff(ROOT,a.id,r)
            print('Interrupted run recorded; Luna must file its result before further training.')
    except (ValueError,OSError,KeyError,StopIteration) as e:raise SystemExit(f'Wiki gate blocked: {e}')


if __name__=='__main__':main()
