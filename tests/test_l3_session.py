"""Synthetic session aggregation checks; no providers or scientific data."""
from copy import deepcopy
import unittest

from eval.l3_session import score_session


class SessionTests(unittest.TestCase):
    def setUp(self):
        self.rubric = {'nodes': ['a', 'b'], 'relevant_ids': ['b'],
                       'facts': {'fact': [['b']]}, 'required_facts': ['fact'],
                       'answer_support_sets': [['b']], 'unavailable_details': []}
        self.first = {'read_ids': ['a'], 'decoded_ids': ['a'],
                      'navigation_ids': ['b'], 'permitted_graph': {'a': ['b']},
                      'remaining_reads': 1, 'remaining_invocations': 3,
                      'links_enabled': True, 'payload_enabled': True,
                      'status': 'failed', 'response': '{broken',
                      'failures': ['parse_failure'],
                      'accounting': {'core_invocations': 1, 'input_tokens': 10}}
        self.last = deepcopy(self.first)
        self.last.update(status='finished', failures=[], remaining_invocations=2,
                         response={'action': 'finish', 'answer': 'unknown',
                                   'evidence_ids': [], 'unresolved': 'fact'})

    def run_score(self, attempts, initial=None):
        return score_session(self.rubric, attempts,
                             initial_accounting={'core_invocations': 0, 'input_tokens': 0}
                             if initial is None else initial)

    def test_retry_is_one_trial_and_preserves_failure_raw_output_and_exposures(self):
        result = self.run_score([self.first, self.last])
        scored = result['score']
        self.assertEqual(scored['trial_denominator'], 1)
        self.assertEqual(result['attempt_count'], 2)
        self.assertEqual(result['attempts'][0]['response'], '{broken')
        self.assertIn('parse_failure', scored['failures'])
        self.assertEqual(scored['navigation_visits'], 2)
        self.assertEqual(scored['unique_navigation_visits'], 1)
        self.assertEqual(scored['accounting']['core_invocations'], 2)
        self.assertEqual(scored['accounting']['input_tokens'], 20)
        self.assertIsNone(scored['accounting']['provider_cost'])
        self.assertTrue(scored['stopping']['premature_stop'])
        result['attempts'][0]['response'] = 'changed'
        self.assertEqual(self.first['response'], '{broken')

    def test_terminal_budgets_and_evidence_drive_score(self):
        self.last.update(read_ids=['a', 'b'], decoded_ids=['a', 'b'],
                         navigation_ids=[], remaining_reads=0, remaining_invocations=1)
        scored = self.run_score([self.first, self.last])['score']
        self.assertEqual(scored['coverage'], 1)
        self.assertTrue(scored['sufficient_evidence'])
        self.assertFalse(scored['stopping']['premature_stop'])
        self.assertEqual(scored['read_visits'], 2)

    def test_failed_terminal_remains_in_denominator(self):
        scored = self.run_score([self.first])['score']
        self.assertEqual(scored['trial_denominator'], 1)
        self.assertIn('no_finished_answer', scored['failures'])
        self.assertIsNone(scored['stopping']['premature_stop'])

    def test_unknown_phase_is_not_zero(self):
        self.last['accounting']['input_tokens'] = None
        scored = self.run_score([self.first, self.last], {})['score']
        self.assertIsNone(scored['accounting']['input_tokens'])
        self.assertIsNone(scored['accounting']['core_invocations'])

    def test_reject_invalid_costs(self):
        for value in (-1, float('nan'), float('inf'), True, '1'):
            with self.subTest(value=value):
                self.last['accounting']['input_tokens'] = value
                with self.assertRaisesRegex(ValueError, 'cost'):
                    self.run_score([self.last])

    def test_reject_incomplete_or_inconsistent_sessions(self):
        cases = [[], [dict(self.first, status='running')], [self.last, self.first],
                 [self.first, dict(self.last, links_enabled=False)],
                 [self.first, dict(self.last, read_ids=[], decoded_ids=[])]]
        for attempts in cases:
            with self.subTest(attempts=attempts), self.assertRaises(ValueError):
                self.run_score(attempts)
