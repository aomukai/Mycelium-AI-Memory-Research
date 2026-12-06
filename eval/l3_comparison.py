"""Small, gated matched literal-storage/traversal comparison.

Public episodes/questions and evaluator rubrics are separate input files. No
scientific work occurs on import. All provider calls use fresh bounded LunaCore.
"""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import time

from mycelium.store import Store
from mycelium.retrieval import describe
from mycelium.recall_session import start, advance, open_store
from mycelium.luna_core import LunaCore
from training import wiki_gate as gate
from .l3_trace import capture_decision
from .l3_runner import run_trial, exclusive

MODULE = 'eval.l3_comparison'
ARMS = ('learned_traverse', 'explicit_traverse', 'learned_initial',
        'explicit_initial', 'learned_no_payload', 'explicit_no_payload',
        'explicit_exhaustive')


class ExplicitStore(Store):
    def recall(self, id, *, payload=True):
        row = self.db.execute('SELECT * FROM memories WHERE id=?', (id,)).fetchone()
        if row is None:
            raise KeyError(id)
        result = {key: row[key] for key in ('id','cluster','event_time','added_time','source')}
        if not payload:
            return {**result, 'text':None, 'payload_disabled':True, 'weight_bytes_read':0}
        if row['reader'] != 'explicit-utf8-v1' or hashlib.sha256(row['weights']).hexdigest() != row['payload_hash']:
            raise ValueError('Explicit record integrity failure')
        return {**result,'text':row['weights'].decode('utf-8'),'weight_bytes_read':len(row['weights'])}


def explicit_open(path):
    store = open_store(path)
    store.__class__ = ExplicitStore
    return store


def build_stores(directory, episodes, links):
    """Called only by the guarded command; learning belongs to the experiment."""
    learned = Store(directory/'learned.sqlite3')
    explicit = Store(directory/'explicit.sqlite3')
    training = []
    begin = time.monotonic()
    try:
        for episode in episodes:
            training.append(learned.teach(**{key:episode[key] for key in
                ('id','text','cluster','event_time','source','added_time')}))
            describe(learned,episode['id'],episode['tags'])
            row = dict(learned.db.execute('SELECT * FROM memories WHERE id=?',(episode['id'],)).fetchone())
            raw = episode['text'].encode('utf-8')
            row.update(reader='explicit-utf8-v1', weights=raw, weight_hash=hashlib.sha256(raw).hexdigest())
            with explicit.db:
                explicit.db.execute('INSERT INTO memories VALUES (?,?,?,?,?,?,?,?,?,?)',tuple(row.values()))
            describe(explicit,episode['id'],episode['tags'])
        for src,dst,relation in links:
            learned.connect(src,dst,relation)
            explicit.connect(src,dst,relation)
        # Temporal metadata are shared; older edges are excluded by this L3 policy.
        for row in learned.db.execute("SELECT src,dst,relation FROM links WHERE relation='older'"):
            with explicit.db:
                explicit.db.execute('INSERT OR IGNORE INTO links VALUES (?,?,?)',tuple(row))
    finally:
        learned.close()
        explicit.close()
    return {'training':training,'build_seconds':time.monotonic()-begin,
            'logical_payload_bytes':sum(len(e['text'].encode('utf-8')) for e in episodes),
            'physical_database_bytes':{kind:(directory/(kind+'.sqlite3')).stat().st_size
                                       for kind in ('learned','explicit')},
            'metadata_bytes':None,'retained_originals':'public input episodes; excluded from learned recall',
            'storage_scope':'database sizes include shared metadata and SQLite overhead'}


def callbacks(session, db, question, arm):
    opener = open_store if arm.startswith('learned') else explicit_open
    exhaustive = arm == 'explicit_exhaustive'
    payload = not arm.endswith('no_payload')
    links = not arm.endswith('initial') and not exhaustive
    def read_state():
        return json.loads((session/'state.json').read_text())
    def initialize():
        begin = time.monotonic()
        if exhaustive:
            # Separate availability diagnostic; never included in matched contrasts.
            from mycelium.recall_session import emit
            store = opener(db)
            try:
                session.mkdir(parents=True,exist_ok=False)
                ids = [r['id'] for r in store.db.execute('SELECT id FROM memories ORDER BY id')]
                if len(ids)>8:
                    raise ValueError('Exhaustive diagnostic exceeds declared small-store cap')
                state = dict(version=1,store=str(db.resolve()),store_sha256=gate.digest(db.read_bytes()),
                             question=question,payload=True,follow_links=False,max_cells=8,max_rounds=3,
                             rounds=0,status='running',history=[],evidence=[store.recall(id) for id in ids])
                state['weight_bytes_read'] = sum(m['weight_bytes_read'] for m in state['evidence'])
                emit(session,store,state)
            finally:
                store.close()
        else:
            start(session,db,question,payload=payload,follow_links=links,max_cells=8,
                  max_rounds=3,opener=opener,initial_links=links)
        return dict(elapsed_seconds=time.monotonic()-begin,core_invocations=0,
                    input_tokens=0,output_tokens=0,provider_cost=0,
                    weight_bytes_read=read_state()['weight_bytes_read'])
    def capture():
        store = opener(db)
        try:
            captured = capture_decision(store,read_state())
            # Physical byte accounting identifies storage format; keep it local.
            captured['request'] = deepcopy(captured['request'])
            for memory in captured['request']['evidence']:
                memory.pop('weight_bytes_read',None)
            return captured
        finally:
            store.close()
    return dict(initialize=initialize,capture=capture,
                apply=lambda response:advance(session,response,opener=opener),read_state=read_state)


def main():
    gate.guard(MODULE)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs',required=True)
    parser.add_argument('--rubrics',required=True)
    parser.add_argument('--output',required=True)
    args=parser.parse_args()
    root=gate.ROOT
    inputs=gate.inside(root,args.inputs)
    rubric_path=gate.inside(root,args.rubrics)
    output=gate.inside(root,args.output)
    public=json.loads(inputs.read_text())
    hidden=json.loads(rubric_path.read_text())
    if len(public['episodes'])>8 or len(public['questions'])!=2:
        raise ValueError('This diagnostic requires two questions and at most eight records')
    # No continuation/recovery: a failed operation is inspected and filed first.
    output.mkdir(parents=True,exist_ok=False)
    with exclusive(output):
        accounting=build_stores(output,public['episodes'],public['links'])
        gate.durable(output/'storage-accounting.json',gate.encoded(accounting))
        manifest=gate.implementation_hashes(root)
        for path in (inputs,rubric_path,output/'learned.sqlite3',output/'explicit.sqlite3'):
            manifest[str(path.relative_to(root))]=gate.digest(path.read_bytes())
        gate.durable(output/'input-manifest.json',gate.encoded(manifest))
        results=[]
        for question in public['questions']:
            # Counterbalance arm order across the two paired questions.
            arms=ARMS if not results else tuple(reversed(ARMS))
            for arm in arms:
                trial=output/(question['id']+'-'+arm)
                db=output/('learned.sqlite3' if arm.startswith('learned') else 'explicit.sqlite3')
                result=run_trial(module=MODULE,root=root,directory=trial,
                    session_id=question['id']+'-'+arm,max_attempts=3,
                    identity={'external_artifacts':manifest,'arm':arm,'question_id':question['id'],
                              'model':'gpt-6-luna','interface':'luna-core-v1'},
                    core=LunaCore(trial/'core'),rubric=hidden[question['id']],
                    **callbacks(trial/'session',db,question['question'],arm))
                results.append({'question':question['id'],'arm':arm,'score':result['sha256']})
                gate.durable(output/'completed.json',gate.encoded(results))
                if result['value']['result']['score']['status']=='failed':
                    raise RuntimeError('Trial failed; abort comparison without retries')


if __name__=='__main__':
    main()
