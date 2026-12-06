"""Small synthetic backend/session checks, not scientific observations."""
import tempfile
from pathlib import Path
import unittest
import json
from unittest.mock import patch

from eval.l3_comparison import build_stores, callbacks, explicit_open
from mycelium.recall_session import open_store


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        episodes=[dict(id=id,text='Synthetic '+id,cluster=id,event_time=None,
                       added_time='2026-01-01T00:00:00Z',source='mechanical',
                       tags=['needle'] if id=='a' else [id]) for id in ('a','b','c')]
        self.costs=build_stores(self.root,episodes,[['a','b','associated'],['b','c','associated']])
        self.episodes=episodes

    def callbacks(self,arm):
        db=self.root/('learned.sqlite3' if arm.startswith('learned') else 'explicit.sqlite3')
        return callbacks(self.root/arm,db,'needle',arm)

    def test_backends_match_content_metadata_and_graph(self):
        a=open_store(self.root/'learned.sqlite3')
        b=explicit_open(self.root/'explicit.sqlite3')
        try:
            for id in ('a','b','c'):
                first=a.recall(id); second=b.recall(id)
                self.assertGreater(first.pop('weight_bytes_read'),second.pop('weight_bytes_read'))
                self.assertEqual(first,second)
            self.assertEqual([tuple(r) for r in a.db.execute('SELECT * FROM links')],
                             [tuple(r) for r in b.db.execute('SELECT * FROM links')])
        finally:
            a.close();b.close()

    def test_matched_initial_and_one_hop_then_finish(self):
        states=[]
        for arm in ('learned_traverse','explicit_traverse'):
            cb=self.callbacks(arm); cb['initialize']()
            self.assertEqual([m['id'] for m in cb['read_state']()['evidence']],['a','b'])
            self.assertEqual(cb['capture']()['request']['frontier'][0]['id'],'c')
            cb['apply'](dict(action='recall',cell_id='c',reason='missing evidence'))
            cb['apply'](dict(action='finish',answer='fixture',evidence_ids=['c'],unresolved=''))
            state=cb['read_state']()
            states.append([(e['id'],e['text']) for e in state['evidence']])
            self.assertEqual(state['status'],'finished')
        self.assertEqual(*states)

    def test_link_ablation_disables_initial_and_later_edges(self):
        cb=self.callbacks('explicit_initial'); cb['initialize']()
        self.assertEqual([m['id'] for m in cb['read_state']()['evidence']],['a'])
        self.assertEqual(cb['capture']()['request']['frontier'],[])
        with self.assertRaisesRegex(ValueError,'adjacent'):
            cb['apply'](dict(action='recall',cell_id='b',reason='gap'))

    def test_payload_ablation_preserves_navigation_only(self):
        for arm in ('learned_no_payload','explicit_no_payload'):
            cb=self.callbacks(arm); accounting=cb['initialize']()
            self.assertEqual(accounting['weight_bytes_read'],0)
            self.assertTrue(all(e['text'] is None for e in cb['read_state']()['evidence']))
            self.assertEqual(cb['capture']()['request']['frontier'][0]['id'],'c')

    def test_exhaustive_decodes_once_and_has_no_frontier(self):
        cb=self.callbacks('explicit_exhaustive'); accounting=cb['initialize']()
        state=cb['read_state']()
        self.assertEqual([e['id'] for e in state['evidence']],['a','b','c'])
        self.assertEqual(accounting['weight_bytes_read'],sum(len(e['text'].encode()) for e in state['evidence']))
        self.assertEqual(cb['capture']()['request']['frontier'],[])

    def test_complete_command_orchestrates_fourteen_trials_without_core(self):
        from eval.l3_comparison import main
        public=dict(episodes=self.episodes,links=[['a','b','associated'],['b','c','associated']],
                    questions=[dict(id=id,question='needle') for id in ('q1','q2')])
        rubric=dict(nodes=['a','b','c'],relevant_ids=['c'],facts={'fact':[['c']]},
                    required_facts=['fact'],answer_support_sets=[['c']],unavailable_details=[])
        (self.root/'public.json').write_text(json.dumps(public))
        (self.root/'hidden.json').write_text(json.dumps({'q1':rubric,'q2':rubric}))
        requests=[]
        class Core:
            def __init__(self,path):
                self.path=path
                self.last_run=None
            def decide(self,request):
                requests.append(request)
                self.last_run=self.path/'synthetic'
                self.last_run.mkdir(parents=True)
                (self.last_run/'raw').write_text('synthetic')
                return dict(action='finish',answer='unknown',evidence_ids=[],unresolved='fact')
        argv=['test','--inputs','public.json','--rubrics','hidden.json','--output','output']
        with patch('eval.l3_comparison.gate.guard'),patch('eval.l3_comparison.gate.ROOT',self.root),\
             patch('eval.l3_comparison.LunaCore',Core),patch('sys.argv',argv):
            main()
        self.assertEqual(len(requests),14)
        self.assertEqual(len(json.loads((self.root/'output/completed.json').read_text())),14)
        self.assertTrue(all('weight_bytes_read' not in e for req in requests for e in req['evidence']))
        self.assertTrue(all('rubric' not in req for req in requests))
