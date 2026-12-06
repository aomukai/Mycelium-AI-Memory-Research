"""Synthetic persistence checks only; never call a provider or experiment entry point."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from eval.l3_journal import Journal


class JournalTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'journal.sqlite3'
        self.journal = Journal(self.path)
        self.journal.create('s', 2, {'store': 'synthetic', 'model': 'no-provider'})
        self.state = dict(store_sha256='synthetic', question='fixture', max_cells=2,
                          max_rounds=2, payload=True, follow_links=True, rounds=0,
                          status='running', evidence=[{'id': 'a', 'text': 'fixture'}])
        self.capture = dict(before_state=self.state, payload_enabled=True,
                            links_enabled=True, permitted_graph={'a': ['b'], 'b': []},
                            request=dict(remaining_reads=1, remaining_invocations=2,
                                         frontier=[{'id': 'b'}]))

    def test_reservation_survives_reopen_and_blocks_uncertain_redispatch(self):
        self.journal.reserve('s', self.capture)
        reopened = Journal(self.path)
        self.assertEqual(len(reopened.snapshot('s')['attempts']), 1)
        with self.assertRaises(ValueError):
            reopened.reserve('s', self.capture)
        result = reopened.terminate('s', 'interrupted')
        self.assertEqual(result['terminal']['value']['attempt_count'], 1)
        self.assertIsNone(result['attempts'][0]['outcome'])
        self.assertFalse(reopened.allow_read('s', 0))

    def test_final_slot_disables_read_and_accepts_finish(self):
        self.journal.reserve('s', self.capture)
        after = deepcopy(self.state)
        after['rounds'] = 1
        self.journal.complete('s', 0, after, {'action': 'navigate'})
        capture = deepcopy(self.capture)
        capture['before_state'] = after
        reservation = self.journal.reserve('s', capture)
        request = reservation['capture']['value']['request']
        self.assertEqual((request['remaining_invocations'], request['remaining_reads']), (1, 0))
        self.assertEqual(capture['request']['remaining_reads'], 1)
        self.assertFalse(self.journal.allow_read('s', 1))
        after.update(rounds=2, status='finished')
        body = self.journal.complete('s', 1, after, {'action': 'finish'})
        self.assertEqual(body['terminal']['value']['status'], 'finished')
        self.assertEqual(body['attempts'][1]['outcome']['value']['trace']['accounting']['core_invocations'], 1)
        with self.assertRaises(ValueError):
            self.journal.reserve('s', capture)

    def test_failure_preserves_raw_partial_state_and_unknown_costs(self):
        self.journal.reserve('s', self.capture)
        body = self.journal.complete('s', 0, self.state, '{broken', failures=['provider_failure'])
        outcome = body['attempts'][0]['outcome']['value']
        self.assertEqual(outcome['raw_response'], '{broken')
        self.assertEqual(outcome['after_state'], self.state)
        self.assertEqual(outcome['trace']['accounting'], {'core_invocations': 1})
        self.assertEqual(body['terminal']['value']['trial_denominator'], 1)
        with self.assertRaises(ValueError):
            self.journal.reserve('s', self.capture)

    def test_initial_failure_and_terminal_idempotence(self):
        first = self.journal.terminate('s', 'initial_retrieval_failure', partial_state={'partial': True})
        same = Journal(self.path).terminate('s', 'initial_retrieval_failure', partial_state={'partial': True})
        self.assertEqual(first, same)
        self.assertEqual(first['terminal']['value']['attempt_count'], 0)
        with self.assertRaises(ValueError):
            self.journal.terminate('s', 'different')

    def test_invalid_transition_is_retained_as_failed_terminal(self):
        self.journal.reserve('s', self.capture)
        partial = {'unexpected': 'partial'}
        body = self.journal.complete('s', 0, partial, 'raw-output')
        self.assertEqual(body['terminal']['value']['status'], 'failed')
        self.assertEqual(body['attempts'][0]['outcome']['value']['after_state'], partial)
        self.assertIsNone(body['attempts'][0]['outcome']['value']['trace'])

    def test_duplicate_and_wrong_completion_cannot_replace_outcome(self):
        self.journal.reserve('s', self.capture)
        with self.assertRaises(ValueError):
            self.journal.complete('s', True, self.state, 'wrong')
        with self.assertRaises(ValueError):
            self.journal.complete('s', 1, self.state, 'wrong')
        self.journal.complete('s', 0, self.state, 'retained', failures=['failed'])
        with self.assertRaises(ValueError):
            self.journal.complete('s', 0, self.state, 'replacement')
        self.assertEqual(self.journal.snapshot('s')['attempts'][0]['outcome']['value']['raw_response'], 'retained')

    def test_concurrent_reservations_only_one_commits(self):
        def reserve(_):
            try:
                Journal(self.path).reserve('s', self.capture)
                return True
            except ValueError:
                return False
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(reserve, range(2))), [False, True])
        self.assertEqual(len(self.journal.snapshot('s')['attempts']), 1)

    def test_artifact_tampering_fails_closed(self):
        self.journal.reserve('s', self.capture)
        with sqlite3.connect(self.path) as db:
            body = json.loads(db.execute('SELECT body FROM sessions').fetchone()[0])
            body['attempts'][0]['capture']['value']['request']['remaining_reads'] = 99
            db.execute('UPDATE sessions SET body=?', (json.dumps(body),))
        with self.assertRaisesRegex(ValueError, 'hash mismatch'):
            self.journal.snapshot('s')

    def test_final_slot_illegal_decode_is_retained_and_rejected(self):
        self.journal.create('last', 1, {'fixture': True})
        capture = deepcopy(self.capture)
        capture['before_state']['max_rounds'] = 1
        self.journal.reserve('last', capture)
        after = deepcopy(capture['before_state'])
        after['evidence'].append({'id': 'b', 'text': 'illegal'})
        body = self.journal.complete('last', 0, after, {'action': 'recall'})
        self.assertEqual(body['terminal']['value']['status'], 'failed')
        self.assertIn('Read beyond', body['terminal']['value']['failures'][0])
        self.assertEqual(len(body['attempts'][0]['outcome']['value']['after_state']['evidence']), 2)

    def test_bad_budget_and_state_continuity(self):
        invalid = deepcopy(self.capture)
        invalid['before_state']['max_rounds'] = 3
        with self.assertRaises(ValueError):
            self.journal.reserve('s', invalid)
        self.journal.reserve('s', self.capture)
        after = deepcopy(self.state)
        after['rounds'] = 1
        self.journal.complete('s', 0, after, {})
        with self.assertRaises(ValueError):
            self.journal.reserve('s', self.capture)
        self.assertEqual(len(self.journal.snapshot('s')['attempts']), 1)

    def test_final_running_attempt_exhausts_budget(self):
        self.journal.create('last', 1, {'fixture': True})
        capture = deepcopy(self.capture)
        capture['before_state']['max_rounds'] = 1
        self.journal.reserve('last', capture)
        body = self.journal.complete('last', 0, capture['before_state'], {})
        self.assertEqual(body['terminal']['value']['status'], 'budget_exhausted')
        with self.assertRaises(ValueError):
            self.journal.reserve('last', capture)

    def test_nonserializable_capture_rolls_back_reservation(self):
        invalid = deepcopy(self.capture)
        invalid['request']['invalid'] = float('nan')
        with self.assertRaises(ValueError):
            self.journal.reserve('s', invalid)
        self.assertEqual(self.journal.snapshot('s')['attempts'], [])
        self.assertEqual(self.journal.reserve('s', self.capture)['index'], 0)
