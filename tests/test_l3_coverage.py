"""Synthetic infrastructure checks; these are not research observations."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import unittest

from eval.l3_coverage import digest, score, summarize


def case():
    rubric = {'nodes': ['a', 'b', 'c', 'd', 'x'], 'relevant_ids': ['c', 'd'],
              'facts': {'year': [['c'], ['d']]}, 'required_facts': ['year'],
              'answer_support_sets': [['c'], ['d']], 'unavailable_details': ['exact_date']}
    trace = {'read_ids': ['a'], 'decoded_ids': ['a'], 'navigation_ids': ['a', 'b'],
             'permitted_graph': {'a': ['b'], 'b': ['c'], 'c': ['a']},
             'remaining_reads': 2, 'remaining_invocations': 3,
             'links_enabled': True, 'payload_enabled': True, 'status': 'finished',
             'response': {'action': 'finish', 'answer': 'unknown',
                          'evidence_ids': [], 'unresolved': 'year and exact date'},
             'failures': [], 'accounting': {'provider_cost': None}}
    return rubric, trace


def judgment(rubric, trace, assertions=(), abstained=('year', 'exact_date')):
    return {'reviewer': 'synthetic-test-fixture', 'rationale': 'Explicit synthetic facts',
            'verdict': 'resolved', 'response_sha256': digest(trace['response']),
            'rubric_sha256': digest(rubric), 'complete_assertion_inventory': True,
            'assertions': list(assertions), 'abstained_details': list(abstained)}


class CoverageTests(unittest.TestCase):
    def test_multi_hop_bridge_and_disconnected_target(self):
        r, t = case()
        s = score(r, t, judgment(r, t))
        self.assertTrue(s['stopping']['premature_stop'])
        self.assertTrue(s['stopping']['reachable_answer_opportunity'])
        self.assertEqual(s['stopping']['disconnected_relevant_ids'], ['d'])
        self.assertEqual(s['coverage'], 0)
        self.assertTrue(s['unknowns'][0]['evidence_relative_caution'])
        self.assertTrue(s['unknowns'][0]['end_to_end_miss'])
        self.assertTrue(s['unknowns'][1]['store_unknown'])

    def test_one_hop_read_and_invocation_boundaries(self):
        r, t = case()
        t['permitted_graph'] = {'a': ['c']}
        for reads, invocations, expected in [(0, 4, False), (1, 1, False), (1, 2, True)]:
            with self.subTest(reads=reads, invocations=invocations):
                t.update(remaining_reads=reads, remaining_invocations=invocations)
                self.assertEqual(score(r, t)['stopping']['premature_stop'], expected)

    def test_bridge_needs_two_reads_and_three_invocations(self):
        r, t = case()
        for reads, invocations, expected in [(1, 3, False), (2, 2, False), (2, 3, True)]:
            t.update(remaining_reads=reads, remaining_invocations=invocations)
            self.assertEqual(score(r, t)['stopping']['premature_stop'], expected)

    def test_partial_year_and_alternative_support_with_duplicates(self):
        r, t = case()
        t.update(read_ids=['a', 'c', 'c'], decoded_ids=['a', 'c', 'c'], navigation_ids=['c', 'c'])
        t['response'] = {'action': 'finish', 'answer': '2025; exact date unknown',
                         'evidence_ids': ['c'], 'unresolved': 'exact_date'}
        j = judgment(r, t, [{'fact_id': 'year', 'correct': True, 'citations': ['c']}], ['exact_date'])
        s = score(r, t, j)
        self.assertEqual(s['coverage'], .5)
        self.assertTrue(s['sufficient_evidence'])
        self.assertTrue(s['supported_complete_answer'])
        self.assertEqual(s['factual_completeness'], 1)
        self.assertEqual(s['navigation_visits'], 2)
        self.assertEqual(s['unique_navigation_visits'], 1)

    def test_metadata_and_citations_do_not_decode(self):
        r, t = case()
        t['navigation_ids'] = ['c', 'd']
        t['response']['evidence_ids'] = ['c', 'fabricated']
        j = judgment(r, t, [{'fact_id': 'year', 'correct': True, 'citations': ['c']}], ['exact_date'])
        s = score(r, t, j)
        self.assertEqual(s['coverage'], 0)
        self.assertEqual(s['factual_completeness'], 1)
        self.assertFalse(s['supported_complete_answer'])
        self.assertEqual(len(s['unsupported_assertions']), 1)
        self.assertEqual(s['invalid_citations'], ['c', 'fabricated'])

    def test_correct_guess_without_citations_and_extra_assertion(self):
        r, t = case()
        for fact, correct in [('year', True), ('invented_date', False)]:
            j = judgment(r, t, [{'fact_id': fact, 'correct': correct, 'citations': []}])
            s = score(r, t, j)
            self.assertFalse(s['supported_complete_answer'])
            self.assertEqual(len(s['unsupported_assertions']), 1)

    def test_no_relevant_records(self):
        r, t = case()
        r.update(relevant_ids=[], facts={}, required_facts=[], answer_support_sets=[])
        s = score(r, t, judgment(r, t, abstained=['exact_date']))
        self.assertIsNone(s['coverage'])
        self.assertEqual(s['relevant_denominator'], 0)
        self.assertTrue(s['supported_complete_answer'])
        self.assertFalse(s['stopping']['premature_stop'])

    def test_joint_support_is_not_union_of_individually_reachable_nodes(self):
        r, t = case()
        r['facts'] = {'year': [['c', 'd']]}
        r['answer_support_sets'] = [['c', 'd']]
        t['permitted_graph'] = {'a': ['c', 'd']}
        t.update(remaining_reads=1, remaining_invocations=2)
        s = score(r, t)['stopping']
        self.assertTrue(s['reachable_coverage_opportunity'])
        self.assertFalse(s['reachable_answer_opportunity'])
        t.update(remaining_reads=2, remaining_invocations=3)
        self.assertTrue(score(r, t)['stopping']['reachable_answer_opportunity'])

    def test_link_and_payload_ablations(self):
        for flag in ('links_enabled', 'payload_enabled'):
            r, t = case()
            t[flag] = False
            if flag == 'payload_enabled':
                t['decoded_ids'] = []
            self.assertFalse(score(r, t)['stopping']['premature_stop'])

    def test_failures_retained_and_missing_judgments_unresolved(self):
        for status in ['adapter_failed', 'truncated', 'budget_exhausted', 'malformed_output']:
            r, t = case()
            t.update(status=status, failures=[status])
            s = score(r, t)
            self.assertIn(status, s['failures'])
            self.assertEqual(s['trial_denominator'], 1)
            self.assertIsNone(s['supported_complete_answer'])
            self.assertIsNone(s['stopping']['premature_stop'])
        r, t = case()
        self.assertIn('missing_stale_or_unresolved_adjudication', score(r, t)['failures'])
        j = judgment(r, t)
        t['response']['answer'] = 'changed'
        self.assertIsNone(score(r, t, j)['supported_complete_answer'])

    def test_malformed_finish_and_ambiguous_adjudication(self):
        r, t = case()
        j = judgment(r, t)
        j['verdict'] = 'unresolved'
        self.assertIsNone(score(r, t, j)['supported_complete_answer'])
        t['response'] = {'answer': 17}
        self.assertIn('malformed_output', score(r, t)['failures'])

    def test_state_cap_does_not_report_false_negative(self):
        r, t = case()
        s = score(r, t, max_states=1)['stopping']
        self.assertIsNone(s['premature_stop'])
        self.assertFalse(s['oracle_complete'])
        self.assertIn('oracle_state_cap', s['reasons'])

    def test_directed_graph_no_reverse_edge(self):
        r, t = case()
        t['permitted_graph'] = {'c': ['a']}
        self.assertFalse(score(r, t)['stopping']['premature_stop'])

    def test_persisted_snapshot_fresh_process_equivalence(self):
        r, t = case()
        j = judgment(r, t)
        script = ('import json,sys; from eval.l3_coverage import score; '
                  'r,t,j=json.load(sys.stdin); print(json.dumps(score(r,t,j),sort_keys=True))')
        p = subprocess.run([sys.executable, '-c', script], input=json.dumps([r, t, j]),
                           text=True, capture_output=True, check=True,
                           cwd=Path(__file__).resolve().parents[1])
        self.assertEqual(json.loads(p.stdout), score(r, t, j))
        self.assertIsNone(json.loads(p.stdout)['accounting']['provider_cost'])

    def test_input_is_immutable_and_rubric_errors_fail_closed(self):
        r, t = case()
        before = copy.deepcopy([r, t])
        score(r, t)
        self.assertEqual([r, t], before)
        r['answer_support_sets'] = [['a']]
        with self.assertRaises(ValueError):
            score(r, t)

    def test_recording_date_does_not_support_event_date(self):
        r, t = case()
        t.update(read_ids=['a', 'c'], decoded_ids=['a', 'c'])
        t['recording_date'] = '2026-09-26'
        t['response']['evidence_ids'] = ['c']
        assertions = [{'fact_id': 'year', 'correct': True, 'citations': ['c']},
                      {'fact_id': 'exact_date', 'correct': False, 'citations': ['c']}]
        s = score(r, t, judgment(r, t, assertions, []))
        self.assertEqual(s['factual_completeness'], 1)
        self.assertFalse(s['supported_complete_answer'])
        self.assertEqual(s['unsupported_assertions'], [assertions[1]])

    def test_summary_preserves_failures_and_total_denominator(self):
        r, t = case()
        cautious = score(r, t, judgment(r, t))
        t.update(status='adapter_failed', failures=['provider rejection'])
        failed = score(r, t)
        s = summarize([cautious, failed])
        self.assertEqual(s['trials'], 2)
        self.assertEqual(s['answer_scored_trials'], 1)
        self.assertEqual(s['unresolved_trials'], 1)
        self.assertEqual(s['supported_complete_fraction_all_trials'], 0)
        self.assertIn('provider rejection', s['failure_records'][0]['reasons'])
        self.assertIsNone(summarize([])['supported_complete_fraction_all_trials'])


if __name__ == '__main__':
    unittest.main()
