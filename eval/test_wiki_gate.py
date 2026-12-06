"""Gate tests use temporary ledgers and a dummy process, never research training."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from training import wiki_gate as g
from training import campaign_alignment as alignment
from training import research_review as review


class WikiGateTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        for d in ('wiki/inbox','wiki/campaigns','wiki/findings','training','eval'):(self.root/d).mkdir(parents=True)
        (self.root/'training/__init__.py').touch();(self.root/'eval/__init__.py').touch()
        self.addCleanup(patch.stopall)
        patch.object(g, 'require_pipeline_running', return_value=None).start()
        (self.root/'training/pipeline_control.py').write_text('def require_running(root): pass  # isolated dummy fixture only\n')
        shutil.copyfile(g.__file__,self.root/'training/wiki_gate.py')
        shutil.copyfile(review.__file__,self.root/'training/research_review.py')
        shutil.copyfile(alignment.__file__,self.root/'training/campaign_alignment.py')
        (self.root/'eval/dummy.py').write_text('from training.wiki_gate import guard\nfrom pathlib import Path\nguard("eval.dummy")\nPath("ran.txt").write_text("ok")\n')
        (self.root/'evidence.txt').write_text('evidence')
        for name in alignment.CONTEXT_FILES:
            path=self.root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text('Mechanical roadmap fixture')

    def approve(self, rid='MY-0001'):
        record = g.state(self.root)['records'][rid]
        payload = {key: 'Mechanical fixture, dummy process only.' for key in review.REASONS}
        payload.update(verdict='approve', reviewer_model='gpt-6-astra', reviewer_run_id='test-review',
                       plan_fingerprint=review.fingerprint(record),
                       evidence={path:g.digest((self.root/path).read_bytes())
                                 for path in (record['page'], 'evidence.txt')})
        return review.submit(self.root, rid, payload)

    def package(self,kind='plan',rid='MY-0001',result=None):
        page=f'wiki/campaigns/{rid}.md'
        (self.root/page).write_text(f'# {rid}\n## Campaign\nA fixed test.\n## Result\n{result or "Pending"}\n')
        record={'id':rid,'page':page,'campaign':'fixed test','sources':['evidence.txt'],'tags':['test']}
        if kind=='plan':record.update(command=['-m','eval.dummy'],configuration={'test':'dummy process only'},controls=['no training'])
        if kind=='plan':
            record['target_alignment']={
                'reviewer_model':'gpt-6-luna','reviewer_run_id':'test-luna',
                'verdict':'aligned','stage':'L1','feature_ids':['D01'],
                'claimed_target':'Mechanical fixture','actual_test':'Dummy only',
                'blocker':'Fixture gate','scope_limits':'No science','reason':'Mechanical contract',
                'roadmap_hashes':alignment.context(self.root)['hashes'],
                'evidence':{'evidence.txt':g.digest((self.root/'evidence.txt').read_bytes())}}
        if result:record.update(result=result,outcome='successful')
        metadata={'kind':kind,'librarian':'gpt-6-luna','agent_id':'test-luna','records':[record]}
        (self.root/'wiki/inbox/hand.md').write_text('Handoff contents')
        (self.root/'wiki/inbox/metadata.json').write_text(json.dumps(metadata))
        return 'wiki/inbox/hand.md','wiki/inbox/metadata.json'

    def test_plan_receipt_launch_and_result_gate(self):
        receipt=g.ingest(self.root,*self.package())
        self.assertEqual((self.root/'wiki/inbox/hand.md').stat().st_size,0)
        self.assertEqual(receipt['pages'][0]['id'],'MY-0001')
        self.approve()
        self.assertEqual(g.launch(self.root,'MY-0001'),0)
        self.assertTrue((self.root/'ran.txt').exists())
        s=g.state(self.root);self.assertEqual(s['records']['MY-0001']['state'],'result_pending')
        with self.assertRaises(ValueError):g.validate_ready(self.root,s,'MY-0001')
        # Include the launcher handoff as the consumed result source.
        _,meta=self.package('result',result='Finished successfully; marker verified.')
        (self.root/'wiki/inbox/hand.md').write_bytes(b'')
        g.ingest(self.root,'wiki/inbox/MY-0001-result.md',meta)
        self.assertIsNone(g.state(self.root)['active'])
        with self.assertRaises(ValueError):g.launch(self.root,'MY-0001')
        g.ingest(self.root,*self.package('plan','MY-0002'))
        self.approve('MY-0002')
        g.validate_ready(self.root,g.state(self.root),'MY-0002')

    def prelaunch_package(self):
        source, meta = self.package('result', result='Acceptance syntax failure; unmeasured.')
        payload = json.loads((self.root/meta).read_text())
        payload['records'][0].update(phase='prelaunch', outcome='failed')
        (self.root/meta).write_text(json.dumps(payload))
        new_source, new_meta = 'wiki/inbox/failure.md', 'wiki/inbox/failure.json'
        (self.root/new_source).write_bytes((self.root/source).read_bytes())
        (self.root/new_meta).write_bytes((self.root/meta).read_bytes())
        (self.root/source).write_bytes(b'')
        (self.root/meta).write_bytes(b'')
        return new_source, new_meta

    def test_prelaunch_failure_closes_without_running(self):
        plan = g.ingest(self.root, *self.package())
        before = g.state(self.root)['records']['MY-0001']
        (self.root/'eval/dummy.py').write_text('# repaired source')
        result = g.ingest(self.root, *self.prelaunch_package())
        record = g.state(self.root)['records']['MY-0001']
        self.assertEqual(record['state'], 'completed')
        self.assertEqual(record['phase'], 'prelaunch')
        self.assertEqual(record['outcome'], 'failed')
        self.assertNotIn('run', record)
        self.assertFalse((self.root/'ran.txt').exists())
        self.assertEqual(record['plan_receipt'], plan['id'])
        self.assertEqual(record['implementation_hashes'], before['implementation_hashes'])
        self.assertEqual(record['result_receipt'], result['id'])
        g.audit(self.root, g.state(self.root))
        with self.assertRaises(ValueError): g.launch(self.root, 'MY-0001')
        g.ingest(self.root, *self.package('plan', 'MY-0002'))
        self.approve('MY-0002')
        g.validate_ready(self.root, g.state(self.root), 'MY-0002')

    def test_prelaunch_rejects_invalid_outcome_metadata_and_states(self):
        g.ingest(self.root, *self.package())
        baseline = g.state(self.root)
        for change in ({'phase': None}, {'outcome': 'successful'}, {'run': {}},
                       {'command': ['-m', 'eval.other']}, {'configuration': {'changed': True}}):
            source, meta = self.prelaunch_package()
            payload = json.loads((self.root/meta).read_text())
            payload['records'][0].update(change)
            (self.root/meta).write_text(json.dumps(payload))
            with self.subTest(change=change), self.assertRaises(ValueError):
                g.ingest(self.root, source, meta)
            self.assertEqual(g.state(self.root), baseline)
            self.assertTrue((self.root/source).read_bytes())
        for state, active in [('running', 'MY-0001'), ('result_pending', 'MY-0001'),
                              ('completed', None), ('ready', 'MY-0002')]:
            ledger = json.loads(json.dumps(baseline))
            ledger['records']['MY-0001']['state'] = state
            ledger['active'] = active
            g.save(self.root, ledger)
            with self.subTest(state=state), self.assertRaises(ValueError):
                g.ingest(self.root, *self.prelaunch_package())

    def test_empty_inbox_is_not_a_receipt_and_direct_module_is_blocked(self):
        (self.root/'wiki/inbox/plan.md').touch()
        with self.assertRaises((ValueError,OSError)):g.validate_ready(self.root,g.state(self.root),'MY-0001')
        run=subprocess.run([sys.executable,'-m','eval.dummy'],cwd=self.root,capture_output=True,text=True)
        self.assertNotEqual(run.returncode,0);self.assertIn('Training blocked',run.stderr)
        self.assertFalse((self.root/'ran.txt').exists())

    def test_unwritten_page_preserves_source(self):
        source,meta=self.package();(self.root/'wiki/campaigns/MY-0001.md').unlink()
        with self.assertRaises(OSError):g.ingest(self.root,source,meta)
        self.assertGreater((self.root/source).stat().st_size,0)
        self.assertEqual(g.state(self.root)['revision'],0)

    def test_crash_after_commit_preserves_source_and_can_finish_cut(self):
        source,meta=self.package()
        with patch.object(g,'cut',side_effect=OSError('simulated interruption')):
            with self.assertRaises(OSError):g.ingest(self.root,source,meta)
        s=g.state(self.root);self.assertGreater((self.root/source).stat().st_size,0)
        with self.assertRaises(ValueError):g.validate_ready(self.root,s,'MY-0001')
        receipt=json.loads((self.root/s['receipts'][0]['path']).read_text());g.cut(self.root,receipt)
        self.approve()
        g.validate_ready(self.root,s,'MY-0001')

    def test_changed_inbox_is_not_cut(self):
        source,meta=self.package()
        with patch.object(g,'cut',side_effect=OSError('stop')):
            with self.assertRaises(OSError):g.ingest(self.root,source,meta)
        s=g.state(self.root);receipt=json.loads((self.root/s['receipts'][0]['path']).read_text())
        (self.root/source).write_text('new content')
        with self.assertRaises(ValueError):g.cut(self.root,receipt)
        self.assertEqual((self.root/source).read_text(),'new content')

    def test_page_or_receipt_revision_change_blocks_launch(self):
        receipt=g.ingest(self.root,*self.package())
        page=self.root/'wiki/campaigns/MY-0001.md';page.write_text(page.read_text()+'changed')
        with self.assertRaises(ValueError):g.validate_ready(self.root,g.state(self.root),'MY-0001')
        (self.root/f"wiki/receipts/{receipt['id']}.json").write_text('{}')
        with self.assertRaises(ValueError):g.validate_ready(self.root,g.state(self.root),'MY-0001')

    def test_failed_process_still_needs_result(self):
        p=self.root/'eval/dummy.py';p.write_text(p.read_text()+'raise SystemExit(9)\n')
        g.ingest(self.root,*self.package())
        self.approve()
        self.assertEqual(g.launch(self.root,'MY-0001'),9)
        s=g.state(self.root);r=s['records']['MY-0001']
        self.assertEqual(r['state'],'result_pending');self.assertEqual(r['run']['outcome'],'failed')
        with self.assertRaises(ValueError):g.ingest(self.root,*self.package('plan','MY-0002'))

    def test_missing_prior_result_receipt_blocks_new_plan_launch(self):
        r=g.ingest(self.root,*self.package('history',result='An old failure.'))
        g.ingest(self.root,*self.package('plan','MY-0002'))
        (self.root/f"wiki/receipts/{r['id']}.json").unlink()
        with self.assertRaises(OSError):g.validate_ready(self.root,g.state(self.root),'MY-0002')

    def test_command_must_match_reserved_module_and_arguments(self):
        g.ingest(self.root,*self.package())
        approval=self.approve()
        s=g.state(self.root);r=s['records']['MY-0001'];s['active']='MY-0001';r['state']='running'
        r['run']={'scientific_review_id':approval['id'],'scientific_review_sha256':g.digest(g.encoded(approval)),'token':'secret','launcher_pid':123,'plan_sha256':r['page_sha256'],'source_hashes':r['implementation_hashes']}
        g.save(self.root,s)
        with patch.object(g,'ROOT',self.root),patch.object(g.os,'getppid',return_value=123),patch.dict(g.os.environ,{'MYCELIUM_WIKI_CAMPAIGN':'MY-0001','MYCELIUM_WIKI_RUN_TOKEN':'secret'}):
            with patch.object(g.sys,'argv',['dummy']):g.guard('eval.dummy')
            with patch.object(g.sys,'argv',['dummy','--new-setting']):
                with self.assertRaises(SystemExit):g.guard('eval.dummy')

    def test_changed_implementation_requires_refiled_plan(self):
        g.ingest(self.root,*self.package())
        (self.root/'eval/dummy.py').write_text('raise SystemExit(0)\n')
        with self.assertRaises(ValueError):g.validate_ready(self.root,g.state(self.root),'MY-0001')

    def test_registry_command_cannot_depart_from_receipt(self):
        g.ingest(self.root,*self.package());s=g.state(self.root)
        s['records']['MY-0001']['command'].append('--changed');g.save(self.root,s)
        with self.assertRaises(ValueError):g.validate_ready(self.root,s,'MY-0001')

    def test_changed_dataset_requires_refiled_plan(self):
        source,meta=self.package();p=self.root/meta;package=json.loads(p.read_text())
        package['records'][0]['inputs']=['evidence.txt'];p.write_text(json.dumps(package))
        g.ingest(self.root,source,meta);(self.root/'evidence.txt').write_text('changed dataset')
        with self.assertRaises(ValueError):g.validate_ready(self.root,g.state(self.root),'MY-0001')


if __name__=='__main__':unittest.main()
