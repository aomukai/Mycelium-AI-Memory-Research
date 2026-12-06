#!/usr/bin/env python3
"""Register one exact asynchronous dependency for the current research activation."""
import argparse
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'pipeline/runtime')]
from training.pipeline_control import require_running
from mission_hub.store import MissionHubStore
from mission_hub.workflow_wake import register
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--activation',required=True)
    group=p.add_mutually_exclusive_group(required=True)
    group.add_argument('--handoff');group.add_argument('--experiment')
    a=p.parse_args();require_running(ROOT)
    print(json.dumps(register(MissionHubStore(ROOT/'.lab/mission-hub/mission-hub.sqlite3'),ROOT,a.activation,'filing' if a.handoff else 'experiment',a.handoff or a.experiment),indent=2))
