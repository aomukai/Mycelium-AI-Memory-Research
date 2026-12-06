import importlib.util
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

PROJECT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(PROJECT), str(PROJECT/'pipeline/runtime')]
spec = importlib.util.spec_from_file_location('timing_dispatch', PROJECT/'pipeline/codex_dispatch.py')
dispatch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dispatch)


class ResearchTimingTests(unittest.TestCase):
    def test_live_settings_replace_old_timing_and_preserve_research(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            database = root/'.lab/mission-hub/mission-hub.sqlite3'
            database.parent.mkdir(parents=True)
            with sqlite3.connect(database) as db:
                db.executescript("CREATE TABLE workflow_activations(id,cycle,continuation);"
                                 "CREATE TABLE research_activations(id,finished_at);"
                                 "INSERT INTO research_activations VALUES('cycle','2026-09-26T07:27:08Z');"
                                 "INSERT INTO workflow_activations VALUES('early','cycle',1);")
            settings = {'orchestration': {'strategic_boundary_cooldown_seconds': 60}}
            task = {'activation_id': 'regular', 'todo': {'focus': 'Compare memory recall',
                    'next_questions': ['Old scheduler deadline 17:27 JST']},
                    'observation': {'heartbeat_seconds': 3600}}
            with patch.object(dispatch, 'ROOT', root), \
                 patch('mission_hub.config.load_config_bundle'), \
                 patch('mission_hub.lab.LabStore.active_settings', return_value=settings):
                def refresh():
                    prompt = dispatch.refresh_timing('prefix\nCurrent activation data:\n'+json.dumps(task)+'\nSuffix')
                    self.assertTrue(prompt.endswith('\nSuffix'))
                    return json.JSONDecoder().raw_decode(prompt.split('Current activation data:', 1)[1].lstrip())[0]
                first = refresh()
                self.assertEqual(first['todo'], task['todo'])  # Evidence is not regex-deleted.
                self.assertEqual(first['observation']['research_timing']['cooldown_seconds'], 60)
                self.assertEqual(first['observation']['research_timing']['mode'], 'substantive_cycle')
                self.assertIsNone(first['observation']['research_timing']['substantive_not_before'])
                task['activation_id'] = 'early'
                task['observation']['workflow_continuation'] = {'mode': 'administrative_continuation',
                                                               'substantive_not_before': 'stale'}
                settings['orchestration']['strategic_boundary_cooldown_seconds'] = 120
                second = refresh()['observation']
                self.assertEqual(second['heartbeat_seconds'], 120)
                self.assertIsNone(second['research_timing']['substantive_not_before'])
                self.assertEqual(second['research_timing']['cooldown_starts'], 'workflow_finished_at')
                self.assertEqual(second['workflow_continuation']['substantive_not_before'],
                                 second['research_timing']['substantive_not_before'])


if __name__ == '__main__':
    unittest.main()
