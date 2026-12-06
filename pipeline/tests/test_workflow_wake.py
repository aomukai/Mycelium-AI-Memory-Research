import contextlib
import importlib.util
import sqlite3
import unittest
from pathlib import Path
from unittest.mock import Mock,patch
import sys,tempfile,json,types
spec=importlib.util.spec_from_file_location('workflow_wake',Path(__file__).resolve().parents[1]/'runtime/mission_hub/workflow_wake.py')
w=importlib.util.module_from_spec(spec);spec.loader.exec_module(w)
class Store:
 def __init__(self):
  self.db=sqlite3.connect(':memory:');self.db.row_factory=sqlite3.Row
  self.db.executescript("""CREATE TABLE pipeline_control(id,desired_state,applied_state);INSERT INTO pipeline_control VALUES('pipeline','running','running');CREATE TABLE research_operator_requests(lab_id);CREATE TABLE research_labs(id,next_activation_at,updated_at);INSERT INTO research_labs VALUES('lab','2026-09-26T10:00:00Z','');CREATE TABLE research_activations(id,lab_id,status,sequence);INSERT INTO research_activations VALUES('a1','lab','complete',1);""")
  w.ensure(self.db);w.complete(self.db,'a1','2026-09-26T10:00:00Z')
  self.db.execute("INSERT INTO workflow_waits(source,lab,kind,target,fingerprint,status) VALUES('a1','lab','filing','wiki/inbox/x.md','hash','armed')");self.db.commit()
 @contextlib.contextmanager
 def transaction(self):
  with self.db:yield self.db
 def _connect(self):return self.transaction()
 def _event(self,*args):pass
class WakeTests(unittest.TestCase):
 def setUp(self):self.s=Store();self.lab={'id':'lab','next_activation_at':'2026-09-26T10:00:00Z'};self.now='2026-09-26T09:10:00Z';self.detect=Mock(return_value='receipt:1')
 def wake(self):return w.maybe_wake(self.s,self.lab,self.now,detect=self.detect)
 def test_once_and_cooldown_after_last_followup(self):
  self.assertTrue(self.wake());self.assertTrue(self.wake());self.detect.assert_called_once()
  w.begin(self.s.db,'lab','a2');self.assertEqual(w.complete(self.s.db,'a2','2026-09-26T10:11:00Z'),'2026-09-26T10:11:00Z')
  self.assertEqual(w.context(self.s,'a2')['mode'],'administrative_continuation')
 def test_unfinished_receipt_does_not_wake(self):self.detect.return_value=None;self.assertFalse(self.wake())
 def test_pause_keeps_event_pending(self):
  self.s.db.execute("UPDATE pipeline_control SET desired_state='paused'");self.assertFalse(self.wake());self.detect.assert_not_called()
  self.s.db.execute("UPDATE pipeline_control SET desired_state='running'");self.assertTrue(self.wake())
 def test_operator_wait_is_not_overridden(self):self.s.db.execute("INSERT INTO research_operator_requests VALUES('lab')");self.assertFalse(self.wake())
 def test_live_activation_is_not_duplicated(self):self.s.db.execute("UPDATE research_activations SET status='deciding'");self.assertFalse(self.wake())
 def test_failed_source_does_not_wake(self):self.s.db.execute("UPDATE research_activations SET status='failed'");self.assertFalse(self.wake())
 def test_followups_are_not_cut_off_by_old_early_wake_cap(self):
  self.s.db.execute('UPDATE workflow_cycles SET wakes=4');self.assertTrue(self.wake())
 def test_dependency_still_owns_cycle_after_deadline(self):
  self.now='2026-09-26T11:00:01Z';self.detect.return_value=None
  self.assertFalse(self.wake());self.assertIsNotNone(w.pending(self.s.db,'lab'))
  self.detect.return_value='receipt:1';self.assertTrue(self.wake())
  w.begin(self.s.db,'lab','a2');self.assertEqual(w.context(self.s,'a2')['mode'],'administrative_continuation')
  self.assertIsNone(w.context(self.s,'a2')['substantive_not_before'])
 def test_consumed_dependency_cannot_wake_again_in_same_cycle(self):
  self.assertTrue(self.wake());w.begin(self.s.db,'lab','a2')
  self.s.db.execute("INSERT INTO research_activations VALUES('a2','lab','complete',2)")
  self.s.db.execute("INSERT INTO workflow_waits(source,lab,kind,target,fingerprint,status) VALUES('a2','lab','filing','wiki/inbox/x.md','hash','armed')")
  self.assertFalse(self.wake());self.detect.assert_called_once()
 def test_scheduler_does_not_start_new_cycle_while_dependency_pending(self):
  from mission_hub.research_lab import ResearchLabCoordinator
  fake=Mock();fake.store=self.s;fake._pending_activation.return_value=None
  lab={'id':'lab','next_activation_at':'2000-01-01T00:00:00Z'}
  self.s.db.execute('CREATE TABLE research_operator_messages(lab_id,delivered_at)')
  with patch('mission_hub.research_lab.workflow_wake',w),patch.object(w,'completion',return_value=None),patch.object(w,'maybe_wake',return_value=False):
   self.assertIsNone(ResearchLabCoordinator._advance(fake,lab,actor='test',allow_new_work=True))
  fake._begin_activation.assert_not_called()
 def test_stale_wait_after_newer_activation(self):self.s.db.execute("INSERT INTO research_activations VALUES('a2','lab','complete',2)");self.assertFalse(self.wake())
 def test_regular_turn_supersedes_wait(self):w.begin(self.s.db,'lab','a2');self.assertEqual(self.s.db.execute('SELECT status FROM workflow_waits').fetchone()[0],'superseded')
 def test_exact_receipt_hash_and_failure_termination(self):
  gate=types.SimpleNamespace(state=lambda root:{'receipts':[{'id':'r'}],'records':{'MY-0004':{'state':'result_pending','run':{'started_at':'start','ended_at':'end','outcome':'interrupted'}}}},check_receipt=lambda *a,**k:{'inputs':[{'path':'wiki/inbox/x.md','sha256':'right'}]})
  with patch.dict(sys.modules,{'training':types.SimpleNamespace(wiki_gate=gate)}):
   self.assertIsNone(w.completion(Path('/tmp'),{'kind':'filing','target':'wiki/inbox/x.md','fingerprint':'wrong'}))
   self.assertEqual(w.completion(Path('/tmp'),{'kind':'filing','target':'wiki/inbox/x.md','fingerprint':'right'}),'receipt:r')
   self.assertEqual(w.completion(Path('/tmp'),{'kind':'experiment','target':'MY-0004','fingerprint':'start'}),'termination:end:interrupted')
   self.assertIsNone(w.completion(Path('/tmp'),{'kind':'experiment','target':'MY-0004','fingerprint':'other'}))
if __name__=='__main__':unittest.main()
