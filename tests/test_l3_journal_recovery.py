"""Synthetic crash-boundary and terminal scoring checks; no provider calls."""
from copy import deepcopy
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from eval.l3_journal import Journal
from eval.l3_journal_score import score_journal
from eval.l3_coverage import summarize


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'journal.sqlite3'
        self.journal = Journal(self.path)
        self.journal.create('s', 2, {'fixture': 'synthetic'})
        self.state = dict(store_sha256='synthetic', question='fixture', max_cells=2,
                          max_rounds=2, payload=True, follow_links=True, rounds=0,
                          status='running', evidence=[{'id': 'a', 'text': 'fixture'}])
        self.capture = dict(before_state=self.state, payload_enabled=True,
                            links_enabled=True, permitted_graph={'a': ['b'], 'b': []},
                            request=dict(remaining_reads=1, remaining_invocations=2,
                                         frontier=[{'id': 'b'}]))
        self.rubric = dict(nodes=['a', 'b'], relevant_ids=['b'],
                           facts={'fact': [['b']]}, required_facts=['fact'],
                           answer_support_sets=[['b']], unavailable_details=[])

    def score(self):
        return score_journal(self.journal, 's', self.rubric,
                             initial_accounting={'core_invocations': 0})

    def test_output_survives_reopen_before_apply_and_recovery_is_idempotent(self):
        self.journal.reserve('s', self.capture)
        raw = '{malformed'
        self.journal.record_response('s', 0, raw)
        reopened = Journal(self.path)
        body = reopened.recover('s')
        self.assertEqual(body, reopened.recover('s'))
        self.assertEqual(body['attempts'][0]['received']['value'], raw)
        self.assertIsNone(body['attempts'][0]['outcome'])
        self.assertFalse(reopened.allow_read('s', 0))
        with self.assertRaises(ValueError):
            reopened.reserve('s', self.capture)
        scored = self.score()
        self.assertEqual(scored['reservation_count'], 1)
        self.assertIsNone(scored['score']['accounting']['core_invocations'])
        self.assertIsNone(scored['score']['coverage'])
        self.assertEqual(summarize([scored['score']])['trials'], 1)

    def test_received_output_cannot_be_replaced_or_completed_differently(self):
        self.journal.reserve('s', self.capture)
        first = self.journal.record_response('s', 0, {'raw': True})
        self.assertEqual(first, self.journal.record_response('s', 0, {'raw': True}))
        with self.assertRaises(ValueError):
            self.journal.record_response('s', 0, 'changed')
        with self.assertRaises(ValueError):
            self.journal.complete('s', 0, self.state, 'changed')
        self.journal.complete('s', 0, self.state, {'raw': True}, failures=['parse_failed'])
        self.assertEqual(self.score()['score']['accounting']['core_invocations'], 1)

    def test_received_hash_corruption_is_detected(self):
        self.journal.reserve('s', self.capture)
        self.journal.record_response('s', 0, 'raw')
        with sqlite3.connect(self.path) as db:
            body = json.loads(db.execute('SELECT body FROM sessions').fetchone()[0])
            body['attempts'][0]['received']['value'] = 'changed'
            db.execute('UPDATE sessions SET body=?', (json.dumps(body),))
        with self.assertRaisesRegex(ValueError, 'hash mismatch'):
            self.journal.recover('s')

    def test_finished_session_maps_to_scoring_without_losing_journal(self):
        self.journal.reserve('s', self.capture)
        response = dict(action='finish', answer='unknown', evidence_ids=[], unresolved='fact')
        self.journal.record_response('s', 0, response)
        after = deepcopy(self.state)
        after.update(status='finished', rounds=1)
        body = self.journal.complete('s', 0, after, response)
        self.assertEqual(body, self.journal.recover('s'))
        result = self.score()
        self.assertEqual(result['score']['coverage'], 0)
        self.assertTrue(result['score']['stopping']['premature_stop'])
        self.assertEqual(result['retained_journal'], body)

    def test_initial_and_invalid_transition_failures_keep_denominator(self):
        self.journal.terminate('s', 'initial_retrieval_failure', partial_state={'unknown': True})
        self.assertEqual(self.score()['score']['failure_stage'], 'initial_retrieval')
        self.journal.create('bad', 2, {'fixture': True})
        self.journal.reserve('bad', self.capture)
        self.journal.complete('bad', 0, {}, 'retained')
        result = score_journal(self.journal, 'bad', self.rubric, initial_accounting={})
        self.assertEqual(result['score']['trial_denominator'], 1)
        self.assertIsNone(result['score']['coverage'])
        self.assertEqual(result['retained_journal']['attempts'][0]['outcome']['value']['raw_response'], 'retained')

    def test_recovery_between_completed_attempts_does_not_score_as_voluntary_finish(self):
        self.journal.reserve('s', self.capture)
        after = dict(self.state, rounds=1)
        self.journal.complete('s', 0, after, {'action': 'recall'})
        with self.assertRaisesRegex(ValueError, 'terminal'):
            self.score()
        self.journal.recover('s')
        result = self.score()
        self.assertIsNone(result['score']['stopping'])
        self.assertEqual(result['attempt_count'], 1)

    def test_response_requires_current_pending_reservation(self):
        with self.assertRaises(ValueError):
            self.journal.record_response('s', 0, 'no reservation')
        self.journal.reserve('s', self.capture)
        for index in (True, 1):
            with self.assertRaises(ValueError):
                self.journal.record_response('s', index, 'wrong')
        self.journal.recover('s')
        with self.assertRaises(ValueError):
            self.journal.record_response('s', 0, 'too late')
