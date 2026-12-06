"""Explicit human-tag index baseline, not learned semantic retrieval."""
import math
import re

STOP = set('a an the is are was were what which who why how do does did of on in and or to their his her they it have has had both two'.split())


def tokens(text):
    return set(re.findall(r'[\w]+',text.lower()))-STOP


def setup(store):
    store.db.execute('''CREATE TABLE IF NOT EXISTS descriptors (
      id TEXT REFERENCES memories(id), term TEXT NOT NULL, PRIMARY KEY(id,term))''')
    store.db.commit()


def describe(store,id,tags):
    setup(store)
    with store.db:
        store.db.execute('DELETE FROM descriptors WHERE id=?',(id,))
        for term in sorted(tokens(' '.join(tags))):
            store.db.execute('INSERT INTO descriptors VALUES (?,?)',(id,term))


def find(store,question,*,limit=4,payload=True,links=True):
    if not 1 <= limit <= 16:raise ValueError('Retrieval limit must be 1–16')
    terms=tokens(question)
    rows=store.db.execute('SELECT id,term FROM descriptors').fetchall()
    docs={}
    for row in rows:docs.setdefault(row['id'],set()).add(row['term'])
    freq={term:sum(term in ts for ts in docs.values()) for term in terms}
    score={id:sum(math.log(1+len(docs)/(1+freq[t])) for t in terms&ts)
           for id,ts in docs.items()}
    ranked=sorted((id for id in docs if score[id]>0),key=lambda id:(-score[id],id))
    # Reserve one bounded neighbour slot; no source text or evaluator answer keys.
    selected=ranked[:max(1,limit-1)] if links else ranked[:limit]
    if links:
        neighbours=[]
        for id in selected:
            for row in store.db.execute("SELECT dst FROM links WHERE src=? AND relation!='older' ORDER BY dst",(id,)):
                if row['dst'] not in selected:neighbours.append(row['dst'])
        candidates=sorted(set(neighbours),key=lambda id:(-score.get(id,0),id))
        for id in candidates+ranked:
            if len(selected)>=limit:break
            if id not in selected:selected.append(id)
    return {'selected':selected,'memories':[store.recall(id,payload=payload) for id in selected],
            'method':'human topic tags + lexical scoring + at most one association expansion',
            'ranked':ranked,'weight_bytes_read':sum(store.db.execute('SELECT length(weights) FROM memories WHERE id=?',(id,)).fetchone()[0] for id in selected) if payload else 0}
