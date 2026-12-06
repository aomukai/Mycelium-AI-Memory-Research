"""Synthetic evaluator checks; no provider, persisted core input or experiment."""
from copy import deepcopy
import unittest

from eval.l3_counted_trace import complete_counted_trace
from eval.l3_coverage import score


class CountedTraceTests(unittest.TestCase):
    def setUp(self):
        self.before = dict(store_sha256='synthetic', question='fixture', max_cells=2,
                           max_rounds=3, payload=True, follow_links=True, rounds=0,
                           status='running', evidence=[{'id': 'a', 'text': 'fixture'}])
        self.capture = dict(before_state=self.before, payload_enabled=True,
                            links_enabled=True, permitted_graph={'a': ['b'], 'b': []},
                            request=dict(remaining_reads=1, remaining_invocations=3,
                                         frontier=[{'id': 'b'}]))
        self.rubric = dict(nodes=['a', 'b'], relevant_ids=['b'], facts={'fact': [['b']]},
                           required_facts=['fact'], answer_support_sets=[['b']],
                           unavailable_details=[])

    def trace(self, attempts_before, status='finished', **kwargs):
        after = deepcopy(self.before)
        after.update(status=status, rounds=1)
        return complete_counted_trace(self.capture, after, {},
                                      attempts_before=attempts_before, **kwargs)

    def test_failed_calls_remove_false_search_opportunity(self):
        self.assertTrue(score(self.rubric, self.trace(0))['stopping']['premature_stop'])
        trace = self.trace(2)
        self.assertEqual(trace['remaining_invocations'], 1)
        self.assertFalse(score(self.rubric, trace)['stopping']['premature_stop'])
        self.assertEqual(self.capture['request']['remaining_invocations'], 3)

    def test_boundary_exhaustion_and_legal_finish(self):
        self.assertEqual(self.trace(2, 'running')['status'], 'budget_exhausted')
        self.assertEqual(self.trace(2)['status'], 'finished')
        self.assertEqual(self.trace(1, 'running')['status'], 'running')

    def test_provider_failure_keeps_raw_output_and_counts_call(self):
        trace = complete_counted_trace(self.capture, self.before, '{broken',
                                      attempts_before=2, failures=['provider_failure'])
        self.assertEqual(trace['status'], 'failed')
        self.assertEqual(trace['response'], '{broken')
        self.assertEqual(trace['failures'], ['provider_failure'])
        self.assertEqual(trace['accounting'], {'core_invocations': 1})

    def test_invalid_counts_and_costs_fail_closed(self):
        for count in (-1, True, 1.0, None, 3, 4):
            with self.subTest(count=count), self.assertRaises(ValueError):
                self.trace(count)
        self.before['rounds'] = 2
        with self.assertRaises(ValueError):
            self.trace(1)
        self.before['rounds'] = 0
        for cost in (None, 0, 2, True, 1.0):
            with self.subTest(cost=cost), self.assertRaises(ValueError):
                self.trace(0, accounting={'core_invocations': cost})
