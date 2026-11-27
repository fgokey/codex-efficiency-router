"""Distribution/CLI contracts and readable instruction boundaries, not live compliance.

Keep executable policy tests separate. These assertions cover meaning-bearing
sentences in the compact instructions, not obsolete wording or protocol repetition.
"""
from pathlib import Path
import inspect
import json
import re
import shutil
import sys
import tempfile
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import install
import uninstall
import doctor
from package import EXPECTED, INSTRUCTION_BUDGETS, PROJECT

SKILL = ROOT / 'skills' / PROJECT


def contract_text():
    return '\n'.join(doctor.instruction_chain(SKILL / 'SKILL.md').values())


class DocumentedContractTests(unittest.TestCase):
    def requires(self, *phrases, file=None):
        text = (SKILL / file).read_text(encoding='utf-8') if file else contract_text()
        for phrase in phrases:
            self.assertIn(phrase, text)

    def test_readme_cli_options_match_real_parsers(self):
        modules = {'install': install, 'uninstall': uninstall, 'doctor': doctor}
        for filename in ('README.md', 'README.zh-CN.md', 'docs/INSTALL.md', 'docs/ACCEPTANCE.md'):
            text = (ROOT / filename).read_text(encoding='utf-8')
            for block in re.findall(r'```(?:sh|bash|powershell)\n(.*?)```', text, re.S):
                commands = re.findall(r'scripts[/\\](install|uninstall|doctor)\.py([^\n]*)', block)
                commands += re.findall(r'\.\\cer\.ps1 (install|uninstall|doctor)([^\n]*)', block)
                for script, rest in commands:
                    accepted = modules[script].build_parser()._option_string_actions
                    for option in re.findall(r'--[a-z][a-z0-9-]*', rest):
                        self.assertIn(option, accepted, f'{filename}: {script}.py {option}')

    def test_exactly_five_roles_match_authoritative_preset_table(self):
        self.assertEqual(len(EXPECTED), 5)
        self.assertEqual({p.name for p in (ROOT / 'agents').glob('*.toml')}, set(EXPECTED))
        for filename, (role, model, effort) in EXPECTED.items():
            data = tomllib.loads((ROOT / 'agents' / filename).read_text(encoding='utf-8'))
            self.assertEqual((data['name'], data['model'], data['model_reasoning_effort']), (role, model, effort))
            for path in (f'skills/{PROJECT}/references/effort.md',):
                rows = [line for line in (ROOT / path).read_text(encoding='utf-8').splitlines()
                        if line.startswith('|') and f'`{role}`' in line]
                self.assertEqual(len(rows), 1, (path, role))
                self.assertIn(model, rows[0]); self.assertIn(effort, rows[0])

    def test_restore_is_explicit_not_an_uninstall_option(self):
        self.assertIn('--restore', install.build_parser()._option_string_actions)
        self.assertEqual(set(uninstall.build_parser()._option_string_actions),
                         {'-h', '--help', '--scope', '--project-root', '--dry-run', '--force'})
        self.assertNotIn('restore(', inspect.getsource(uninstall.main))

    def test_policy_budgets_and_version_match_code(self):
        policy = json.loads((ROOT / 'policy/routing-policy.json').read_text(encoding='utf-8'))
        for key, value in INSTRUCTION_BUDGETS.items():
            self.assertEqual(policy['budgets'][key], value)
        self.assertEqual(policy['version'], (ROOT / 'VERSION').read_text().strip())

    def test_full_reference_budget_detects_hidden_bloat(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill = Path(tmp) / PROJECT
            shutil.copytree(SKILL, skill)
            (skill / 'references/extra.md').write_text('padding ' * 2000)
            self.assertTrue(any('ALL references' in e for e in doctor.validate_tree(skill / 'SKILL.md', ROOT / 'agents')))

    def test_staged_role_reference_is_validated_and_missing_preset_still_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill = Path(tmp) / PROJECT
            shutil.copytree(SKILL, skill)
            self.assertEqual(doctor.validate_tree(skill / 'SKILL.md', ROOT / 'agents'), [])
            path = skill / 'references/effort.md'
            original = path.read_text(encoding='utf-8')
            bad = original.replace('gpt-6-astra', 'missing-model')
            self.assertNotEqual(bad, original); path.write_text(bad, encoding='utf-8')
            self.assertIn('missing Astra preset', doctor.validate_tree(skill / 'SKILL.md', ROOT / 'agents'))

    def test_ambiguous_or_duplicate_metadata_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill = Path(tmp) / PROJECT
            shutil.copytree(SKILL, skill)
            path = skill / 'SKILL.md'; original = path.read_text(encoding='utf-8')
            self.assertEqual(doctor.validate_tree(path, ROOT / 'agents'), [])
            for bad in (original.replace('description: ', 'description: malformed: ', 1),
                        original.replace('name: codex-efficiency-router', 'name: codex-efficiency-router\nname: duplicate'),
                        original.replace('description: ', 'description: # missing ', 1)):
                self.assertNotEqual(bad, original); path.write_text(bad, encoding='utf-8')
                self.assertTrue(any('frontmatter' in e for e in doctor.validate_tree(path, ROOT / 'agents')))

    def test_official_workflow_has_no_private_gate_or_global_parent_lock(self):
        self.requires('Keep the parent model unchanged', 'Simple authorized parent operations stay local',
                      'Actual sandbox, read-only roles and user permissions prevail',
                      'missing model metadata adds no restriction', 'No classifier call, nested model CLI/API')
        text=contract_text()
        for obsolete in ('prepare_agent_task', 'admitted_agent_task', 'completion_check',
                         'Root Astra defaults read-only', 'UNKNOWN/MISMATCH blocks writes', 'HOLD;'):
            self.assertNotIn(obsolete,text)
        self.requires('No private completion tool, runtime database/log lookup or identity receipt is required')

    def test_explicit_overrides_and_role_overlay_are_distinguished(self):
        self.requires('explicit spawn arguments > agents defaults > parent settings, before role overlay',
                      'explicit model, reasoning_effort and `fork_turns=none`',
                      'auto aliases omit effort so explicit effort works',
                      'Ordinary fixed `sol61_engineer` and `sol_engineer` pin high',
                      'Requested settings do not prove actual execution', file='references/effort.md')

    def test_engineering_and_review_default_and_supported_adjustment(self):
        self.requires('Default engineering AND review use Sol61/high',
                      'confirmed simple work may use medium', 'Low remains opt-in',
                      'Respect explicit pins', 'never silently remap', file='references/effort.md')

    def test_astra_new_and_existing_tasks_need_both_reasons(self):
        self.requires('parent explains both why the task is very complex and why Sol61 is unsuitable',
                      'new work sent to an existing Astra', 'continue does not waive it',
                      'not globally to a parent sharing its model', file='references/routing.md')
        astra=tomllib.loads((ROOT/'agents/astra-architect.toml').read_text())
        self.assertEqual(astra['sandbox_mode'],'read-only')
        self.assertIn('Always read-only',astra['developer_instructions'])

    def test_full_failure_chain_is_concrete_and_before_edits(self):
        self.requires('Before edits, state accepted scope and checkable acceptance',
                      'trigger/request, ownership/register/publish, cancellation/cleanup/notify/retry, and cleanup failures',
                      'platform/macros, consumers and lifecycle effects',
                      'loss/eviction/coalescing effects or prove safe discard/replay/rebuild',
                      'source evidence or a requirement violation',
                      'Reopen exclusions only on changed evidence/premises', file='references/quality.md')

    def test_existing_cli_status_and_output_are_reviewed_before_edits(self):
        self.requires('Before edits', 'Preserve existing caller/CLI status/output contracts',
                      file='references/quality.md')

    def test_secondary_compensation_failures_remain_in_quality_scope(self):
        self.requires('Test failed rollback/cleanup too',
                      'preserve primary and secondary errors', 'continue other recovery', 'expose cleanup-only failures', file='references/quality.md')

    def test_parent_reviews_production_changes_and_rework(self):
        self.requires('actual production diff plus critical source and test evidence, including parent-written changes',
                      'child reports alone do not suffice', 'Send concrete rework to the owner',
                      'explicitly re-review the changed result and failed/affected checks',
                      'Begin independent review early', 'owner continues independent work', file='references/dispatch.md')

    def test_unit_context_and_deltas_preserve_ownership(self):
        self.requires('Check authority, exclusive scope and capacity', 'unit-specific context',
                      'facts/assumptions', 'revision/dirt', 'chain/rationale/invariants/test boundaries',
                      'Loaded owner: deltas', 'do not resend unchanged rules or reports',
                      'Delegate diagnosis/fix/checks together', 'no auto-revert', file='references/dispatch.md')
        for filename in EXPECTED:
            text=tomllib.loads((ROOT/'agents'/filename).read_text())['developer_instructions']
            for boundary in ('Read repo rules', 'critical gaps block affected work', 'retry history across workers',
                             'PASS/PARTIAL/BLOCKED', 'never parent completion', 'UNKNOWN'):
                self.assertIn(boundary,text,filename)
            for obsolete in ('RELEASED', 'HOLD:', 'binding ref', 'Parent releases'):
                self.assertNotIn(obsolete,text,filename)

    def test_native_reads_large_output_and_waits_are_bounded(self):
        self.requires('Batch independent targeted native reads', 'For large output, Reader',
                      'preserve exit status, counts, errors and cursors',
                      'Reader is optional and never a prerequisite for every tool call', file='references/quality.md')
        self.requires('Wait only after reviewing available work and exhausting independent useful work',
                      'one native event wait', 'never start another wait cell',
                      'No polling, repeated progress requests or unchanged checklists', file='references/dispatch.md')

    def test_build_resume_recovers_complete_environment_before_retry(self):
        self.requires('Before a build/resume, locate the last successful command',
                      'toolchain/SDK/environment', 'Reuse verified environment evidence',
                      'check only changed or missing dependencies, together',
                      'If unavailable or stale, diagnose the first failure before retrying',
                      'do not guess environment variables one at a time', file='references/quality.md')

    def test_fresh_independent_units_preserve_same_chain_rework_and_history(self):
        self.requires('within one unit', 'work sharing source/causal context; no new child solely for a deliverable boundary',
                      'fresh no-history child with a compact handoff', 'reuse evidence, not chat history',
                      'Same-chain rework stays with its owner',
                      'Idle owners: followup_task starts work, send_message does not',
                      'preserve attempts and open findings across handoffs', file='references/dispatch.md')

    def test_routine_results_use_completion_without_hiding_new_blockers(self):
        self.requires('stable review handoffs, actionable blockers/decisions, scope changes or findings',
                      'Routine evidence once in final', 'use native completion notifications',
                      'not acknowledgements',
                      file='references/dispatch.md')
        for filename in EXPECTED:
            instructions=tomllib.loads((ROOT/'agents'/filename).read_text())['developer_instructions']
            self.assertIn('Final: evidence/',instructions,filename)
            self.assertIn('Message stable review handoffs, actionable blockers/decisions, scope changes or findings',instructions,filename)
            if filename != 'astra-architect.toml':
                self.assertIn('trace failures and failed recovery',instructions,filename)

    def test_unit_boundary_does_not_keep_whole_project_in_one_child(self):
        self.requires('Unit: one accepted deliverable, not the project',
                      'For unrelated work', 'Gate only dependent changes on acceptance', 'fresh no-history child with a compact handoff', 'reuse evidence, not chat history',
                      'Same-chain rework stays with its owner',
                      'preserve attempts and open findings across handoffs', file='references/dispatch.md')

    def test_targeted_reads_keep_complete_changed_hunk_and_failure_path_review(self):
        self.requires('locate symbols/changed hunks first',
                      'relevant ranges and adjacent failure paths',
                      'Review every changed hunk; split large diffs',
                      'Recover only missing relevant ranges after truncation', file='references/quality.md')

    def test_final_reconciliation_and_q_and_a_do_not_need_stop_loop(self):
        self.requires('original user goal, accepted scope, all required items and current authority',
                      'COMPLETE: each requirement has evidence', 'finish unaffected work',
                      'independent Q&A answer can end its turn without erasing historical engineering work',
                      'without a Stop loop', 'Never weaken assertions',
                      'Failed build: no dependent tests or old binaries', file='references/quality.md')

    def test_delivery_keeps_existing_user_authority(self):
        self.requires('commit/push/deploy require user authority and exact destinations')
        for filename in EXPECTED:
            data=tomllib.loads((ROOT/'agents'/filename).read_text())
            if data['name']!='astra_architect':
                self.assertIn('Commit/push/deploy/publish: user authority',data['developer_instructions'])
                self.assertIn('exact repo/ref/destination/checks',data['developer_instructions'])


if __name__ == '__main__':
    unittest.main()
