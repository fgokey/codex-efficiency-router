"""Official Hook boundary tests; no private host adapters or model calls."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
GUARD = ROOT / 'hooks/astra_write_guard.py'


class DispatchCoherenceTests(unittest.TestCase):
    def call(self, name, data, **extra):
        event = dict(hook_event_name='PreToolUse', tool_name=name, tool_input=data, **extra)
        result = subprocess.run([sys.executable, '-I', '-B', str(GUARD)], input=json.dumps(event),
                                text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout) if result.stdout else {}

    def test_official_spawn_and_ordinary_followup_need_no_receipt_or_database(self):
        for name, data in (
            ('spawn_agent', {'agent_type':'sol61_engineer', 'model':'gpt-6.1-sol', 'reasoning_effort':'high', 'message':'Implement the scoped fix.'}),
            ('followup_task', {'target':'existing-child', 'message':'Continue the same task.'}),
            ('send_input', {'id':'existing-child', 'message':'Review this new scoped change.'})):
            with self.subTest(name=name):
                self.assertEqual(self.call(name, data, model='unknown'), {})

    def test_named_role_overlay_is_left_to_official_host_and_direct_retired_request_is_rejected(self):
        self.assertEqual(self.call('spawn_agent', {'agent_type':'sol61_engineer',
            'model':'gpt-6-astra', 'reasoning_effort':'medium', 'message':'Continue'}), {})
        result = self.call('spawn_agent', {'model':'gpt-6-sol','reasoning_effort':'high'})
        self.assertEqual(result['hookSpecificOutput']['permissionDecision'], 'deny')
        self.assertNotIn('updatedInput', result['hookSpecificOutput'])

    def test_unexposed_transport_is_a_coverage_gap_not_a_global_lock(self):
        for data in ('encrypted-tool-parameters', None, {}):
            with self.subTest(data=data):
                self.assertEqual(self.call('spawn_agent', data), {})

    def test_chat_target_does_not_become_child_ownership_or_authority(self):
        for target in ('specified-chat', 'unrelated-chat', 'archived-chat'):
            with self.subTest(target=target):
                self.assertEqual(self.call('mcp__codex_app__send_message_to_thread',
                    {'threadId':target, 'hostId':'local', 'prompt':'Only official authorization applies.'}), {})
        # Empty Hook output is abstention; actual send authorization and archival
        # remain the official tool's responsibility, never Router permission.


if __name__ == '__main__':
    unittest.main()
