import argparse
import json
import sqlite3
from .retrieval import find
from pathlib import Path
from .store import Store
from .demo import run
from .core import answer


def main():
    p=argparse.ArgumentParser(description='Manual personal Mycelium CPU prototype')
    sub=p.add_subparsers(dest='command',required=True)
    d=sub.add_parser('demo');d.add_argument('--output',required=True)
    t=sub.add_parser('teach');t.add_argument('--store',required=True);t.add_argument('--id',required=True)
    t.add_argument('--text-file',required=True);t.add_argument('--cluster',required=True)
    t.add_argument('--event-time');t.add_argument('--source',required=True)
    m=sub.add_parser('metadata');m.add_argument('--store',required=True);m.add_argument('--id',required=True)
    m.add_argument('--cluster',required=True);m.add_argument('--event-time')
    c=sub.add_parser('connect');c.add_argument('--store',required=True);c.add_argument('--src',required=True)
    c.add_argument('--dst',required=True);c.add_argument('--relation',default='associated')
    q=sub.add_parser('search');q.add_argument('--store',required=True);q.add_argument('--question',required=True)
    q.add_argument('--limit',type=int,default=4);q.add_argument('--no-payload',action='store_true')
    for name in ('recall','ask'):
        r=sub.add_parser(name);r.add_argument('--store',required=True);r.add_argument('--cluster',required=True)
        r.add_argument('--limit',type=int,default=5);r.add_argument('--start')
        r.add_argument('--no-payload',action='store_true');r.add_argument('--no-links',action='store_true')
        if name=='ask':
            r.add_argument('--question',required=True);r.add_argument('--endpoint',required=True)
            r.add_argument('--model',default='LFM2.5-1.2B-Instruct')
    a=p.parse_args()
    try:
        if a.command=='demo':result=run(a.output)
        else:
            if a.command!='teach' and not Path(a.store).is_file():
                raise ValueError('Store not found; run demo or teach first')
            s=Store(a.store)
            try:
                if a.command=='teach':
                    result=s.teach(a.id,Path(a.text_file).read_text(),a.cluster,a.event_time,a.source)
                elif a.command=='search':
                    result=find(s,a.question,limit=a.limit,payload=not a.no_payload)
                elif a.command=='metadata':
                    s.amend_metadata(a.id,event_time=a.event_time,cluster=a.cluster)
                    result={'id':a.id,'metadata_updated':True,'learned_weights_changed':False}
                elif a.command=='connect':
                    s.connect(a.src,a.dst,a.relation)
                    result={'src':a.src,'dst':a.dst,'relation':a.relation}
                else:
                    result=s.walk(a.cluster,limit=a.limit,start=a.start,payload=not a.no_payload,follow_links=not a.no_links)
                    if a.command=='ask':result={'retrieval':result,'core':answer(a.question,result,endpoint=a.endpoint,model=a.model)}
            finally:s.close()
        print(json.dumps(result,indent=2,ensure_ascii=False))
    except (ValueError,OSError,KeyError,sqlite3.Error) as e:p.exit(1,f'Error: {e}\n')

if __name__=='__main__':main()
