"""Hook has no hidden state or Reader startup on the ordinary tool path."""
import copy
import json
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class HookCodeReuseTests(unittest.TestCase):
    def test_decisions_do_not_read_runtime_files_or_launch_reader(self):
        guard = runpy.run_path(str(ROOT/'hooks/astra_write_guard.py'))
        calls = [('spawn_agent', {'model':'gpt-6.1-sol','reasoning_effort':'high'}),
                 ('followup_task', {'target':'old-astra','message':'Continue'}),
                 ('mcp__codex_app__read_thread', {'threadId':'chat'}),
                 ('exec_command', {'cmd':'git status --short'})]
        with patch('builtins.open', side_effect=AssertionError('runtime state read')), \
             patch('subprocess.run', side_effect=AssertionError('reader process')), \
             patch.object(runpy, 'run_path', side_effect=AssertionError('dynamic policy load')):
            for name, data in calls:
                event = dict(hook_event_name='PreToolUse',tool_name=name,tool_input=data,model='unknown')
                before=copy.deepcopy(event)
                self.assertEqual(guard['decide'](event), {})
                self.assertEqual(event,before)

    def test_followup_rationale_is_workflow_only_when_receiver_identity_is_not_exposed(self):
        guard=runpy.run_path(str(ROOT/'hooks/astra_write_guard.py'))
        for message in ('continue','old receipt','new work'):
            self.assertEqual(guard['decide'](dict(hook_event_name='PreToolUse',tool_name='followup_task',
                tool_input={'target':'opaque-recipient','message':message})),{})
        # This cannot assert Astra reuse compliance; the parent must reassess the
        # current task and disclose the lack of a mechanical receiver check.


if __name__ == '__main__':
    unittest.main()
