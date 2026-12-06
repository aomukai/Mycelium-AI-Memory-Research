"""Synthetic pre-decision failure tests; no model or scientific input."""
import unittest
from eval.l3_initial_failure import score_initial_failure
from eval.l3_coverage import summarize


class InitialFailureTests(unittest.TestCase):
    def record(self, **changes):
        args = dict(session_id='synthetic-1', failures=['decode interrupted'],
                    initial_accounting={'elapsed_seconds': 0.4},
                    retained_artifacts={'partial_state': 'synthetic/state.json'})
        args.update(changes)
        return score_initial_failure(**args)

    def test_failure_stays_in_denominator_without_inventing_empty_evidence(self):
        record = self.record()
        summary = summarize([record['score']])
        self.assertEqual(summary['trials'], 1)
        self.assertEqual(summary['supported_complete_fraction_all_trials'], 0)
        self.assertEqual(summary['unresolved_trials'], 1)
        self.assertIn('decode interrupted', summary['failure_records'][0]['reasons'])
        self.assertEqual(record['attempt_count'], 0)
        for key in ('coverage', 'read_visits', 'stopping', 'sufficient_evidence'):
            self.assertIsNone(record['score'][key])

    def test_unknown_costs_and_known_zero_are_distinct(self):
        record = self.record(initial_accounting={'core_invocations': 0})
        self.assertEqual(record['score']['accounting']['core_invocations'], 0)
        self.assertIsNone(record['score']['accounting']['provider_cost'])
        self.assertIsNone(self.record()['score']['accounting']['core_invocations'])

    def test_records_are_detached_from_caller_mutation(self):
        artifacts = {'partial': {'path': 'synthetic.json'}}
        accounting = {'elapsed_seconds': 1}
        failures = ['failure']
        record = self.record(retained_artifacts=artifacts,
                             initial_accounting=accounting, failures=failures)
        artifacts['partial']['path'] = 'changed'
        accounting['elapsed_seconds'] = 2
        failures.append('changed')
        self.assertEqual(record['retained_artifacts']['partial']['path'], 'synthetic.json')
        self.assertEqual(record['initial_accounting']['elapsed_seconds'], 1)
        self.assertNotIn('changed', record['score']['failures'])

    def test_reject_missing_identity_reasons_and_invalid_costs(self):
        cases = [dict(session_id=''), dict(failures=[]), dict(failures='error'),
                 dict(failures=['']), dict(retained_artifacts=[])]
        cases += [dict(initial_accounting={'provider_cost': v})
                  for v in (-1, float('nan'), float('inf'), True, 'unknown')]
        for changes in cases:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.record(**changes)
