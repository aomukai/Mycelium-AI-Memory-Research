"""Scientific-review workflow tests; only temporary ledgers and dummy processes."""
import json
import unittest
from eval import test_wiki_gate as fixtures
from training import wiki_gate as g
from training import research_review as rr


class ResearchReviewTests(unittest.TestCase):
    setUp = fixtures.WikiGateTests.setUp
    package = fixtures.WikiGateTests.package
    approve = fixtures.WikiGateTests.approve

    def plan(self):
        g.ingest(self.root, *self.package())
        return g.state(self.root)['records']['MY-0001']

    def payload(self, verdict='approve'):
        r = g.state(self.root)['records']['MY-0001']
        value = {key:'Dummy test fixture has no research computation.' for key in rr.REASONS}
        value.update(verdict=verdict, reviewer_model='gpt-6-astra', reviewer_run_id='test-turn',
                     plan_fingerprint=rr.fingerprint(r),
                     evidence={path:g.digest((self.root/path).read_bytes())
                               for path in (r['page'], 'evidence.txt')})
        if verdict == 'research_theater':
            value['investigation_question'] = 'Why did the test fixture admit an uninformative plan?'
        return value

    def test_no_review_cannot_launch_or_create_run(self):
        self.plan()
        with self.assertRaisesRegex(ValueError, 'Astra must review'):
            g.launch(self.root, 'MY-0001')
        self.assertIsNone(g.state(self.root)['active'])
        self.assertFalse((self.root/'ran.txt').exists())
        self.assertNotIn('run', g.state(self.root)['records']['MY-0001'])

    def test_packet_can_be_read_before_approval(self):
        r = self.plan()
        packet = rr.packet(self.root, 'MY-0001')
        self.assertEqual(packet['plan_fingerprint'], rr.fingerprint(r))
        self.assertEqual(packet['page_sha256'], r['page_sha256'])

    def test_approval_runs_dummy_and_captures_exact_review(self):
        self.plan(); approved = self.approve()
        self.assertEqual(g.launch(self.root, 'MY-0001'), 0)
        run = g.state(self.root)['records']['MY-0001']['run']
        self.assertEqual(run['scientific_review_id'], approved['id'])
        self.assertEqual(run['scientific_review_sha256'], g.digest(g.encoded(approved)))

    def test_refiling_identical_page_requires_fresh_review(self):
        self.plan(); self.approve(); self.plan()
        with self.assertRaisesRegex(ValueError, 'stale'):
            g.validate_ready(self.root, g.state(self.root), 'MY-0001')
        self.approve()
        g.validate_ready(self.root, g.state(self.root), 'MY-0001')

    def test_changed_supporting_evidence_blocks_launch(self):
        self.plan(); self.approve()
        (self.root/'evidence.txt').write_text('changed')
        with self.assertRaisesRegex(ValueError, 'evidence changed'):
            g.launch(self.root, 'MY-0001')
        self.assertFalse((self.root/'ran.txt').exists())

    def test_reject_missing_reasoning_wrong_model_or_stale_fingerprint(self):
        self.plan()
        for change in ({'prerequisites':''}, {'reviewer_model':'gpt-6-sol'},
                       {'plan_fingerprint':'old'}, {'verdict':'looks good'},
                       {'evidence':{}}, {'reviewer_run_id':''}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                rr.submit(self.root, 'MY-0001', {**self.payload(), **change})
        self.assertEqual(rr.journal(self.root)['reviews'], [])

    def test_actual_page_is_required_not_just_other_files(self):
        self.plan(); value=self.payload()
        value['evidence']={'evidence.txt':g.digest((self.root/'evidence.txt').read_bytes())}
        with self.assertRaisesRegex(ValueError, 'actual filed wiki page'):
            rr.submit(self.root, 'MY-0001', value)

    def test_revise_blocks_but_does_not_fabricate_theater_investigation(self):
        self.plan(); self.approve()
        rr.submit(self.root, 'MY-0001', self.payload('revise'))
        with self.assertRaisesRegex(ValueError, 'Astra must review'):
            g.launch(self.root, 'MY-0001')
        self.assertEqual(rr.status(self.root)['open_investigations'], [])

    def test_theater_atomic_idempotent_and_cannot_bypass_with_new_plan(self):
        self.plan(); value=self.payload('research_theater')
        rejected=rr.submit(self.root, 'MY-0001', value)
        self.assertEqual(rr.submit(self.root, 'MY-0001', value), rejected)
        self.assertEqual(len(rr.journal(self.root)['reviews']), 1)
        self.assertEqual(rr.status(self.root)['open_investigations'], [rejected['investigation_id']])
        with self.assertRaisesRegex(ValueError, 'resolve the open'):
            self.approve()
        g.ingest(self.root, *self.package('plan', 'MY-0002'))
        with self.assertRaisesRegex(ValueError, 'resolve the open'):
            self.approve('MY-0002')
        with self.assertRaisesRegex(ValueError, 'open research investigation'):
            g.launch(self.root, 'MY-0002')
        # Investigation work remains possible and historical ledger stays valid.
        rr.packet(self.root, 'MY-0002'); g.audit(self.root, g.state(self.root))

    def test_investigation_needs_real_filing_then_fresh_review(self):
        self.plan()
        rejected=rr.submit(self.root, 'MY-0001', self.payload('research_theater'))
        iid=rejected['investigation_id']
        value={'cause_analysis':'Fixture issue demonstrated.', 'correction':'Proposal corrected.',
               'verification':'Dummy contract checked.', 'researcher_run_id':'test-resolution',
               'finding_receipt':'invented', 'evidence':{'evidence.txt':g.digest(b'evidence')}}
        with self.assertRaisesRegex(ValueError, 'missing filing receipt'):
            rr.resolve(self.root, iid, value)
        page='wiki/findings/MY-N0001.md'
        (self.root/page).write_text('# MY-N0001\nInvestigation '+iid+'\nDummy conclusion.')
        meta={'kind':'finding','librarian':'gpt-6-luna','agent_id':'test-luna','records':[
            {'id':'MY-N0001','page':page,'campaign':'fixture investigation','sources':['evidence.txt']}]}
        (self.root/'wiki/inbox/finding.md').write_text('Investigation fixture')
        (self.root/'wiki/inbox/finding.json').write_text(json.dumps(meta))
        receipt=g.ingest(self.root, 'wiki/inbox/finding.md', 'wiki/inbox/finding.json')
        value.update(finding_receipt=receipt['id'])
        value['evidence'][page]=g.digest((self.root/page).read_bytes())
        resolved=rr.resolve(self.root, iid, value)
        self.assertEqual(resolved['status'], 'resolved')
        self.assertEqual(rr.resolve(self.root, iid, value), resolved)
        self.assertEqual(rr.status(self.root)['open_investigations'], [])
        # Resolution is not itself approval.
        with self.assertRaisesRegex(ValueError, 'Astra must review'):
            g.launch(self.root, 'MY-0001')
        self.approve(); g.validate_ready(self.root, g.state(self.root), 'MY-0001')
        self.assertEqual(len(rr.journal(self.root)['reviews']), 2)

    def test_added_implementation_also_invalidates_filed_plan(self):
        self.plan(); self.approve()
        (self.root/'training/new_helper.py').write_text('# new code')
        with self.assertRaisesRegex(ValueError, 'implementation changed'):
            g.launch(self.root, 'MY-0001')

    def test_incomplete_theater_verdict_does_not_partially_commit(self):
        self.plan(); value=self.payload('research_theater')
        value.pop('investigation_question')
        with self.assertRaisesRegex(ValueError, 'investigation_question'):
            rr.submit(self.root, 'MY-0001', value)
        self.assertEqual(rr.journal(self.root)['reviews'], [])
        self.assertEqual(rr.status(self.root)['open_investigations'], [])

    def test_historical_results_do_not_require_retroactive_approval(self):
        g.ingest(self.root, *self.package('history', result='Retained historical evidence.'))
        self.assertEqual(g.audit(self.root, g.state(self.root))['verified_records'], 1)


if __name__ == '__main__': unittest.main()
