import json
from pathlib import Path
import tempfile
import unittest
from mycelium.store import Store
from mycelium.retrieval import describe
from mycelium.recall_session import start, advance


class RecallSessionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.db=self.root/'memory.sqlite3'
        s=Store(self.db)
        for i,text in [('a','An opening.'),('b','A bridge.'),('c','An ending.')]:
            s.teach(i,text,'test',None,'test')
            describe(s,i,['start'] if i=='a' else [i])
        s.connect('a','b');s.connect('b','c');s.connect('c','a')
        s.close()

    def tearDown(self):self.tmp.cleanup()

    def test_resumed_traversal_and_citations(self):
        d=self.root/'session'
        req=start(d,self.db,'start')
        self.assertEqual([m['id'] for m in req['evidence']],['a','b'])
        req=advance(d,{'action':'recall','cell_id':'c','reason':'Need ending'})
        self.assertEqual(req['evidence'][-1]['text'],'An ending.')
        self.assertEqual(req['frontier'],[])  # cycle does not reopen read cells
        result=advance(d,{'action':'finish','answer':'An ending.','evidence_ids':['c'],'unresolved':''})
        self.assertEqual(result['status'],'finished')
        with self.assertRaises(ValueError):advance(d,{'action':'recall','cell_id':'a','reason':'again'})

    def test_invalid_response_does_not_change_state(self):
        d=self.root/'session';start(d,self.db,'start')
        old=(d/'state.json').read_bytes()
        for response in [{'action':'recall','cell_id':'outside','reason':'invented'}, {'action':'finish','answer':'x','evidence_ids':['c'],'unresolved':''}]:
            with self.assertRaises(ValueError):advance(d,response)
            self.assertEqual((d/'state.json').read_bytes(),old)

    def test_payload_ablation_and_budget(self):
        d=self.root/'session';req=start(d,self.db,'start',payload=False,max_rounds=1)
        self.assertTrue(all(m['text'] is None for m in req['evidence']))
        result=advance(d,{'action':'recall','cell_id':'c','reason':'Need ending'})
        self.assertEqual(result['status'],'budget_exhausted')
        state=json.loads((d/'state.json').read_text())
        self.assertEqual(state['weight_bytes_read'],0)
        self.assertEqual(len(state['evidence']),2)

    def test_store_change_stops_resume(self):
        d=self.root/'session';start(d,self.db,'start')
        with self.db.open('ab') as f:f.write(b'changed')
        with self.assertRaisesRegex(ValueError,'Store changed'):
            advance(d,{'action':'finish','answer':'unknown','evidence_ids':[],'unresolved':'unknown'})
