#!/usr/bin/env python3
"""Project-bound headless Codex endpoint. No invocation while staged or paused."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from training.pipeline_control import require_running
from training import wiki_gate as gate
from training import campaign_alignment
CODEX='/path/to/.local/share/mycelium/tools/codex/0.156.1/bin/codex'


def research_timing(activation_id):
    """Read the scheduler's active settings at dispatch, never a saved TODO timer."""
    sys.path.insert(0,str(ROOT/'pipeline/runtime'))
    from mission_hub.config import load_config_bundle
    from mission_hub.lab import LabStore
    from mission_hub.store import MissionHubStore
    bundle=load_config_bundle(ROOT/'pipeline/runtime/config/mission_hub')
    store=MissionHubStore(ROOT/'.lab/mission-hub/mission-hub.sqlite3')
    settings=LabStore(store,bundle).active_settings(bundle)
    seconds=int(settings['orchestration']['strategic_boundary_cooldown_seconds'])
    with store._connect() as db:
        row=db.execute('SELECT a.continuation,r.finished_at FROM workflow_activations a '
                       'JOIN research_activations r ON r.id=a.cycle WHERE a.id=?',
                       (activation_id,)).fetchone()
    continuation=bool(row and row['continuation'])
    return {'source':'active_settings.orchestration.strategic_boundary_cooldown_seconds',
            'cooldown_seconds':seconds,'cooldown_starts':'workflow_finished_at',
            'mode':'administrative_continuation' if continuation else 'substantive_cycle',
            'substantive_not_before':None, 'cooldown_pending':True}


TIMING_INSTRUCTION = '''Research timing is supplied in observation.research_timing from live Lab settings at dispatch.
It overrides all cadence numbers and scheduler deadlines in TODOs, previous reports and historical documentation.
For substantive_cycle, the scheduler has admitted this activation: do useful substantive work now, subject to live pause state, scientific gates and actual dependencies. Do not wait on a deadline remembered in the TODO.
For administrative_continuation, complete the same workflow, including related planning, implementation, review, experiments and result filing through the existing gates. Register real asynchronous dependencies. Do not open an unrelated research cycle. No cooldown is running yet, and historical instructions to defer remaining follow-up work to another paced cycle are obsolete.
One run includes all follow-ups. The scheduler starts the full cooldown only after the entire workflow completes. Do not calculate another cooldown or sleep/poll in this invocation.
In updated_todo, remove stale scheduling deadlines and fixed cadence values; refer to live Lab settings and observation.research_timing instead. Preserve research tasks, evidence, actual dependencies and scientific timing requirements.'''


def refresh_timing(prompt):
    prefix,body=prompt.split('Current activation data:',1)
    body=body.lstrip()
    task,end=json.JSONDecoder().raw_decode(body)
    timing=research_timing(task['activation_id'])
    observation=task.setdefault('observation',{})
    observation['research_timing']=timing
    observation['heartbeat_seconds']=timing['cooldown_seconds']
    if timing['mode']=='administrative_continuation':
        observation.setdefault('workflow_continuation',{})['substantive_not_before']=timing['substantive_not_before']
    return prefix+'Current activation data:\n'+json.dumps(task,ensure_ascii=False,sort_keys=True)+body[end:]


def prepare(args,prompt):
    if not args or args[0]!='exec':raise ValueError('Only fresh codex exec is supported')
    if 'resume' in args or 'fork' in args:raise ValueError('Fresh invocations only')
    research='Current activation data:' in prompt and '"project_root": "'+str(ROOT)+'"' in prompt
    # Preserve the caller's explicit output/schema paths before changing cwd.
    for name in ('--output-last-message','--output-schema'):
        if name in args:
            i=args.index(name)+1
            p=Path(args[i]).resolve()
            if not p.is_relative_to(ROOT):raise ValueError('Output/schema must belong to Mycelium')
            args[i]=str(p)
    if '-C' in args:
        i=args.index('-C')+1
        if not Path(args[i]).resolve().is_relative_to(ROOT):raise ValueError('Working directory outside Mycelium')
        if research:args[i]=str(ROOT)
    else:args.extend(['-C',str(ROOT)])
    if '--ephemeral' not in args:args.insert(1,'--ephemeral')
    if research:
        prompt=refresh_timing(prompt)
        prompt+='\n\nCurrent project instructions:\n'+(ROOT/'AGENTS.md').read_text()
        prompt+=campaign_alignment.prompt_context(ROOT)
        prompt+='\n\nAuthoritative research timing:\n'+TIMING_INSTRUCTION
    if len(prompt.encode())>96000:raise ValueError('Invocation exceeds 96KB application prompt budget; compact it first')
    return args,prompt,research


def main():
    require_running(ROOT)
    args,prompt,research=prepare(sys.argv[1:],sys.stdin.read())
    run=ROOT/'.lab/codex-dispatch'/uuid.uuid4().hex;run.mkdir(parents=True)
    gate.durable(run/'prompt.txt',prompt.encode())
    gate.durable(run/'request.json',gate.encoded({'args':args,'prompt_bytes':len(prompt.encode()),'prompt_sha256':hashlib.sha256(prompt.encode()).hexdigest(),'research':research}))
    try:
        result=subprocess.run([CODEX,*args],input=prompt,text=True,timeout=3500)
        code=result.returncode
        if code==0 and research:
            output=json.loads(Path(args[args.index('--output-last-message')+1]).read_text())
            task,_=json.JSONDecoder().raw_decode(prompt.split('Current activation data:',1)[1].lstrip())
            receipt=campaign_alignment.check_output(ROOT,task['campaign_id'],output)
            gate.durable(run/'successor-check.json',gate.encoded(receipt))
    except Exception as exc:
        gate.durable(run/'failure.json',gate.encoded({'error':str(exc)}));raise
    gate.durable(run/'result.json',gate.encoded({'returncode':code}))
    return code

if __name__=='__main__':
    try:raise SystemExit(main())
    except (ValueError,OSError) as exc:raise SystemExit('Mycelium dispatch blocked: '+str(exc))
