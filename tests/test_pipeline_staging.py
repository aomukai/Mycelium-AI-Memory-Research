import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch,Mock
from training import wiki_gate as gate
from training.pipeline_control import require_running
from training.lab_librarian import tick
from mycelium.luna_core import LunaCore
ROOT=Path(__file__).resolve().parents[1]


def module(name):
 spec=importlib.util.spec_from_file_location('test_'+name,ROOT/'pipeline'/f'{name}.py')
 mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod


class StagingTests(unittest.TestCase):
 def test_staged_gate_blocks_before_process_or_ledger(self):
  before=(ROOT/'wiki/registry.json').read_bytes()
  with patch.object(gate,'require_execution_host'), patch.object(gate,'require_pipeline_running',side_effect=ValueError('staged')), patch.object(gate.subprocess,'Popen') as proc:
   with self.assertRaisesRegex(ValueError,'staged'):gate.launch(ROOT,'MY-0001')
   proc.assert_not_called()
  self.assertEqual(before,(ROOT/'wiki/registry.json').read_bytes())

 def test_librarian_tick_does_not_launch_while_staged(self):
  runner=Mock()
  with patch.object(gate,'require_execution_host'), patch.object(gate,'require_pipeline_running',side_effect=ValueError('staged')):
   self.assertEqual(tick(ROOT,runner=runner)['status'],'paused')
  runner.assert_not_called()

 def test_core_does_not_launch_while_staged(self):
  runner=Mock()
  with patch('training.pipeline_control.require_running',side_effect=ValueError('staged')):
   with self.assertRaisesRegex(ValueError,'staged'):LunaCore(ROOT/'runs/unused',runner=runner).decide({'question':'x'})
  runner.assert_not_called()

 def test_dispatch_preserves_isolated_core_inputs(self):
  d=module('codex_dispatch');args=['exec','-C',str(ROOT/'.lab/core'),'--output-last-message',str(ROOT/'.lab/core/out.json')]
  out,prompt,research=d.prepare(args,'Only experimental evidence')
  self.assertFalse(research);self.assertEqual(prompt,'Only experimental evidence');self.assertIn('--ephemeral',out)

 def test_research_gets_current_compact_map(self):
  d=module('codex_dispatch')
  args=['exec','-C',str(ROOT/'.lab/run'),'--output-last-message',str(ROOT/'.lab/run/out.json')]
  timing={'source':'active_settings.orchestration.strategic_boundary_cooldown_seconds','cooldown_seconds':3600,'mode':'substantive_cycle'}
  with patch.object(d,'research_timing',return_value=timing) as timing_read:
   out,prompt,research=d.prepare(args,'Current activation data:\n'+json.dumps({'project_root':str(ROOT),'activation_id':'test-activation'}))
  timing_read.assert_called_once_with('test-activation')
  self.assertTrue(research);self.assertEqual(out[out.index('-C')+1],str(ROOT));self.assertIn('D27:',prompt)
  self.assertLess(len(prompt.encode()),20000)

 def test_dispatch_rejects_outside_paths(self):
  d=module('codex_dispatch')
  with self.assertRaises(ValueError):d.prepare(['exec','-C','/tmp'],'x')

 def test_switch_refuses_running_source_without_system_calls(self):
  s=module('switch')
  with patch.object(s,'PROFILE',Mock(read_text=Mock(return_value='{"selected":false}'))),patch.object(s,'state',return_value={'pipeline':('running','running'),'live_jobs':0}),patch.object(s.subprocess,'run') as run:
   with self.assertRaisesRegex(ValueError,'Pause'):s.switch('mycelium',apply=True)
   run.assert_not_called()

 def test_resume_with_paused_database_is_rejected(self):
  with tempfile.TemporaryDirectory() as tmp:
   r=Path(tmp);(r/'pipeline').mkdir();(r/'pipeline/profile.json').write_text(json.dumps({'selected':True,'execution_host':__import__('socket').gethostname().split('.')[0]}))
   db=r/'.lab/mission-hub';db.mkdir(parents=True)
   import sqlite3
   with sqlite3.connect(db/'mission-hub.sqlite3') as c:
    c.execute('create table pipeline_control(id text, desired_state text, applied_state text)')
    c.execute("insert into pipeline_control values('pipeline','paused','paused')")
   with self.assertRaisesRegex(ValueError,'paused'):require_running(r)
