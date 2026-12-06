"""Transactional metadata and sealed weight blobs. No originals stored here."""
from datetime import datetime, timezone
import hashlib
import sqlite3
import time
from . import memory


def timestamp(value):
    if value is None:
        return None
    dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if dt.tzinfo is None:
        raise ValueError('Dates require an explicit timezone; use null if unknown')
    return dt.astimezone(timezone.utc).isoformat()


class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.execute('PRAGMA foreign_keys=ON')
        self.db.executescript('''
        CREATE TABLE IF NOT EXISTS memories (
          id TEXT PRIMARY KEY, reader TEXT NOT NULL, weights BLOB NOT NULL,
          weight_hash TEXT NOT NULL, payload_hash TEXT NOT NULL, length INTEGER NOT NULL,
          cluster TEXT NOT NULL, event_time TEXT, added_time TEXT NOT NULL, source TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS links (
          src TEXT REFERENCES memories(id), dst TEXT REFERENCES memories(id),
          relation TEXT NOT NULL, PRIMARY KEY(src,dst,relation));
        CREATE TRIGGER IF NOT EXISTS sealed BEFORE UPDATE OF weights,reader,weight_hash,payload_hash,length
          ON memories BEGIN SELECT RAISE(ABORT,'sealed learned state'); END;
        ''')

    def close(self):
        self.db.close()

    def _order(self, cluster):
        return self.db.execute('''SELECT id FROM memories WHERE cluster=?
          ORDER BY event_time IS NULL, event_time DESC, added_time DESC, id''', (cluster,)).fetchall()

    def _relink(self, cluster):
        self.db.execute('''DELETE FROM links WHERE relation='older' AND
          src IN (SELECT id FROM memories WHERE cluster=?)''', (cluster,))
        ids = [r['id'] for r in self._order(cluster)]
        for src, dst in zip(ids, ids[1:]):
            self.db.execute('INSERT INTO links VALUES (?,?,?)', (src, dst, 'older'))

    def teach(self, id, text, cluster, event_time, source, added_time=None):
        if not all(isinstance(v, str) and v.strip() for v in (id, cluster, source)):
            raise ValueError('Nonempty ID, cluster and source required')
        event_time = timestamp(event_time)
        added_time = timestamp(added_time or datetime.now(timezone.utc).isoformat())
        start = time.perf_counter()
        blob, length, payload_hash = memory.learn(text)
        with self.db:
            self.db.execute('INSERT INTO memories VALUES (?,?,?,?,?,?,?,?,?,?)',
                (id, memory.READER, blob, hashlib.sha256(blob).hexdigest(), payload_hash,
                 length, cluster, event_time, added_time, source))
            self._relink(cluster)
        return {'id': id, 'training_seconds': time.perf_counter()-start,
                'weight_bytes': len(blob), 'original_bytes': length}

    def amend_metadata(self, id, *, event_time, cluster):
        date = timestamp(event_time)
        if not cluster.strip(): raise ValueError('Empty cluster')
        with self.db:
            row = self.db.execute('SELECT cluster FROM memories WHERE id=?',(id,)).fetchone()
            if row is None: raise KeyError(id)
            self.db.execute('UPDATE memories SET event_time=?,cluster=? WHERE id=?',(date,cluster,id))
            self._relink(row['cluster']); self._relink(cluster)

    def connect(self, src, dst, relation='associated'):
        if relation == 'older' or not relation.strip():
            raise ValueError('older links are maintained from dates')
        with self.db:
            self.db.execute('INSERT OR IGNORE INTO links VALUES (?,?,?)',(src,dst,relation))

    def hashes(self):
        return {r['id']: hashlib.sha256(r['weights']).hexdigest()
                for r in self.db.execute('SELECT id,weights FROM memories')}

    def recall(self, id, *, payload=True):
        fields = '*' if payload else 'id,cluster,event_time,added_time,source'
        row = self.db.execute(f'SELECT {fields} FROM memories WHERE id=?',(id,)).fetchone()
        if row is None: raise KeyError(id)
        result = {k: row[k] for k in ('id','cluster','event_time','added_time','source')}
        if not payload:
            return {**result, 'text': None, 'payload_disabled': True, 'weight_bytes_read': 0}
        if hashlib.sha256(row['weights']).hexdigest() != row['weight_hash']:
            raise ValueError('Weight integrity failure')
        raw = memory.recall(row['weights'], row['length'], row['reader'])
        if hashlib.sha256(raw).hexdigest() != row['payload_hash']:
            raise ValueError('Recall mismatch; no fabricated or source-text fallback')
        return {**result, 'text': raw.decode('utf-8'), 'weight_bytes_read': len(row['weights'])}

    def walk(self, cluster, *, limit=5, payload=True, follow_links=True, start=None):
        if not 1 <= limit <= 32: raise ValueError('Recall budget must be 1–32 hyphae')
        begin = time.perf_counter(); order = self._order(cluster)
        pending = [start] if start else ([order[0]['id']] if order else [])
        seen = set(); results = []
        while pending and len(results) < limit:
            id = pending.pop(0)
            if id in seen: continue
            seen.add(id); results.append(self.recall(id,payload=payload))
            if follow_links:
                pending.extend(r['dst'] for r in self.db.execute(
                    'SELECT dst FROM links WHERE src=? ORDER BY relation,dst',(id,)) if r['dst'] not in seen)
        return {'memories':results, 'hyphae_read':len(results),
                'weight_bytes_read':sum(r['weight_bytes_read'] for r in results),
                'seconds':time.perf_counter()-begin,
                'budget_exhausted':bool(set(pending)-seen),
                'selection':'explicit cluster/start; newest known event first, unknown dates last'}
