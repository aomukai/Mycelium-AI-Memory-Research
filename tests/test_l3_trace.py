"""Synthetic integration checks only; no experimental core invocations."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from eval.l3_trace import capture_decision, complete_trace
from eval.l3_coverage import score
from mycelium.recall_session import start, advance, open_store
from mycelium.retrieval import describe
from mycelium.store import Store


class TraceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.db = self.root/'memory.sqlite3'
        self.session = self.root/'session'
        store = Store(self.db)
        for node in ('a', 'b', 'c'):
            store.teach(node, 'Synthetic '+node, node, None, 'fixture')
            describe(store, node, ['start'] if node == 'a' else [node])
        store.connect('a', 'b')
        store.connect('b', 'c')
        store.db.execute("INSERT INTO links VALUES ('a','c','older')")
        store.db.commit()
        store.close()

    def state(self):
        return json.loads((self.session/'state.json').read_text())

    def capture(self):
        store = open_store(self.db)
        try:
            return capture_decision(store, self.state())
        finally:
            store.close()

    def finish(self):
        return {'action': 'finish', 'answer': 'unknown', 'evidence_ids': [], 'unresolved': 'unknown'}

    def test_final_decision_budgets_and_directed_filter(self):
        req = start(self.session, self.db, 'start', max_rounds=2, max_cells=3)
        snap = self.capture()
        self.assertEqual(snap['request'], req)
        self.assertEqual(snap['permitted_graph'], {'a': ['b'], 'b': ['c'], 'c': []})
        response = self.finish()
        advance(self.session, response)
        trace = complete_trace(snap, self.state(), response)
        self.assertEqual(trace['remaining_invocations'], 2)
        self.assertEqual(trace['remaining_reads'], 1)
        self.assertEqual(trace['decoded_ids'], ['a', 'b'])
        self.assertEqual(trace['navigation_ids'], ['c'])
        rubric = {'nodes': ['a', 'b', 'c'], 'relevant_ids': ['c'],
                  'facts': {'ending': [['c']]}, 'required_facts': ['ending'],
                  'answer_support_sets': [['c']], 'unavailable_details': []}
        scored = score(rubric, trace)
        self.assertEqual(scored['coverage'], 0)
        self.assertTrue(scored['stopping']['premature_stop'])
        self.assertTrue(scored['stopping']['reachable_answer_opportunity'])
        response['answer'] = 'mutation'
        self.assertEqual(trace['response']['answer'], 'unknown')

    def test_invocation_exhaustion_does_not_invent_decode(self):
        start(self.session, self.db, 'start', max_rounds=1)
        snap = self.capture()
        response = {'action': 'recall', 'cell_id': 'c', 'reason': 'gap'}
        advance(self.session, response)
        trace = complete_trace(snap, self.state(), response)
        self.assertEqual(trace['status'], 'budget_exhausted')
        self.assertEqual(trace['remaining_invocations'], 1)
        self.assertNotIn('c', trace['decoded_ids'])

    def test_read_budget_boundary(self):
        start(self.session, self.db, 'start', max_cells=2)
        snap = self.capture()
        response = {'action': 'recall', 'cell_id': 'c', 'reason': 'gap'}
        advance(self.session, response)
        trace = complete_trace(snap, self.state(), response)
        self.assertEqual(trace['remaining_reads'], 0)
        self.assertEqual(trace['status'], 'budget_exhausted')

    def test_payload_and_link_ablations(self):
        start(self.session, self.db, 'start', payload=False, follow_links=False)
        snap = self.capture()
        response = self.finish()
        advance(self.session, response)
        trace = complete_trace(snap, self.state(), response)
        self.assertEqual(trace['decoded_ids'], [])
        self.assertTrue(trace['read_ids'])
        self.assertEqual(trace['navigation_ids'], [])
        self.assertTrue(all(not edges for edges in trace['permitted_graph'].values()))

    def test_duplicate_attempt_retained_as_failure(self):
        start(self.session, self.db, 'start')
        snap = self.capture()
        response = {'action': 'recall', 'cell_id': 'a', 'reason': 'repeat'}
        with self.assertRaises(ValueError):
            advance(self.session, response)
        trace = complete_trace(snap, self.state(), response, failures=['invalid_adjacent_read'])
        self.assertEqual(trace['read_ids'], ['a', 'b'])
        self.assertEqual(trace['response'], response)
        self.assertEqual(trace['status'], 'failed')

    def test_decode_failure_and_malformed_raw_output(self):
        start(self.session, self.db, 'start')
        snap = self.capture()
        response = {'action': 'recall', 'cell_id': 'c', 'reason': 'gap'}
        with patch.object(Store, 'recall', side_effect=ValueError('synthetic decode failure')):
            with self.assertRaisesRegex(ValueError, 'synthetic decode'):
                advance(self.session, response)
        trace = complete_trace(snap, self.state(), response, failures=['decode_failure'])
        self.assertNotIn('c', trace['decoded_ids'])
        self.assertEqual(trace['failures'], ['decode_failure'])
        malformed = complete_trace(snap, self.state(), '{truncated', failures=['parse_failure'])
        self.assertEqual(malformed['response'], '{truncated')
        self.assertEqual(malformed['status'], 'failed')

    def test_rejects_unrelated_session(self):
        start(self.session, self.db, 'start')
        snap = self.capture()
        after = self.state()
        after['question'] = 'different'
        with self.assertRaisesRegex(ValueError, 'identity'):
            complete_trace(snap, after, self.finish())
