"""Official role and Skill retirement boundaries; no model calls or user state."""
from pathlib import Path
import sys
import tomllib
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import doctor
import manage
from profiles import Profile,render_payload
from package import EXPECTED

class Sol61RetirementTests(unittest.TestCase):
    def test_all_sol_roles_bind_current_model_and_fixed_high(self):
        source=manage.source_files(ROOT)
        for mode in ('fixed','auto','adaptive'):
            payload=render_payload(source,Profile(mode))
            for name,raw in payload.items():
                if name.startswith('agents/') and 'sol' in name:
                    role=tomllib.loads(raw.decode())
                    self.assertEqual(role['model'],'gpt-6.1-sol')
                    if mode=='adaptive' or name.startswith('agents/cer-auto-'):
                        self.assertNotIn('model_reasoning_effort',role)
                    else:self.assertEqual(role['model_reasoning_effort'],'high')

    def test_retired_models_fail_role_validation_without_remapping(self):
        import tempfile
        for filename,(role,model,effort) in EXPECTED.items():
            if model!='gpt-6.1-sol':continue
            source=(ROOT/'agents'/filename).read_text(encoding='utf-8')
            with tempfile.TemporaryDirectory() as tmp:
                path=Path(tmp)/filename
                for retired in ('gpt-6-sol','gpt-5.6-sol'):
                    path.write_text(source.replace(model,retired),encoding='utf-8')
                    errors=doctor.validate_agent(path,(role,model,effort))
                    self.assertTrue(any('shipped preset expects model=' in error for error in errors))
                    self.assertIn(retired,path.read_text(encoding='utf-8'))

    def test_instructions_reject_retired_new_tasks_pins_fallback_and_reuse(self):
        text=(ROOT/'skills/codex-efficiency-router/references/effort.md').read_text(encoding='utf-8')
        self.assertIn('Never select gpt-6-sol or gpt-5.6-sol for new work, pins, fallback or owner reuse',text)
        self.assertIn('Retired-model requests fail rather than silently remap',text)
        self.assertIn('migration alias, not another model',text)

if __name__=='__main__':unittest.main()
