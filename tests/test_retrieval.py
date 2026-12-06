import tempfile
import unittest
from pathlib import Path
from mycelium.store import Store
from mycelium.retrieval import describe,find

class RetrievalTests(unittest.TestCase):
    def test_index_does_not_need_payload_and_payload_disable_abstains(self):
        with tempfile.TemporaryDirectory() as d:
            s=Store(Path(d)/'mem.sqlite3')
            try:
                s.teach('a','A hidden birthday on March 15.','dogs',None,'test')
                s.teach('b','Some other unrelated memory.','dogs',None,'test')
                describe(s,'a',['birthday','dogs']);describe(s,'b',['color','dogs'])
                s.connect('a','b')
                result=find(s,'When is the birthday?',limit=1)
                self.assertEqual(result['selected'],['a'])
                off=find(s,'When is the birthday?',limit=1,payload=False)
                self.assertEqual(off['selected'],['a']);self.assertIsNone(off['memories'][0]['text'])
                self.assertEqual(off['weight_bytes_read'],0)
                self.assertEqual(find(s,'unrelated-term-with-no-tags')['selected'],[])
            finally:s.close()
