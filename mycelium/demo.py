"""Synthetic three-episode CPU smoke experiment; no core/model download."""
import json
from pathlib import Path
from .store import Store

EPISODES = [
    ('belief','As a child, I believed Santa brought the presents.','1985-12-24T00:00:00Z'),
    ('parent','As a parent, I put out the presents while my kids waited.','2020-12-24T00:00:00Z'),
    ('first','My dad first told me about Santa when I was little.','1980-12-24T00:00:00Z'),
]


def run(directory):
    directory=Path(directory); directory.mkdir(parents=True,exist_ok=True)
    db=directory/'memories.sqlite3'
    if db.exists(): raise ValueError('Choose a fresh directory; existing experiments are not overwritten')
    store=Store(db); teaching=[]; isolation=[]
    try:
        for id,text,date in EPISODES:
            before=store.hashes()
            teaching.append(store.teach(id,text,'santa',date,'synthetic-demo',
                                        added_time='2026-09-26T00:00:00Z'))
            after=store.hashes();isolation.append(all(after[k]==v for k,v in before.items()))
        store.close();store=Store(db)  # Reopen stored learned state for recall.
        before=store.hashes();full=store.walk('santa',limit=3)
        disabled=store.walk('santa',limit=3,payload=False)
        links_disabled=store.walk('santa',limit=3,follow_links=False)
        expected={id:text for id,text,_ in EPISODES}
        exact=all(r['text']==expected[r['id']] for r in full['memories']) and len(full['memories'])==3
        report={'experiment':'sealed-episodes-v1','synthetic':True,
                'scope':'Exact positional byte recall with supplied cluster/links. No semantic query learning or core inference.',
                'teaching':teaching,'prior_weights_unchanged_after_each_append':isolation,
                'exact_recall_after_reopen':exact,
                'event_order_correct':[r['id'] for r in full['memories']]==['parent','belief','first'],
                'read_only_recall':before==store.hashes(),'learned_memory':full,
                'payload_disabled':disabled,'links_disabled':links_disabled,
                'database_bytes':db.stat().st_size,
                'caveats':['Source episodes exist in this evaluation fixture, not in the recall store.',
                  'Returned bytes are reconstructed from fitted weights; hashes detect failed exact recall.',
                  'Fixed random position keys are an associative baseline, not semantic compression.',
                  'Times are warm local measurements, not physical disk I/O or core latency.',
                  'SQLite stores separate weight blobs transactionally; explicit pack/prefetch optimisation is untested.']}
        (directory/'report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
        if not (exact and all(isolation) and report['event_order_correct'] and report['read_only_recall']):
            raise ValueError('Experiment failed; inspect report.json')
        return report
    finally:store.close()
