"""Temporary ledgers and fake research processes; no model calls or training."""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from eval import test_wiki_gate as fixtures
from training import wiki_gate as g
from training import campaign_alignment as a


class AlignmentTests(unittest.TestCase):
    setUp=fixtures.WikiGateTests.setUp
    package=fixtures.WikiGateTests.package

    def check(self, verdict='aligned'):
        return {'reviewer_model':'gpt-6-luna','reviewer_run_id':'test-luna',
                'verdict':verdict,'stage':'L1','feature_ids':['D01'],
                'blocker':'Retention question','claimed_target':'Retention',
                'actual_test':'A then B','scope_limits':'Small associations only',
                'reason':'Measure A after B','roadmap_hashes':a.context(self.root)['hashes'],
                'evidence':{'evidence.txt':g.digest((self.root/'evidence.txt').read_bytes())},
                'source_campaign_id':'source-172','next_campaign_title':'Next test',
                'next_campaign_goal':'Resolve retention blocker'}

    def file_successor(self, verdict='aligned'):
        page='wiki/findings/MY-N0001.md'
        (self.root/page).write_text('# MY-N0001\n'+verdict)
        record={'id':'MY-N0001','page':page,'campaign':'Successor check',
                'sources':['evidence.txt'],'campaign_alignment':self.check(verdict)}
        (self.root/'wiki/inbox/check.md').write_text('Review source')
        (self.root/'wiki/inbox/check.json').write_text(json.dumps({
            'kind':'finding','librarian':'gpt-6-luna','agent_id':'test-luna','records':[record]}))
        return g.ingest(self.root,'wiki/inbox/check.md','wiki/inbox/check.json')

    def assert_successor(self):
        return a.check_successor(self.root,'source-172','Next test','Resolve retention blocker')

    def test_current_map_and_hashes_without_bulk_documents(self):
        ctx=a.context(self.root)
        rendered=a.prompt_context(self.root)
        for p in a.CONTEXT_FILES:
            self.assertIn(p,rendered);self.assertIn(ctx['hashes'][p],rendered)
        (self.root/a.CONTEXT_FILES[0]).write_text('New operator direction')
        self.assertNotIn('New operator direction',a.prompt_context(self.root))
        self.assertNotEqual(ctx['hashes'],a.context(self.root)['hashes'])
        (self.root/a.CONTEXT_FILES[1]).write_text('Current compact map')
        self.assertIn('Current compact map',a.prompt_context(self.root))

    def test_long_references_do_not_expand_routine_prompt(self):
        (self.root/a.CONTEXT_FILES[2]).write_text('Large reference content. '*10000)
        (self.root/a.CONTEXT_FILES[3]).write_text(
            '| D01 | Learning | ' + 'Full acceptance detail. '*10000 + ' |\n')
        rendered=a.prompt_context(self.root)
        self.assertIn('D01: Learning',rendered)
        self.assertNotIn('Full acceptance detail',rendered)
        self.assertNotIn('Large reference content',rendered)
        self.assertLess(len(rendered),4000)

    def test_missing_or_empty_context_fails(self):
        p=self.root/a.CONTEXT_FILES[0];p.write_text('')
        with self.assertRaises(ValueError):a.context(self.root)
        p.unlink()
        with self.assertRaises(OSError):a.context(self.root)

    def test_plan_requires_actual_aligned_check(self):
        for field,value in [('target_alignment',None),('verdict','revise'),
                            ('verdict','insufficient_evidence'),('reviewer_run_id','someone-else'),
                            ('roadmap_hashes',{}),('feature_ids',['D99'])]:
            source,meta=self.package();payload=json.loads((self.root/meta).read_text())
            if field=='target_alignment':payload['records'][0].pop(field)
            else:payload['records'][0]['target_alignment'][field]=value
            (self.root/meta).write_text(json.dumps(payload))
            with self.subTest(field=field,value=value), self.assertRaises(ValueError):
                g.ingest(self.root,source,meta)
            self.assertTrue((self.root/source).stat().st_size)
        g.ingest(self.root,*self.package())
        g.validate_filed_plan(self.root,g.state(self.root),'MY-0001')

    def test_changed_context_blocks_ready_plan(self):
        g.ingest(self.root,*self.package())
        (self.root/a.CONTEXT_FILES[1]).write_text('Revised tree')
        with self.assertRaisesRegex(ValueError,'architecture context changed'):
            g.validate_filed_plan(self.root,g.state(self.root),'MY-0001')

    def test_unfiled_successor_cannot_roll_over(self):
        with self.assertRaisesRegex(ValueError,'No Luna-filed'):
            self.assert_successor()

    def test_exact_filed_successor_passes(self):
        receipt=self.file_successor()
        self.assertEqual(self.assert_successor()['receipt'],receipt['id'])
        for source,title,goal in [('different-source','Next test','Resolve retention blocker'),
                                  ('source-172','Different title','Resolve retention blocker'),
                                  ('source-172','Next test','Different goal')]:
            with self.assertRaises(ValueError):a.check_successor(self.root,source,title,goal)

    def test_rejection_supersedes_pass(self):
        self.file_successor();self.assert_successor()
        self.file_successor('revise')
        with self.assertRaisesRegex(ValueError,'not found.*aligned'):self.assert_successor()

    def test_changed_proposal_invalidates_check(self):
        self.file_successor();(self.root/'evidence.txt').write_text('Different proposed method')
        with self.assertRaisesRegex(ValueError,'evidence changed'):self.assert_successor()

    def test_changed_context_invalidates_successor(self):
        self.file_successor();(self.root/a.CONTEXT_FILES[2]).write_text('Different roadmap')
        with self.assertRaisesRegex(ValueError,'architecture context changed'):self.assert_successor()

    def test_registry_alignment_cannot_override_receipt(self):
        self.file_successor();s=g.state(self.root)
        s['records']['MY-N0001']['campaign_alignment']['reason']='Forged reason';g.save(self.root,s)
        with self.assertRaisesRegex(ValueError,'receipt/page'):self.assert_successor()

    def test_nonconclusion_does_not_require_successor(self):
        self.assertIsNone(a.check_output(self.root,'source-172',{'action':{'kind':'research'}}))

