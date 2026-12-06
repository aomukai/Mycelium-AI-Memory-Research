"""Fixed small dog-memory trial. Training fixture is never a retrieval fallback."""
import argparse
import hashlib
import json
from pathlib import Path
import time
from .store import Store
from .retrieval import describe,find
from .local_core import LocalCore


def run(fixture,output,model_path=None):
    fixture=Path(fixture);data=json.loads(fixture.read_text());out=Path(output)
    out.mkdir(parents=True,exist_ok=False)
    store=Store(out/'memories.sqlite3')
    report={'core_interface':'plain-evidence-v2','fixture_sha256':hashlib.sha256(fixture.read_bytes()).hexdigest(),
            'source_hashes':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in Path('mycelium').glob('*.py')},
            'status':'running','learning':[],'retrieval':[],'answers':[],
            'limitations':['Human-selected short statements, tags and links; no learned semantic retrieval.',
             'Exact position-to-byte reconstruction; no demonstrated compression or paraphrase learning.',
             'Direct evidence is a separately labelled oracle control. Metadata is an explicit ablation.',
             'No retries, prompt tuning or automatic answer grading; raw responses retained for review.']}
    def save():
        temp=out/'report.tmp';temp.write_text(json.dumps(report,indent=2,ensure_ascii=False));temp.replace(out/'report.json')
    save()
    try:
        for m in data['memories']:
            before=store.hashes()
            learned=store.teach(m['id'],m['text'],'dogs',None,data['source'])
            describe(store,m['id'],m['tags'])
            after=store.hashes()
            learned['prior_weights_unchanged']=all(after[k]==v for k,v in before.items())
            report['learning'].append(learned)
        for src,dst in data['links']:
            store.connect(src,dst);store.connect(dst,src)
        old=store.hashes();store.close();store=Store(out/'memories.sqlite3')
        report['cold_reopen_exact']=all(store.recall(m['id'])['text']==m['text'] for m in data['memories'])
        report['birthday_append_preserved_previous_weights']=report['learning'][-1]['prior_weights_unchanged']
        for q in data['questions']:
            begin=time.perf_counter();result=find(store,q['question'])
            report['retrieval'].append({'id':q['id'],'question':q['question'],'required':q['requires'],
                'required_evidence_found':set(q['requires'])<=set(result['selected']) if q['requires'] else None,
                'seconds':time.perf_counter()-begin,**result})
        save()
        if model_path:
            core=LocalCore(model_path)
            report['core']={'path':str(Path(model_path).resolve()),'device':'cpu','frozen':True,
                            'parameters':sum(p.numel() for p in core.model.parameters()),
                            'before_hash':core.fingerprint()}
            began=time.perf_counter()
            # All conditions share the same frozen model, prompt and token limit.
            for q,r in zip(data['questions'],report['retrieval']):
                for condition in ('none','direct','learned','metadata'):
                    if time.perf_counter()-began>480:
                        report['status']='time_budget_exhausted';save();return report
                    if condition=='none':memories=[]
                    elif condition=='direct':
                        # Unknown questions receive the full report as an oracle
                        # so abstention is not reduced to an empty-input exercise.
                        required=q['requires'] or [m['id'] for m in data['memories']]
                        memories=[{'id':m['id'],'text':m['text']} for m in data['memories'] if m['id'] in required]
                    elif condition=='learned':memories=[{'id':m['id'],'text':m['text']} for m in r['memories']]
                    else:memories=[{'id':m['id'],'text':None} for m in r['memories']]
                    answer=core.answer(q['question'],memories)
                    report['answers'].append({'id':q['id'],'question':q['question'],
                        'condition':condition,'evidence_ids':[m['id'] for m in memories],**answer})
                    save();print(q['id'],condition,answer['text'],flush=True)
            report['core']['after_hash']=core.fingerprint()
            report['core']['weights_unchanged']=report['core']['before_hash']==report['core']['after_hash']
        report['store_weights_unchanged_during_recall']=old==store.hashes()
        report['database_bytes']=(out/'memories.sqlite3').stat().st_size
        report['status']='completed';save();return report
    except Exception as e:
        report['status']='failed';report['error']=str(e);save();raise
    finally:store.close()

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--fixture',default='experiments/dogs.json')
    p.add_argument('--output',required=True);p.add_argument('--model-path')
    args=p.parse_args();run(args.fixture,args.output,args.model_path)
