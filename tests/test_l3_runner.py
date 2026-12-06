"""Synthetic runner and provider-failure checks. Never invokes a model."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from eval.l3_journal import Journal
from eval.l3_runner import exclusive, run_trial
from mycelium.luna_core import LunaCore, reported_usage


class RunnerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.directory = self.root / 'trial'
        (self.root / 'input').write_text('fixture')
        self.identity = {'external_artifacts': {'input': hashlib.sha256(b'fixture').hexdigest()}}
        self.state = dict(store_sha256='fixture', question='fixture', max_cells=2,
                          max_rounds=2, payload=True, follow_links=True, rounds=0,
                          status='running', evidence=[{'id':'a','text':'fixture'}],
                          weight_bytes_read=1)
        self.rubric = dict(nodes=['a','b'], relevant_ids=['b'], facts={'fact':[['b']]},
                           required_facts=['fact'], answer_support_sets=[['b']],
                           unavailable_details=[])
        self.action = dict(action='finish', answer='unknown', evidence_ids=[], unresolved='fact')
        self.calls = []
        self.failure = None
        outer = self
        class Core:
            last_run = None
            def decide(self, request):
                outer.calls.append(deepcopy(request))
                self.last_run = outer.directory / 'provider'
                self.last_run.mkdir()
                (self.last_run / 'raw').write_text('synthetic raw response')
                if outer.failure:
                    raise outer.failure
                return deepcopy(outer.action)
        self.core = Core()
        self.guard = patch('eval.l3_runner.wiki_gate.guard').start()
        self.addCleanup(patch.stopall)

    def journal(self):
        return Journal(self.directory / 'journal.sqlite3')

    def initialize(self):
        self.assertEqual(self.journal().snapshot('s')['attempts'], [])
        return {'core_invocations':0,'weight_bytes_read':1,'elapsed_seconds':0,
                'input_tokens':0,'output_tokens':0,'provider_cost':0}

    def capture(self):
        return dict(before_state=deepcopy(self.state), payload_enabled=True, links_enabled=True,
                    permitted_graph={'a':['b'],'b':[]}, request=dict(question='fixture',
                        remaining_reads=1,remaining_invocations=2,frontier=[{'id':'b'}]))

    def apply(self, response):
        self.state.update(rounds=1,status='finished')

    def run_trial(self, **overrides):
        args=dict(module='eval.test_only',root=self.root,directory=self.directory,session_id='s',
                  max_attempts=2,identity=self.identity,initialize=self.initialize,capture=self.capture,
                  apply=self.apply,read_state=lambda:deepcopy(self.state),core=self.core,rubric=self.rubric)
        args.update(overrides)
        return run_trial(**args)

    def test_guard_precedes_output_and_identity_precedes_initialization(self):
        self.guard.side_effect = SystemExit('blocked')
        with self.assertRaises(SystemExit):
            self.run_trial()
        self.assertFalse(self.directory.exists())
        self.guard.side_effect = None
        score = self.run_trial()
        self.assertEqual(self.guard.call_count,3)
        self.assertEqual(score,self.journal().saved_score('s'))
        self.assertNotIn('rubric',self.calls[0])
        self.assertNotIn('permitted_graph',self.calls[0])
        self.assertEqual(score['value']['result']['score']['accounting']['core_invocations'],1)
        self.assertIsNone(score['value']['result']['score']['accounting']['provider_cost'])
        self.assertEqual(len(self.journal().snapshot('s')['attempts'][0]['provider_artifacts']['value']),1)

    def test_initial_failure_is_one_trial_without_provider(self):
        def fail():
            self.initialize()
            raise ValueError('decode failed')
        score = self.run_trial(initialize=fail)
        self.assertEqual(score['value']['result']['score']['trial_denominator'],1)
        self.assertEqual(self.calls,[])

    def test_provider_failure_binds_raw_and_does_not_retry(self):
        self.failure = TimeoutError('uncertain')
        score = self.run_trial()
        self.assertEqual(len(self.calls),1)
        self.assertIsNone(score['value']['result']['score']['accounting']['core_invocations'])
        self.assertTrue(self.journal().snapshot('s')['attempts'][0]['provider_artifacts'])
        with self.assertRaises(Exception):
            self.run_trial()
        self.assertEqual(len(self.calls),1)

    def test_interrupt_retains_reservation_without_recovery(self):
        self.failure = KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            self.run_trial()
        body = self.journal().snapshot('s')
        self.assertIsNone(body['terminal'])
        self.assertTrue(body['attempts'][0]['provider_artifacts'])
        self.assertIsNone(self.journal().saved_score('s'))

    def test_exclusive_worker_fails_before_initialization(self):
        with exclusive(self.directory):
            with self.assertRaises(BlockingIOError):
                self.run_trial()
        self.assertFalse((self.directory / 'journal.sqlite3').exists())

    def test_changed_input_prevents_retrieval_and_dispatch(self):
        (self.root / 'input').write_text('changed')
        self.run_trial(initialize=lambda: self.fail('must not initialize'))
        self.assertEqual(self.calls,[])
        self.assertIn('hash mismatch',self.journal().snapshot('s')['terminal']['value']['failures'][0])

    def test_provider_binding_is_immutable(self):
        self.directory.mkdir()
        journal = self.journal()
        journal.create('s',2,self.identity)
        journal.reserve('s',self.capture())
        journal.bind_provider_artifacts('s',0,{'raw':'hash'})
        with self.assertRaisesRegex(ValueError,'Conflicting'):
            journal.bind_provider_artifacts('s',0,{'raw':'changed'})

    def test_adapter_timeout_keeps_partial_raw_and_versions(self):
        def timeout(*args,**kwargs):
            raise subprocess.TimeoutExpired('synthetic',180,output=b'partial event',stderr=b'partial error')
        with patch('mycelium.luna_core.ROOT',self.root), patch('training.pipeline_control.require_running'):
            core = LunaCore(self.directory,runner=timeout)
            with self.assertRaises(subprocess.TimeoutExpired):
                core.decide({'question':'fixture'})
        self.assertEqual((core.last_run/'events.jsonl').read_bytes(),b'partial event')
        info=json.loads((core.last_run/'invocation.json').read_text())
        self.assertEqual(info['model'],'gpt-6-luna')
        self.assertEqual(info['delivery'],'unknown')
        self.assertIsNone(info['provider_cost'])

    def test_reported_usage_preserves_unknown_and_completed_counts(self):
        self.assertEqual(reported_usage('malformed'),dict(input_tokens=None,output_tokens=None))
        self.assertEqual(reported_usage(json.dumps(dict(type='turn.completed',usage={
            'input_tokens':23,'output_tokens':7}))),dict(input_tokens=23,output_tokens=7))
        self.assertIsNone(reported_usage(json.dumps(dict(type='turn.completed',usage={
            'input_tokens':False,'output_tokens':7})))['input_tokens'])
