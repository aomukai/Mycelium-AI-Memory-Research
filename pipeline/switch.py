#!/usr/bin/env python3
"""Switch the existing Lab services between profiles; preview unless --apply.

Selection starts the UI/paused daemon, never resumes research. The old profile
must already be paused and idle; accepted remote work is never interrupted.
"""
import argparse
import copy
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]
RUNTIME=ROOT/'pipeline/runtime'
sys.path.insert(0,str(RUNTIME))
from mission_hub.config import load_config_bundle
from mission_hub.store import MissionHubStore
from mission_hub.lab import LabStore
OLD_RUNTIME=Path('/path/to/.local/share/mycelium/releases/mission-hub/current')
OLD_DB=Path('/path/to/.local/share/mycelium/mission-hub/mission-hub.sqlite3')
NEW_DB=ROOT/'.lab/mission-hub/mission-hub.sqlite3'
PROFILE=ROOT/'pipeline/profile.json'
SERVICES=['mycelium-mission-hub-api.service','mycelium-mission-hub-daemon.service']


def state(db):
    with sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True) as c:
        return {'pipeline':c.execute("SELECT desired_state,applied_state FROM pipeline_control WHERE id='pipeline'").fetchone(),
                'live_jobs':c.execute("SELECT count(*) FROM jobs WHERE status IN ('leased','running')").fetchone()[0]}


def carry_settings(source_db,source_rt,target_db,target_rt):
    sb=load_config_bundle(source_rt/'config/mission_hub');tb=load_config_bundle(target_rt/'config/mission_hub')
    source=LabStore(MissionHubStore(source_db),sb).active_settings(sb)
    target=LabStore(MissionHubStore(target_db),tb)
    payload=copy.deepcopy(source);old=target.active_settings(tb)
    # Project prompt, endpoint and role identities must never follow the donor.
    payload['base_config_sha256']=tb.sha256;payload['prompts']=old['prompts']
    endpoints={p['id']:p['endpoint'] for p in old['providers']}
    for p in payload['providers']:
        if p['id'] in endpoints:p['endpoint']=endpoints[p['id']]
        elif p['kind']=='codex_cli':p['endpoint']=str(ROOT/'pipeline/codex_dispatch.py') if target_db==NEW_DB else '/path/to/.local/bin/codex'
    payload['visual']['store_root']=tb.visual['store_root']
    oldmodels={m['id']:m for m in old['models']};models={m['id']:m for m in payload['models']}
    for route in payload['routes']:
        if route['id']=='research-librarian':
            route['ordered_model_ids']=next(r['ordered_model_ids'] for r in old['routes'] if r['id']==route['id'])
            for mid in route['ordered_model_ids']:models[mid]=oldmodels[mid]
    payload['models']=list(models.values())
    return target.save_settings(tb,payload,action=None,actor='operator:project-switch')


def switch(target,*,apply=False):
    profile=json.loads(PROFILE.read_text())
    if profile.get('migration_state') == 'trainbox-canonical':
        raise ValueError('This workstation selector is retired after trainbox migration; coordinate canonical remote services before switching projects')
    current='mycelium' if profile['selected'] else 'filament'
    if target==current:return {'selected':current,'changed':False}
    source_db,source_rt=(NEW_DB,RUNTIME) if current=='mycelium' else (OLD_DB,OLD_RUNTIME)
    target_db,target_rt=(NEW_DB,RUNTIME) if target=='mycelium' else (OLD_DB,OLD_RUNTIME)
    snapshot=state(source_db)
    result={'current':current,'target':target,'source_state':snapshot,'target_state':state(target_db),'apply':apply,'research_will_resume':False}
    if not apply:return result
    if tuple(snapshot['pipeline'])!=('paused','paused') or snapshot['live_jobs']:
        raise ValueError('Pause the current Lab and let accepted work finish before switching')
    if tuple(state(target_db)['pipeline'])!=('paused','paused') or state(target_db)['live_jobs']:
        raise ValueError('Destination must be paused and idle')
    ledger=json.loads((ROOT/'wiki/registry.json').read_text())
    if ledger.get('active'):raise ValueError('Mycelium has active/result-pending experiment work')
    manifest=json.loads((RUNTIME/'RELEASE-MANIFEST.json').read_text())
    import hashlib
    for entry in manifest['source']['files']:
        if hashlib.sha256((RUNTIME/entry['path']).read_bytes()).hexdigest()!=entry['sha256']:
            raise ValueError('Prepared runtime changed; rebuild its deployment manifest before switching')
    # Filament work may survive the local control process. Inspect actual host.
    check=subprocess.run(['ssh','mycelium-trainbox',"cd /path/to/mycelium-filament && /path/to/.venvs/mycelium-cortex/bin/python -m training.wiki_gate status"],capture_output=True,text=True,check=True,timeout=20)
    if json.loads(check.stdout).get('active'):raise ValueError('Filament has active/result-pending work; reconcile before switching')
    remote=subprocess.run(['ssh','mycelium-trainbox','systemctl --user is-active mycelium-filament-librarian.service'],capture_output=True,text=True,timeout=20)
    if remote.returncode not in (0,3) or remote.stdout.strip() not in ('active','inactive','failed'):
        raise ValueError('Cannot establish remote librarian state')
    if remote.stdout.strip()=='active':raise ValueError('Let the remote librarian finish first')
    subprocess.run(['systemctl','--user','stop',*SERVICES],check=True)
    # Stop only the timer after proving there is no active librarian.
    subprocess.run(['ssh','mycelium-trainbox','systemctl --user stop mycelium-filament-librarian.timer'],check=True,timeout=20)
    subprocess.run(['systemctl','--user','stop','personal-mycelium-librarian.timer'],check=False,capture_output=True)
    # Recheck after stopping the timer: it may have fired during preflight.
    remote=subprocess.run(['ssh','mycelium-trainbox','systemctl --user is-active mycelium-filament-librarian.service'],capture_output=True,text=True,timeout=20)
    if remote.stdout.strip()=='active':
        subprocess.run(['systemctl','--user','start',*SERVICES],check=True)
        subprocess.run(['ssh','mycelium-trainbox','systemctl --user start mycelium-filament-librarian.timer'],check=True,timeout=20)
        raise ValueError('Librarian started during switch preflight; previous selection preserved, let it finish')
    result['settings']=carry_settings(source_db,source_rt,target_db,target_rt)
    for service in SERVICES:
        path=Path.home()/'.config/systemd/user'/f'{service}.d'/'mycelium-profile.conf'
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text('[Service]\nWorkingDirectory='+str(target_rt)+'\nExecStart=\nExecStart=/usr/bin/python3 -m mission_hub --config config/mission_hub '+('serve' if '-api.' in service else 'daemon')+'\nReadWritePaths='+str(ROOT if target=='mycelium' else OLD_DB.parent)+'\n')
    profile['selected']=target=='mycelium';PROFILE.write_text(json.dumps(profile,indent=2)+'\n')
    units=ROOT/'pipeline/units'
    for unit in units.glob('personal-mycelium-librarian.*'):
        (Path.home()/'.config/systemd/user'/unit.name).write_bytes(unit.read_bytes())
    subprocess.run(['systemctl','--user','daemon-reload'],check=True)
    subprocess.run(['systemctl','--user','start',*SERVICES],check=True)
    if target=='mycelium':subprocess.run(['systemctl','--user','start','personal-mycelium-librarian.timer'],check=True)
    else:subprocess.run(['ssh','mycelium-trainbox','systemctl --user start mycelium-filament-librarian.timer'],check=True,timeout=20)
    result['selected']=target
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('target',choices=['mycelium','filament']);p.add_argument('--apply',action='store_true');a=p.parse_args()
    print(json.dumps(switch(a.target,apply=a.apply),indent=2))
