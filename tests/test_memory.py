import hashlib
import json
from unittest.mock import patch, MagicMock
import sqlite3
import tempfile
import unittest
from pathlib import Path
from mycelium.store import Store
from mycelium import memory
from mycelium.core import answer
from mycelium.demo import run


class MemoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'memory.sqlite3';self.s=Store(self.path);self.addCleanup(self.s.close)

    def teach(self,id,text,date,cluster='test'):
        return self.s.teach(id,text,cluster,date,'synthetic')

    def test_append_reopen_and_event_priority(self):
        self.teach('new','Later experience','2020-01-01T00:00:00Z');before=self.s.hashes()
        self.teach('old','Older experience added later','1980-01-01T00:00:00Z')
        self.assertEqual(before['new'],self.s.hashes()['new'])
        self.s.close();self.s=Store(self.path);self.addCleanup(self.s.close)
        recalled=self.s.walk('test')['memories']
        self.assertEqual([r['id'] for r in recalled],['new','old'])
        self.assertEqual(recalled[1]['text'],'Older experience added later')

    def test_metadata_edit_and_relink_preserve_weights(self):
        self.teach('a','A','2000-01-01T00:00:00Z');self.teach('b','B','2010-01-01T00:00:00Z')
        before=self.s.hashes();self.s.amend_metadata('a',event_time='2020-01-01T00:00:00Z',cluster='test')
        self.assertEqual(before,self.s.hashes())
        self.assertEqual([r['id'] for r in self.s.walk('test')['memories']],['a','b'])
        with self.assertRaises(sqlite3.IntegrityError):
            self.s.db.execute("UPDATE memories SET weights=x'00' WHERE id='a'")
        self.s.db.rollback()

    def test_cycles_budget_and_ablations(self):
        for i in range(5):self.teach(str(i),f'Episode {i}',f'200{i}-01-01T00:00:00Z')
        self.s.connect('0','4');self.assertEqual(self.s.walk('test',limit=8)['hyphae_read'],5)
        short=self.s.walk('test',limit=2);self.assertTrue(short['budget_exhausted'])
        self.assertEqual(short['hyphae_read'],2)
        self.assertEqual(self.s.walk('test',follow_links=False)['hyphae_read'],1)
        off=self.s.walk('test',payload=False)
        self.assertEqual(off['weight_bytes_read'],0);self.assertTrue(all(r['text'] is None for r in off['memories']))

    def test_failure_does_not_mutate_existing_store(self):
        self.teach('a','known','2000-01-01T00:00:00Z');before=self.s.hashes()
        with self.assertRaises(ValueError):self.teach('b','x'*97,None)
        with self.assertRaises(sqlite3.IntegrityError):self.teach('a','replacement',None)
        self.assertEqual(before,self.s.hashes());self.assertEqual(self.s.recall('a')['text'],'known')

    def test_unicode_unknown_dates_and_reader(self):
        self.teach('u','昔、サンタを信じていた。',None)
        self.teach('d','Dated','1980-01-01T00:00:00+09:00')
        self.assertEqual([r['id'] for r in self.s.walk('test')['memories']],['d','u'])
        self.assertEqual(self.s.recall('u')['text'],'昔、サンタを信じていた。')
        blob,n,_=memory.learn('hello')
        with self.assertRaises(ValueError):memory.recall(blob,n,'future-incompatible-reader')
        with self.assertRaises(ValueError):self.teach('bad','bad','1980-01-01')

    def test_no_plaintext_payload_in_store(self):
        text='A unique episode about a purple bicycle.'
        self.teach('a',text,None)
        self.assertNotIn(text.encode(),self.path.read_bytes())
        self.assertEqual(self.s.recall('a')['text'],text)

    def test_remote_core_rejected_before_network(self):
        with self.assertRaises(ValueError):answer('question',{},endpoint='https://example.com/v1',model='x')

    def test_local_core_contract_and_read_only_evidence(self):
        response=MagicMock();response.__enter__.return_value=response
        response.read.return_value=json.dumps({'choices':[{'message':{'content':'Recall [a]'}}]}).encode()
        opener=MagicMock();opener.open.return_value=response
        with patch('mycelium.core.build_opener',return_value=opener):
            result=answer('What happened?',{'memories':[{'id':'a','text':'Episode'}]},
                          endpoint='http://127.0.0.1:8080/v1',model='test-frozen-core')
        request=opener.open.call_args.args[0]
        self.assertEqual(request.full_url,'http://127.0.0.1:8080/v1/chat/completions')
        sent=json.loads(request.data)
        self.assertEqual(sent['model'],'test-frozen-core')
        self.assertEqual(sent['max_tokens'],384)
        self.assertEqual(json.loads(sent['messages'][1]['content'])['recollections']['memories'][0]['text'],'Episode')
        self.assertEqual(result['answer'],'Recall [a]')

    def test_demo_records_checks_and_no_overwrite(self):
        out=Path(self.tmp.name)/'run';r=run(out)
        self.assertTrue(r['exact_recall_after_reopen']);self.assertTrue(r['event_order_correct'])
        with self.assertRaises(ValueError):run(out)

if __name__=='__main__':unittest.main()
