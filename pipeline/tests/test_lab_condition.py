"""Run with a disposable copy; never mutates the live Lab."""
import unittest,sqlite3,tempfile,sys
from pathlib import Path
ROOT=Path('/path/to/mycelium');sys.path.insert(0,str(ROOT/'pipeline/runtime'))
from mission_hub.store import MissionHubStore
from mission_hub import lab_condition as lc
class Conditions(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();db=Path(self.tmp.name)/'test.db'
  self.s=MissionHubStore(db);self.s.initialize()
  with self.s.transaction() as c:
   c.execute('DELETE FROM metadata WHERE key=?',(lc.KEY,));c.execute('DELETE FROM research_operator_requests')
   c.execute("UPDATE pipeline_control SET desired_state='running',applied_state='running'")
 def tearDown(self):self.tmp.cleanup()
 def test_running_allows_science(self):self.assertEqual(lc.status(self.s)['state'],'running');lc.require_science_ready(self.s)
 def test_manual_pause_blocks_science(self):
  self.s.request_pipeline_state('paused',actor='test');self.assertEqual(lc.status(self.s)['state'],'paused')
  with self.assertRaises(ValueError):lc.require_science_ready(self.s)
 def test_repair_pause_blocks_new_experiments_but_not_repair_dispatch(self):
  value=lc.set_condition(self.s,'paused','Repair in progress')
  self.assertEqual(self.s.pipeline_control()['desired_state'],'running')
  with self.assertRaises(ValueError):lc.require_science_ready(self.s)
  lc.resolve(self.s,value['id'],'Tests confirm repair');lc.require_science_ready(self.s)
 def test_stop_requires_help_and_stops_dispatch(self):
  with self.assertRaises(ValueError):lc.set_condition(self.s,'stopped','Hardware failed')
  v=lc.set_condition(self.s,'stopped','Hardware failed',action='Inspect trainbox')
  self.assertEqual(lc.status(self.s)['state'],'stopped');self.assertEqual(self.s.pipeline_control()['desired_state'],'paused')
  with self.assertRaises(ValueError):lc.set_condition(self.s,'paused','Downgrade')
  lc.resolve(self.s,v['id'],'Hardware repaired');self.assertEqual(self.s.pipeline_control()['desired_state'],'paused')
 def test_stale_clear_cannot_erase_new_problem(self):
  old=lc.set_condition(self.s,'paused','First');new=lc.set_condition(self.s,'paused','Second')
  with self.assertRaises(ValueError):lc.resolve(self.s,old['id'],'First fixed')
  self.assertEqual(lc.current(self.s)['id'],new['id'])
 def test_state_persists_across_store_reopen(self):
  v=lc.set_condition(self.s,'paused','Repair in progress');other=MissionHubStore(Path(self.tmp.name)/'test.db');self.assertEqual(lc.current(other)['id'],v['id'])
 def test_recovery_cannot_undo_operator_pause(self):
  v=lc.set_condition(self.s,'paused','Repair');self.s.request_pipeline_state('paused',actor='test');lc.resolve(self.s,v['id'],'Fixed');self.assertEqual(lc.status(self.s)['state'],'paused')
if __name__=='__main__':unittest.main()
