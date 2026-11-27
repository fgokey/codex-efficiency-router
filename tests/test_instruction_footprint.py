"""Readable loading/authority contracts and unchanged size gates; not model evals."""
from pathlib import Path
import shutil
import sys
import tempfile
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import doctor
from package import EXPECTED, INSTRUCTION_BUDGETS, PROJECT
from profiles import Profile
SKILL = ROOT / 'skills' / PROJECT / 'SKILL.md'


def contract_text():
    return '\n'.join(doctor.instruction_chain(SKILL).values())


class InstructionFootprintTests(unittest.TestCase):
    def test_tightened_source_budgets(self):
        for key, limit in {'core_skill_bytes': 5200, 'full_skill_bytes': 10800,
                           'discovery_description_characters': 180,
                           'role_developer_instruction_bytes': 950}.items():
            self.assertLessEqual(INSTRUCTION_BUDGETS[key], limit)
        self.assertEqual(doctor.validate_tree(SKILL, ROOT / 'agents'), [])

    def test_footprint_counts_core_once_and_every_reference(self):
        result = doctor.instruction_footprint(SKILL, ROOT / 'agents')
        refs = list((SKILL.parent / 'references').rglob('*.md'))
        self.assertEqual(result['core_skill_bytes'], len(SKILL.read_bytes()))
        self.assertEqual(result['full_skill_bytes'], len(SKILL.read_bytes()) +
                         sum(len(p.read_bytes()) + 1 for p in refs))
        self.assertEqual(len(result['reference_bytes']), len(refs))
        self.assertEqual(result['reference_separator_bytes'], len(refs))

    def test_report_never_calls_bytes_tokens_or_whole_task_savings(self):
        result = doctor.instruction_footprint(SKILL, ROOT / 'agents')
        self.assertEqual(result['token_counts'], 'NOT_MEASURED')
        self.assertEqual(result['whole_task_savings'], 'NOT_MEASURED')
        self.assertIn('UTF-8 source text', result['basis'])
        self.assertNotIn('total_task_tokens', result)

    def test_roles_measured_as_parsed_instructions_separately(self):
        result = doctor.instruction_footprint(SKILL, ROOT / 'agents')
        self.assertEqual(set(result['role_developer_instruction_bytes']), set(EXPECTED))
        for name in EXPECTED:
            data = tomllib.loads((ROOT / 'agents' / name).read_text(encoding='utf-8'))
            self.assertEqual(result['role_developer_instruction_bytes'][name],
                             len(data['developer_instructions'].encode('utf-8')))

    def test_role_bloat_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'sol-engineer.toml'
            source = (ROOT / 'agents' / path.name).read_text(encoding='utf-8')
            for role in ('sol_engineer', 'cer_auto_sol_engineer'):
                text = source.replace('developer_instructions = """',
                                      'developer_instructions = """' + 'padding ' * 130)
                path.write_text(text.replace('name = "sol_engineer"', f'name = "{role}"'), encoding='utf-8')
                errors = doctor.validate_agent(path, (role, 'gpt-6-sol', 'medium'), Profile())
                self.assertTrue(any('role instructions exceed' in e for e in errors))

    def test_reference_load_triggers_remain_reachable(self):
        text=SKILL.read_text(encoding='utf-8')
        for name in ('effort','routing','dispatch','quality'):
            self.assertEqual(text.count(f'references/{name}.md'),1)
        self.assertEqual(set(doctor.instruction_chain(SKILL)), {'SKILL.md',
            'references/dispatch.md','references/effort.md','references/quality.md','references/routing.md'})
        self.assertLess(text.index('## Completion'),text.index('## Routing'))
        self.assertIn('before planning/delegating failure-handling work',text)

    def test_both_host_names_render_the_same_complete_official_workflow(self):
        from manage import source_files
        from profiles import render_payload
        source=source_files(ROOT)
        for mode in ('fixed','auto','adaptive'):
            full=render_payload(source,Profile(mode))
            compat=render_payload(source,Profile(mode,host_mode='compat'))
            self.assertEqual(full,compat)
            self.assertEqual(set(full),set(source) | ({'agents/'+name for name in __import__('package').AUTO_EXPECTED} if mode=='auto' else set()))
            for key,raw in full.items():
                if key.startswith('agents/'):
                    data=tomllib.loads(raw.decode())
                    self.assertLessEqual(len(data['developer_instructions'].encode()),950)
                    if key.startswith('agents/cer-auto-') or mode=='adaptive':
                        self.assertNotIn('model_reasoning_effort',data)
                    elif data['model']=='gpt-6.1-sol':
                        self.assertEqual(data['model_reasoning_effort'],'high')

    def test_core_is_small_and_does_not_load_runtime_protocol(self):
        text=SKILL.read_text(encoding='utf-8')
        self.assertLessEqual(len(text.encode()),2048)
        for obsolete in ('UNKNOWN/MISMATCH','completion_check','prepare_agent_task','admitted_agent_task','HOLD;'):
            self.assertNotIn(obsolete,contract_text())
        for filename in EXPECTED:
            text=tomllib.loads((ROOT/'agents'/filename).read_text())['developer_instructions']
            self.assertNotIn('SKILL.md',text)
            self.assertNotIn('@include',text)
            self.assertIn('Reader only for large output',text)


if __name__ == '__main__':
    unittest.main()
