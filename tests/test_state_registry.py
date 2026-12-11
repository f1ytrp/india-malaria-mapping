"""State registry (CODE-01): the six model states keep their old behaviour.

Run: python -m unittest tests/test_state_registry.py
"""
import importlib
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(ROOT / 'scripts' / 'multi-state'))
import state_registry as registry  # noqa: E402

# The tuple that run_baseline.py held before the registry existed.
OLD_STATES = ('HimachalPradesh', 'Bihar', 'Haryana', 'Punjab', 'Rajasthan', 'Uttarakhand')
NEW_STATES = ('Maharashtra', 'MadhyaPradesh', 'Jharkhand', 'Kerala', 'Karnataka', 'Odisha', 'Chhattisgarh', 'Gujarat', 'Mizoram', 'Tripura')


class Registry(unittest.TestCase):
    def test_model_states_unchanged(self):
        self.assertEqual(registry.MODEL_STATES, OLD_STATES)

    def test_run_baseline_reads_registry(self):
        import run_baseline
        self.assertEqual(tuple(run_baseline.STATES), OLD_STATES)

    def test_model_states_agree_with_state_config(self):
        """The registry repeats the folder and boundary of state_config.py. Drift must fail."""
        saved = {k: os.environ.get(k) for k in ('SOP_STATE', 'SOP_YEARS')}
        self.addCleanup(lambda: [os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
                                 for k, v in saved.items()])
        self.addCleanup(sys.modules.pop, 'state_config', None)
        for key in OLD_STATES:
            os.environ['SOP_STATE'] = key
            os.environ['SOP_YEARS'] = '2023'
            sys.modules.pop('state_config', None)
            config = importlib.import_module('state_config')
            entry = registry.get(key)
            self.assertEqual(Path(config.DISTRICT_PATH), ROOT / entry.boundary.path, key)
            self.assertEqual(Path(config.BASE_FOLDER).name, entry.name, key)
            self.assertTrue((ROOT / entry.boundary.path).is_file(), key)
            self.assertEqual(entry.years('model'), [2023])

    def test_new_states_have_observations_but_no_model(self):
        self.assertEqual(registry.OBSERVATION_STATES, NEW_STATES)
        for key in NEW_STATES:
            entry = registry.get(key)
            self.assertEqual(entry.years('observation'), [2022, 2023, 2024, 2025])
            self.assertEqual(entry.years('model'), [])   # the 2023 guard stays: no inputs yet
            self.assertEqual(entry.boundary.path, registry.INDIA_DISTRICTS)
            self.assertEqual(entry.boundary.state_field, 'statename')
        self.assertNotIn('Kerala', registry.MODEL_STATES)

    def test_keys_are_unique_and_slug(self):
        self.assertEqual(len(registry.REGISTRY), len(OLD_STATES) + len(NEW_STATES))
        self.assertEqual(registry.get('HimachalPradesh').slug, 'himachal-pradesh')
        self.assertEqual(registry.get('MadhyaPradesh').slug, 'madhya-pradesh')


if __name__ == '__main__':
    unittest.main()
