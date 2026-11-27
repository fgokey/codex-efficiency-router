"""Removal of private handshake and forced-completion runtime dependencies."""
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ControlPreparationTests(unittest.TestCase):
    def test_reader_no_longer_exposes_an_admission_or_receipt_protocol(self):
        result = subprocess.run([sys.executable, '-I', '-B', str(ROOT/'hooks/readonly_reader.py'), 'assignment'],
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 2)
        self.assertNotIn('VERIFIED', result.stdout)
        self.assertNotIn('receipt', result.stdout)
        help_result = subprocess.run([sys.executable, '-I', '-B', str(ROOT/'hooks/readonly_reader.py'), '--help'],
                                     capture_output=True, text=True, timeout=10)
        self.assertEqual(help_result.returncode, 0, help_result.stderr)
        self.assertIn('batch', help_result.stdout)
        self.assertNotIn('HOLD', help_result.stdout)

    def test_public_hook_has_no_stop_or_parent_completion_injection(self):
        import json
        hooks = json.loads((ROOT/'hooks/hooks.json').read_text())['hooks']
        self.assertNotIn('Stop', hooks)
        self.assertNotIn('SubagentStop', hooks)


if __name__ == '__main__':
    unittest.main()
