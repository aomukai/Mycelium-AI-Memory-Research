"""Synthetic dispatch boundary checks: no frozen-core invocations."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from eval.l3_dispatch import dispatch_attempt, verify_artifacts
from eval.l3_journal import Journal
from eval.l3_journal_score import score_journal


class DispatchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / 'input').write_text('synthetic')
        self.artifacts = {'input': hashlib.sha256(b'synthetic').hexdigest()}
        self.journal = Journal(self.root / 'journal.sqlite3')
        self.journal.create('s', 2, {'external_artifacts': self.artifacts})
        self.state = dict(store_sha256='synthetic', question='fixture', max_cells=2,
                          max_rounds=2, payload=True, follow_links=True, rounds=0,
                          status='running', evidence=[{'id': 'a', 'text': 'fixture'}])
        self.calls = []
        self.applications = []
        self.finish = dict(action='finish', answer='unknown', evidence_ids=[], unresolved='fact')
        self.rubric = dict(nodes=['a', 'b'], relevant_ids=['b'],
                           facts={'fact': [['b']]}, required_facts=['fact'],
                           answer_support_sets=[['b']], unavailable_details=[])

    def capture(self):
        return dict(before_state=deepcopy(self.state), payload_enabled=True,
                    links_enabled=True, permitted_graph={'a': ['b'], 'b': []},
                    request=dict(remaining_reads=2-len(self.state['evidence']),
                                 remaining_invocations=2-self.state['rounds'],
                                 frontier=[{'id': 'b'}]))

    def dispatch(self, request):
        body = Journal(self.root / 'journal.sqlite3').snapshot('s')
        self.assertIsNone(body['attempts'][-1]['outcome'])
        self.assertEqual(body['attempts'][-1]['capture']['value']['request'], request)
        self.assertNotIn('permitted_graph', request)
        self.assertNotIn('external_artifacts', request)
        self.calls.append(deepcopy(request))
        return deepcopy(self.finish)

    def apply(self, response):
        body = self.journal.snapshot('s')
        self.assertEqual(body['attempts'][-1]['received']['value'], response)
        self.applications.append(response)
        self.state.update(rounds=self.state['rounds']+1, status='finished')

    def run_attempt(self, **kwargs):
        callbacks = dict(capture=self.capture, dispatch=self.dispatch,
                         apply=self.apply, read_state=lambda: deepcopy(self.state))
        callbacks.update(kwargs)
        return dispatch_attempt(self.journal, 's', root=self.root, **callbacks)

    def test_commit_order_request_isolation_and_terminal_scoring(self):
        body = self.run_attempt()
        self.assertEqual(body['terminal']['value']['status'], 'finished')
        scored = score_journal(self.journal, 's', self.rubric,
                               initial_accounting={'core_invocations': 0})
        self.assertEqual(scored['score']['accounting']['core_invocations'], 1)
        self.assertTrue(scored['score']['stopping']['premature_stop'])
        with self.assertRaises(ValueError):
            self.run_attempt()
        self.assertEqual(len(self.calls), 1)

    def test_last_slot_blocks_apply_before_read(self):
        self.run_attempt(apply=lambda response: self.state.update(rounds=1))
        self.finish = dict(action='recall', cell_id='b', reason='gap')
        body = self.run_attempt()
        self.assertEqual(self.calls[-1]['remaining_reads'], 0)
        self.assertEqual(self.applications, [])
        self.assertEqual(body['terminal']['value']['status'], 'failed')
        self.assertIn('Read disallowed', body['terminal']['value']['failures'][0])

    def test_malformed_output_retained_before_application(self):
        body = self.run_attempt(dispatch=lambda request: '{truncated')
        self.assertEqual(body['attempts'][0]['received']['value'], '{truncated')
        self.assertEqual(body['terminal']['value']['status'], 'failed')
        self.assertEqual(self.applications, [])

    def test_provider_exception_has_unknown_delivery_and_no_retry(self):
        def fail(request):
            raise TimeoutError('synthetic')
        self.run_attempt(dispatch=fail)
        scored = score_journal(self.journal, 's', self.rubric, initial_accounting={})
        self.assertIsNone(scored['score']['accounting']['core_invocations'])
        self.assertEqual(scored['reservation_count'], 1)
        with self.assertRaises(ValueError):
            self.run_attempt()

    def test_interrupt_does_not_redispatch_or_automatically_recover(self):
        def interrupt(request):
            raise KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            self.run_attempt(dispatch=interrupt)
        self.assertIsNone(self.journal.snapshot('s')['terminal'])
        with self.assertRaises(ValueError):
            self.run_attempt()
        self.assertEqual(self.calls, [])

    def test_changed_input_before_capture_prevents_dispatch(self):
        (self.root / 'input').write_text('changed')
        body = self.run_attempt()
        self.assertEqual(body['attempts'], [])
        self.assertIsNotNone(body['terminal'])
        self.assertEqual(self.calls, [])

    def test_changed_input_after_return_retains_output_without_apply(self):
        def changed(request):
            (self.root / 'input').write_text('changed')
            return self.finish
        body = self.run_attempt(dispatch=changed)
        self.assertEqual(body['attempts'][0]['received']['value'], self.finish)
        self.assertEqual(self.applications, [])
        self.assertEqual(body['terminal']['value']['status'], 'failed')

    def test_path_escape_is_rejected_even_with_matching_hash(self):
        with tempfile.TemporaryDirectory() as other:
            outside = Path(other) / 'outside'
            outside.write_text('synthetic')
            (self.root / 'link').symlink_to(outside)
            with self.assertRaisesRegex(ValueError, 'project-local'):
                verify_artifacts(self.root, {'link': self.artifacts['input']})

    def test_apply_and_state_failures_preserve_return(self):
        def fail(*args):
            raise ValueError('synthetic')
        body = self.run_attempt(apply=fail, read_state=fail)
        self.assertEqual(body['attempts'][0]['received']['value'], self.finish)
        self.assertIsNone(body['attempts'][0]['outcome'])
        self.assertEqual(body['terminal']['value']['status'], 'failed')

    def test_real_session_callbacks_read_then_finish(self):
        from mycelium.store import Store
        from mycelium.retrieval import describe
        from mycelium.recall_session import start, advance, open_store
        from eval.l3_trace import capture_decision
        db = self.root / 'store.sqlite3'
        store = Store(db)
        for node in ('a', 'b', 'c'):
            store.teach(node, 'Synthetic ' + node, node, None, 'fixture')
            describe(store, node, ['start'] if node == 'a' else [node])
        store.connect('a', 'b')
        store.connect('b', 'c')
        store.close()
        session = self.root / 'session'
        start(session, db, 'start', max_rounds=2, max_cells=3)
        self.journal.create('real', 2, {'external_artifacts': {
            'store.sqlite3': hashlib.sha256(db.read_bytes()).hexdigest()}})
        def state():
            return json.loads((session / 'state.json').read_text())
        def capture():
            store = open_store(db)
            try:
                return capture_decision(store, state())
            finally:
                store.close()
        responses = iter([dict(action='recall', cell_id='c', reason='gap'), self.finish])
        for _ in range(2):
            body = dispatch_attempt(self.journal, 'real', root=self.root,
                                    capture=capture, dispatch=lambda req: next(responses),
                                    apply=lambda response: advance(session, response),
                                    read_state=state)
        self.assertEqual(body['terminal']['value']['status'], 'finished')
        self.assertEqual([m['id'] for m in state()['evidence']], ['a', 'b', 'c'])
        self.assertEqual(body['attempts'][1]['capture']['value']['request']['remaining_reads'], 0)
