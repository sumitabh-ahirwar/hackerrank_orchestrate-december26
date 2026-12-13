"""Run the same adversarial agent checks under normal unittest discovery."""
import io,sys,unittest
from contextlib import redirect_stdout
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from reliability import agent_probes

class ReliabilityTests(unittest.TestCase):
    def test_adversarial_controls(self):
        with redirect_stdout(io.StringIO()):
            results=agent_probes()
        self.assertTrue(results)
        for name,(ok,detail) in results.items():
            with self.subTest(fixture=name):
                self.assertTrue(ok,detail)
