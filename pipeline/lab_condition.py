#!/usr/bin/env python3
"""Report a recoverable pause, escalate a stop, or record verified recovery."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'pipeline/runtime')]
from mission_hub.store import MissionHubStore
from mission_hub import lab_condition
from training.wiki_gate import require_execution_host
if __name__=='__main__':
    require_execution_host()
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('state',choices=['status','paused','stopped','resolve']);p.add_argument('--summary');p.add_argument('--action');p.add_argument('--evidence');p.add_argument('--id');p.add_argument('--reason');a=p.parse_args()
    s=MissionHubStore(ROOT/'.lab/mission-hub/mission-hub.sqlite3')
    if a.state=='status':result=lab_condition.status(s)
    elif a.state=='resolve':result=lab_condition.resolve(s,a.id,a.reason or '')
    else:
        if a.evidence:
            f=(ROOT/a.evidence).resolve()
            if not f.is_relative_to(ROOT) or not f.is_file():p.error('Evidence must be an existing project file')
        result=lab_condition.set_condition(s,a.state,a.summary or '',action=a.action,evidence=a.evidence)
    print(json.dumps(result,indent=2))
