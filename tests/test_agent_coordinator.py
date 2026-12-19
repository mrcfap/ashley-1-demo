import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from app.agents.autonomous.coordinator import CodingCoordinator

class TestCoordinator(unittest.TestCase):
    def test_mission_creation_and_no_production_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'demo.py').write_text('x = 1\n', encoding='utf8')
            c = CodingCoordinator(root)
            mission = c.create_mission('Melhorar demo', ['demo.py'])
            self.assertEqual(mission['status'], 'AGUARDANDO_CANDIDATO')
            self.assertEqual((root / 'demo.py').read_text(), 'x = 1\n')
            with self.assertRaises(ValueError):
                c.analyze(mission['id'], {'../outside.py': 'x = 2'})
            self.assertEqual((root / 'demo.py').read_text(), 'x = 1\n')

    def test_report_distinguishes_static_from_execution(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'demo.py').write_text('x = 1\n', encoding='utf8')
            c = CodingCoordinator(root)
            empty = c.create_mission('Sem escopo')
            with self.assertRaises(ValueError):
                c.analyze(empty['id'], {'demo.py': 'x = 2'})
            mission = c.create_mission('Melhorar demo', ['demo.py'])
            report = c.analyze(mission['id'], {'demo.py': 'x = 2'})['report']
            self.assertTrue(report['static_checks_passed'])
            self.assertFalse(report['functional_tests_executed'])
            self.assertFalse(report['os_isolation_verified'])
            self.assertTrue(report['owner_approval_required'])
            self.assertEqual(len(report['candidate_hashes']['demo.py']), 64)
            self.assertEqual((root / 'demo.py').read_text(), 'x = 1\n')

if __name__ == '__main__':
    unittest.main()
