"""Synthetic infrastructure checks; no scientific run artifacts used."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from eval.l3_adjudicate_v2 import adjudicate, file_hash
from eval.l3_coverage import digest
from eval.l3_journal import _artifact


class AdjudicationV2Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        rubric = dict(nodes=['x'], relevant_ids=['x'], facts={'event': [['x']]},
                      required_facts=['event'], answer_support_sets=[['x']], unavailable_details=[])
        response = dict(action='finish', answer='閉店しました。 It’s closed.', unresolved='', evidence_ids=['x'])
        trace = dict(read_ids=['x'], decoded_ids=['x'], navigation_ids=[], permitted_graph={'x': []},
                     remaining_reads=0, remaining_invocations=1, links_enabled=False,
                     payload_enabled=True, status='finished', response=response, failures=[])
        body = dict(scoring_inputs=dict(rubric=rubric, max_states=100),
                    result=dict(attempts=[trace], initial_accounting={}))
        self.write('score.json', _artifact(body))
        self.write('completed.json', [dict(question='q', arm='a', score=_artifact(body)['sha256'])])
        review = dict(reviewer='synthetic', rationale='mechanical', verdict='resolved',
                      response_sha256=digest(response), rubric_sha256=digest(rubric),
                      complete_assertion_inventory=True,
                      assertions=[dict(fact_id='event', correct=True, citations=['x'])], abstained_details=[])
        self.manifest = dict(completed='completed.json', limitations=['synthetic'],
                             source_hashes={p: file_hash(self.root/p) for p in ['score.json', 'completed.json']},
                             trials=[dict(question='q', arm='a', source='score.json', adjudication=review,
                                          observations=[dict(field='answer', span='閉店しました。 It’s closed.')])])

    def write(self, name, value):
        (self.root/name).write_text(json.dumps(value))

    def test_scores_without_changing_originals(self):
        before = {p.name: p.read_bytes() for p in self.root.iterdir()}
        result = adjudicate(self.root, self.manifest)
        self.assertTrue(result['trials'][0]['score']['supported_complete_answer'])
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.root.iterdir()})

    def test_unresolved_is_not_scored_as_success(self):
        self.manifest['trials'][0]['adjudication']['verdict'] = 'unresolved'
        self.assertEqual(adjudicate(self.root, self.manifest)['summary']['unresolved_trials'], 1)

    def test_stale_bindings_and_missing_trials_fail(self):
        for change in ['response', 'rubric', 'source', 'duplicate', 'omitted', 'span']:
            m = copy.deepcopy(self.manifest)
            if change in ('response', 'rubric'):
                m['trials'][0]['adjudication'][change+'_sha256'] = 'bad'
            elif change == 'source':
                m['source_hashes']['score.json'] = 'bad'
            elif change == 'duplicate':
                m['trials'] *= 2
            elif change == 'omitted':
                m['trials'] = []
            else:
                m['trials'][0]['observations'][0]['span'] = 'not in output'
            with self.subTest(change=change), self.assertRaises(ValueError):
                adjudicate(self.root, m)

    def test_escape_rejected(self):
        self.manifest['source_hashes']['../outside'] = 'bad'
        with self.assertRaises(ValueError):
            adjudicate(self.root, self.manifest)

    def test_real_journal_producer_roundtrip_and_legacy_failure(self):
        from eval.l3_journal import Journal
        from eval.l3_journal_score import persist_terminal_score
        from eval.l3_adjudicate import adjudicate as legacy
        j = Journal(self.root / 'synthetic.sqlite3')
        j.create('s', 2, {'fixture': '日本語'})
        state = dict(store_sha256='synthetic', question='fixture', max_cells=1,
                     max_rounds=2, payload=True, follow_links=True, rounds=0,
                     status='running', evidence=[{'id': 'x', 'text': '閉店しました。'}])
        j.reserve('s', dict(before_state=state, payload_enabled=True, links_enabled=True,
                            permitted_graph={'x': []}, request=dict(remaining_reads=0,
                            remaining_invocations=2, frontier=[])))
        old = json.loads((self.root/'score.json').read_text())['value']
        response = old['result']['attempts'][0]['response']
        j.complete('s', 0, dict(state, rounds=1, status='finished'), response)
        saved = persist_terminal_score(j, 's', old['scoring_inputs']['rubric'],
                                       initial_accounting={}, max_states=100)
        self.write('score.json', saved)
        self.write('completed.json', [dict(question='q', arm='a', score=saved['sha256'])])
        for name in self.manifest['source_hashes']:
            self.manifest['source_hashes'][name] = file_hash(self.root/name)
        with self.assertRaisesRegex(ValueError, 'Score envelope mismatch'):
            legacy(self.root, self.manifest)
        result = adjudicate(self.root, self.manifest)
        self.assertTrue(result['trials'][0]['score']['supported_complete_answer'])

    def test_corrupt_envelope_and_wrong_index_rejected(self):
        for change in ['body', 'declared_hash', 'index']:
            with self.subTest(change=change):
                envelope = json.loads((self.root/'score.json').read_text())
                completed = json.loads((self.root/'completed.json').read_text())
                original_envelope, original_completed = copy.deepcopy(envelope), copy.deepcopy(completed)
                if change == 'body':
                    envelope['value']['scoring_inputs']['max_states'] = 3
                elif change == 'declared_hash':
                    envelope['sha256'] = 'bad'
                else:
                    completed[0]['score'] = 'bad'
                self.write('score.json', envelope)
                self.write('completed.json', completed)
                for name in self.manifest['source_hashes']:
                    self.manifest['source_hashes'][name] = file_hash(self.root/name)
                with self.assertRaisesRegex(ValueError, 'hash mismatch|index mismatch'):
                    adjudicate(self.root, self.manifest)
                self.write('score.json', original_envelope)
                self.write('completed.json', original_completed)
