"""Synthetic infrastructure checks; no scientific run artifacts used."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from eval.l3_adjudicate import adjudicate, file_hash
from eval.l3_coverage import digest


class AdjudicationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        rubric = dict(nodes=['x'], relevant_ids=['x'], facts={'event': [['x']]},
                      required_facts=['event'], answer_support_sets=[['x']], unavailable_details=[])
        response = dict(action='finish', answer='It closed.', unresolved='', evidence_ids=['x'])
        trace = dict(read_ids=['x'], decoded_ids=['x'], navigation_ids=[], permitted_graph={'x': []},
                     remaining_reads=0, remaining_invocations=1, links_enabled=False,
                     payload_enabled=True, status='finished', response=response, failures=[])
        body = dict(scoring_inputs=dict(rubric=rubric, max_states=100),
                    result=dict(attempts=[trace], initial_accounting={}))
        self.write('score.json', dict(value=body, sha256=digest(body)))
        self.write('completed.json', [dict(question='q', arm='a', score=digest(body))])
        review = dict(reviewer='synthetic', rationale='mechanical', verdict='resolved',
                      response_sha256=digest(response), rubric_sha256=digest(rubric),
                      complete_assertion_inventory=True,
                      assertions=[dict(fact_id='event', correct=True, citations=['x'])], abstained_details=[])
        self.manifest = dict(completed='completed.json', limitations=['synthetic'],
                             source_hashes={p: file_hash(self.root/p) for p in ['score.json', 'completed.json']},
                             trials=[dict(question='q', arm='a', source='score.json', adjudication=review,
                                          observations=[dict(field='answer', span='It closed.')])])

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
