"""Synthetic terminal persistence checks; no provider or scientific execution."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from eval.l3_journal import Journal
from eval.l3_journal_score import persist_terminal_score, score_journal


class ScorePersistenceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'journal.sqlite3'
        self.journal = Journal(self.path)
        self.journal.create('s', 2, {'fixture': 'synthetic'})
        self.rubric = dict(nodes=['a'], relevant_ids=['a'], facts={'fact': [['a']]},
                           required_facts=['fact'], answer_support_sets=[['a']],
                           unavailable_details=[])

    def persist(self, **kwargs):
        options = dict(initial_accounting={'core_invocations': 0})
        options.update(kwargs)
        return persist_terminal_score(self.journal, 's', self.rubric, **options)

    def test_initial_failure_reopens_with_inputs_and_unknown_costs(self):
        self.journal.terminate('s', 'initial_retrieval_failure')
        saved = self.persist()
        self.assertEqual(saved, Journal(self.path).saved_score('s'))
        self.assertEqual(saved, self.persist())
        value = saved['value']
        self.assertEqual(value['scoring_inputs']['rubric'], self.rubric)
        self.assertIn('l3_coverage.py', value['scoring_inputs']['evaluator_sha256'])
        self.assertEqual(value['result']['score']['trial_denominator'], 1)
        self.assertIsNone(value['result']['score']['accounting']['provider_cost'])

    def test_no_terminal_or_wrong_snapshot_cannot_be_saved(self):
        self.assertIsNone(self.journal.saved_score('s'))
        with self.assertRaisesRegex(ValueError, 'terminal'):
            self.persist()
        self.journal.terminate('s', 'failed')
        result = score_journal(self.journal, 's', self.rubric, initial_accounting={})
        result['retained_journal']['max_attempts'] = 3
        with self.assertRaisesRegex(ValueError, 'snapshot'):
            self.journal.persist_score('s', result, {'fixture': True})
        self.assertIsNone(self.journal.saved_score('s'))

    def test_changed_inputs_rejected_even_when_failed_score_is_unchanged(self):
        self.journal.terminate('s', 'failed')
        original = self.persist()
        with self.assertRaisesRegex(ValueError, 'Conflicting'):
            self.persist(max_states=42)
        self.assertEqual(original, self.journal.saved_score('s'))

    def test_finished_score_and_missing_adjudication_are_retained(self):
        state = dict(store_sha256='synthetic', question='fixture', max_cells=1,
                     max_rounds=2, payload=True, follow_links=True, rounds=0,
                     status='running', evidence=[{'id': 'a', 'text': 'fixture'}])
        capture = dict(before_state=state, payload_enabled=True, links_enabled=True,
                       permitted_graph={'a': []}, request=dict(remaining_reads=0,
                       remaining_invocations=2, frontier=[]))
        self.journal.reserve('s', capture)
        response = dict(action='finish', answer='fixture', evidence_ids=['a'], unresolved='')
        self.journal.complete('s', 0, dict(state, rounds=1, status='finished'), response)
        value = self.persist()['value']
        self.assertEqual(value['result']['score']['coverage'], 1)
        self.assertIsNone(value['scoring_inputs']['adjudication'])
        self.assertIsNone(value['result']['score']['supported_complete_answer'])

    def test_conflicting_concurrent_writers_preserve_one_result(self):
        self.journal.terminate('s', 'failed')
        def write(cap):
            try:
                return persist_terminal_score(Journal(self.path), 's', self.rubric,
                                              initial_accounting={}, max_states=cap)
            except ValueError as exc:
                return str(exc)
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(write, [10, 20]))
        winners = [r for r in results if isinstance(r, dict)]
        self.assertEqual(len(winners), 1)
        self.assertIn('Conflicting terminal score', results)
        self.assertEqual(winners[0], self.journal.saved_score('s'))

    def test_corrupt_score_is_rejected_on_read_and_repeat_write(self):
        self.journal.terminate('s', 'failed')
        saved = deepcopy(self.persist())
        saved['value']['scoring_inputs']['max_states'] = 1
        with sqlite3.connect(self.path) as db:
            db.execute('UPDATE terminal_scores SET artifact=?', (json.dumps(saved),))
        for operation in (lambda: self.journal.saved_score('s'), self.persist):
            with self.assertRaisesRegex(ValueError, 'hash mismatch'):
                operation()

    def test_changed_terminal_snapshot_is_detected(self):
        self.journal.terminate('s', 'failed')
        self.persist()
        with sqlite3.connect(self.path) as db:
            body = json.loads(db.execute('SELECT body FROM sessions').fetchone()[0])
            body['max_attempts'] = 99
            db.execute('UPDATE sessions SET body=?', (json.dumps(body),))
        with self.assertRaisesRegex(ValueError, 'snapshot'):
            self.journal.saved_score('s')
