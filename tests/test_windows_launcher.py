"""Launcher behavior, isolated from user configuration; Windows CI runs native PS.

Fake old runtimes test selection, not Python 3.10 compatibility. A separate CI job
also exercises an actual 3.10 default and an explicit real 3.12 override.
"""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PWSH = shutil.which('pwsh')


class LauncherPackagingTests(unittest.TestCase):
    def test_launcher_is_in_source_distribution(self):
        sys.path.insert(0, str(ROOT / 'scripts'))
        from release_package import source_payload
        self.assertIn('cer.ps1', source_payload())

    def test_windows_readmes_use_checked_launcher(self):
        for name in ('README.md', 'README.zh-CN.md'):
            text = (ROOT / name).read_text(encoding='utf-8')
            blocks = re.findall(r'```powershell\n(.*?)```', text, re.S)
            self.assertTrue(blocks)
            self.assertFalse(any(re.search(r'\bpy -3 scripts/', b) for b in blocks))
            self.assertIn('CER_PYTHON', text)
            self.assertIn('cer.ps1 host --restore [--dry-run]', text)
            self.assertTrue('official Codex' in text or '官方 Codex' in text)


@unittest.skipUnless(os.name == 'nt' and PWSH, 'native Windows PowerShell launcher tests')
class WindowsLauncherTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.project = self.root / "project with space and O'Brien"
        self.project.mkdir()
        self.env = dict(os.environ, CER_PYTHON=sys.executable,
                        CODEX_HOME=str(self.root / 'isolated codex home'))

    def invoke(self, *args, env=None, entry='cer.ps1', host=PWSH):
        return subprocess.run([host, '-NoProfile', '-NonInteractive', '-File', str(ROOT / entry), *args],
                              env=env or self.env, capture_output=True, text=True,
                              encoding='utf-8', errors='replace', timeout=30)

    def test_native_cli_environment_adapter_removes_null_without_user_writes(self):
        entry = str(ROOT / 'cer.ps1').replace("'", "''")
        code = """. 'ENTRY'
foreach ($name in @('Get-CerUserCli', 'Set-CerUserCli')) {
    $body = (Get-Item "function:$name").ScriptBlock.ToString()
    if (-not $body.Contains(", 'User'")) { throw 'expected native environment target' }
    $body = $body.Replace(", 'User'", ", 'Process'")
    Set-Item "function:$name" ([scriptblock]::Create($body))
}
Set-CerUserCli 'isolated-host-fixture'
$preserved = (Get-CerUserCli) -ceq 'isolated-host-fixture'
Set-CerUserCli $null
@{preserved=$preserved; removed=($null -eq (Get-CerUserCli))} | ConvertTo-Json -Compress
""".replace('ENTRY', entry)
        result = subprocess.run([PWSH, '-NoProfile', '-NonInteractive', '-Command', code],
                                env=self.env, capture_output=True, text=True,
                                encoding='utf-8', errors='replace', timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), dict(preserved=True, removed=True))

    def fake_old(self, path):
        path.write_text('@echo off\necho ' + json.dumps({'executable': sys.executable, 'version': [3, 10, 99]}) + '\nexit /b 0\n')
        return path

    def selection_record(self, **changes):
        record = dict(owner='cer-native-host-selection', schema=1,
                      cli=str(self.project / 'legacy host/codex.exe'), previous_cli=None)
        record.update(changes)
        return record

    def host_scenario(self, arguments, *, user_cli=None, record=None, fail_set=False,
                      ignore_set=False, selection_path=None, installed=False):
        """Exercise legacy restore against temporary receipts and mocked OS effects."""
        state = selection_path or self.root / 'selection.json'
        if record is not None:
            state.parent.mkdir(parents=True, exist_ok=True)
            state.write_text(json.dumps(record), encoding='utf-8')
        installed_root = self.root / 'installed skill'
        if installed:
            installed_root.mkdir()
            (installed_root / '.cer-install.json').write_text('{}')
        data = dict(arguments=arguments, user_cli=user_cli, selection=str(state),
                    fail_set=fail_set, ignore_set=ignore_set,
                    installed_root=str(installed_root) if installed else None)
        harness = self.root / 'host-scenario.ps1'
        entry = str(ROOT / 'cer.ps1').replace("'", "''")
        harness.write_text(". '" + entry + "'\n" + r'''
$case = $env:CER_LAUNCH_TEST_DATA | ConvertFrom-Json
if ($case.installed_root) { $Root = $case.installed_root }
$script:UserCli = $case.user_cli
$script:SetCalls = 0
$script:ReadCalls = 0
$script:UnexpectedCalls = 0
function Get-CerUserCli { return $script:UserCli }
function Set-CerUserCli {
    param([AllowNull()][object]$Value)
    $script:SetCalls++
    if ($case.fail_set) { throw 'fixture registry write denied' }
    if (-not $case.ignore_set) { $script:UserCli = $Value }
}
function Get-CerHostSelectionPath { $script:ReadCalls++; return $case.selection }
function Get-AppxPackage { $script:UnexpectedCalls++; throw 'unexpected package discovery' }
function Get-Process { $script:UnexpectedCalls++; throw 'unexpected process inspection' }
function Start-Process { $script:UnexpectedCalls++; throw 'unexpected launch' }
$env:CODEX_CLI_PATH = 'inherited-process-value'
$errorText = $null
$reports = @()
try { $reports = @(Invoke-CerHost -Arguments @($case.arguments)) }
catch { $errorText = $_.Exception.Message }
[pscustomobject]@{reports=$reports;error=$errorText;user_cli=$script:UserCli;
    set_calls=$script:SetCalls;read_calls=$script:ReadCalls;unexpected_calls=$script:UnexpectedCalls;
    process_cli=$env:CODEX_CLI_PATH} | ConvertTo-Json -Depth 8 -Compress
''', encoding='utf-8')
        result = subprocess.run([PWSH, '-NoProfile', '-NonInteractive', '-File', str(harness)],
                                env=dict(self.env, CER_LAUNCH_TEST_DATA=json.dumps(data)),
                                capture_output=True, text=True, encoding='utf-8', timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        result = json.loads(result.stdout)
        result['record'] = json.loads(state.read_text()) if state.is_file() else None
        self.assertEqual(result['unexpected_calls'], 0)
        self.assertEqual(result['process_cli'], 'inherited-process-value')
        return result

    def test_custom_host_selection_and_launch_are_rejected_before_state_reads(self):
        record = self.selection_record()
        bundle = str(self.project / 'existing or missing bundle')
        desktop = str(self.project / 'ChatGPT.exe')
        for arguments in ([], [bundle], [bundle, desktop], [bundle, '--persist'],
                          [bundle, desktop, '--persist', '--dry-run'], ['--persist'],
                          ['--dry-run'], ['--restore', bundle], ['--restore', '--persist'],
                          ['--restore', '--restore'], ['--restore', '--dry-run', '--dry-run'],
                          ['--restore', '--unknown'], ['--RESTORE']):
            with self.subTest(arguments=arguments):
                result = self.host_scenario(arguments, record=record, user_cli='external-cli')
                self.assertIn('official Codex app', result['error'])
                self.assertEqual(result['read_calls'], 0)
                self.assertEqual(result['set_calls'], 0)
                self.assertEqual(result['record'], record)
                self.assertEqual(result['user_cli'], 'external-cli')
        result = self.invoke('host', bundle, desktop, '--dry-run')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('official Codex app', result.stderr)
        self.assertFalse((Path(self.env['CODEX_HOME']) / 'hosts/selection.json').exists())

    def test_host_restore_preserves_previous_value_and_interrupted_states(self):
        for previous in (None, r'C:\previous\codex.exe'):
            for state in ('selected', 'before_environment', 'after_environment', 'already_restored', 'null_transition'):
                with self.subTest(previous=previous, state=state):
                    record = self.selection_record(previous_cli=previous)
                    current = record['cli']
                    if state in ('before_environment', 'after_environment'):
                        record['transition_cli'] = r'C:\older host\codex.exe'
                        if state == 'before_environment':
                            current = record['transition_cli']
                    elif state == 'already_restored':
                        current = previous
                    elif state == 'null_transition':
                        record['transition_cli'] = None
                        current = None
                    result = self.host_scenario(['--restore'], record=record, user_cli=current)
                    self.assertIsNone(result['error'])
                    self.assertEqual(result['user_cli'], previous)
                    self.assertIsNone(result['record'])
                    self.assertEqual(result['set_calls'], int(current != previous))
                    self.assertEqual(json.loads(result['reports'][0])['status'], 'RESTORED')

    def test_host_restore_preview_preserves_environment_and_owned_record(self):
        for arguments in (['--restore', '--dry-run'], ['--dry-run', '--restore']):
            for current in (None, r'C:\legacy\codex.exe'):
                with self.subTest(arguments=arguments, current=current):
                    record = self.selection_record(cli=r'C:\legacy\codex.exe')
                    result = self.host_scenario(arguments, record=record, user_cli=current)
                    self.assertIsNone(result['error'])
                    self.assertEqual(result['set_calls'], 0)
                    self.assertEqual(result['user_cli'], current)
                    self.assertEqual(result['record'], record)
                    self.assertEqual(json.loads(result['reports'][0])['status'], 'RESTORE_PREVIEW')

    def test_host_restore_preserves_external_changes_including_null(self):
        for transition in (False, True):
            for current in (None, r'C:\custom\codex.exe'):
                for preview in (False, True):
                    with self.subTest(transition=transition, current=current, preview=preview):
                        record = self.selection_record(previous_cli=r'C:\previous\codex.exe')
                        if transition:
                            record['transition_cli'] = r'C:\older host\codex.exe'
                        arguments = ['--restore'] + (['--dry-run'] if preview else [])
                        result = self.host_scenario(arguments, record=record, user_cli=current)
                        self.assertIn('changed outside', result['error'])
                        self.assertEqual(result['user_cli'], current)
                        self.assertEqual(result['record'], record)
                        self.assertEqual(result['set_calls'], 0)

    def test_host_restore_rejects_unowned_or_invalid_records_without_mutation(self):
        records = [self.selection_record(**change) for change in (
            dict(owner='another-installer'), dict(owner='CER-native-host-selection'),
            dict(owner=['cer-native-host-selection']),
            dict(schema=2), dict(schema='1'), dict(schema=True), dict(schema=1.0),
            dict(cli='relative/codex.exe'), dict(cli=3), dict(previous_cli=3),
            dict(transition_cli=[]), dict(extra='unowned customization'))]
        missing_previous = self.selection_record()
        del missing_previous['previous_cli']
        records += [missing_previous, [], 'unowned', None]
        for record in records:
            with self.subTest(record=record):
                state = self.root / 'invalid-selection.json'
                state.write_text(json.dumps(record))
                before = state.read_bytes()
                result = self.host_scenario(['--restore'], selection_path=state, user_cli='external-cli')
                self.assertIsNotNone(result['error'])
                self.assertEqual(result['set_calls'], 0)
                self.assertEqual(state.read_bytes(), before)
                self.assertEqual(result['user_cli'], 'external-cli')

    def test_host_restore_missing_record_and_installed_skill_do_not_write(self):
        result = self.host_scenario(['--restore'])
        self.assertIn('No owned', result['error'])
        self.assertEqual(result['set_calls'], 0)
        record = self.selection_record()
        result = self.host_scenario(['--restore'], record=record, user_cli=record['cli'], installed=True)
        self.assertIn('source checkout', result['error'])
        self.assertEqual(result['read_calls'], 0)
        self.assertEqual(result['set_calls'], 0)
        self.assertEqual(result['record'], record)

    def test_host_restore_failed_write_or_verification_preserves_backup(self):
        record = self.selection_record()
        for failure in ('fail_set', 'ignore_set'):
            with self.subTest(failure=failure):
                result = self.host_scenario(['--restore'], record=record,
                                            user_cli=record['cli'], **{failure: True})
                self.assertIsNotNone(result['error'])
                self.assertEqual(result['set_calls'], 1)
                self.assertEqual(result['user_cli'], record['cli'])
                self.assertEqual(result['record'], record)

    def test_host_restore_rejects_directory_and_linked_selection_paths(self):
        directory = self.root / 'directory-selection'
        directory.mkdir()
        result = self.host_scenario(['--restore'], selection_path=directory)
        self.assertIn('must be a file', result['error'])
        self.assertEqual(result['set_calls'], 0)
        target = self.root / 'target'
        target.mkdir()
        record = self.selection_record()
        selection = target / 'selection.json'
        selection.write_text(json.dumps(record))
        junction = self.root / 'linked-hosts'
        command = "New-Item -ItemType Junction -Path '" + str(junction).replace("'", "''") + "' -Target '" + str(target).replace("'", "''") + "' | Out-Null"
        linked = subprocess.run([PWSH, '-NoProfile', '-NonInteractive', '-Command', command],
                                env=self.env, capture_output=True, text=True, timeout=30)
        self.assertEqual(linked.returncode, 0, linked.stderr)
        for state in (junction / 'selection.json', junction):
            with self.subTest(state=state):
                result = self.host_scenario(['--restore'], selection_path=state, user_cli=record['cli'])
                self.assertIn('must not be links', result['error'])
                self.assertEqual(result['set_calls'], 0)
                self.assertEqual(json.loads(selection.read_text()), record)

    def test_valid_override_and_clean_json_stdout(self):
        p = self.invoke('doctor', '--source-tree', str(ROOT), '--json')
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout)['policy'], 'PASS')
        self.assertIn('CER Python', p.stderr)

    def test_dry_run_preserves_project_and_forwards_spaces(self):
        p = self.invoke('install', '--scope', 'project', '--project-root', str(self.project), '--dry-run')
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(list(self.project.iterdir()), [])

    def test_read_forwards_paths_with_spaces_without_state_writes(self):
        source = self.project / "O'Brien source.txt"
        source.write_text('launcher reader fixture\n', encoding='utf-8')
        p = self.invoke('read', 'read', '--root', str(self.project), '--path', source.name)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn('launcher reader fixture', p.stdout)
        self.assertNotIn('CER Python', p.stderr)
        self.assertEqual(list(self.project.iterdir()), [source])
        self.assertFalse(Path(self.env['CODEX_HOME']).exists())

    def test_missing_explicit_override_does_not_fall_back(self):
        env = dict(self.env, CER_PYTHON=str(self.root / 'missing.exe'))
        p = self.invoke('install', '--scope', 'project', '--project-root', str(self.project), env=env)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn('CER_PYTHON', p.stderr)
        self.assertEqual(list(self.project.iterdir()), [])

    def test_old_explicit_override_does_not_fall_back(self):
        env = dict(self.env, CER_PYTHON=str(self.fake_old(self.root / 'old.cmd')))
        p = self.invoke('install', '--scope', 'project', '--project-root', str(self.project), env=env)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn('3.11+', p.stderr)
        self.assertEqual(list(self.project.iterdir()), [])

    def test_old_path_default_can_use_py_listed_runtime(self):
        fakebin = self.root / 'fakebin'; fakebin.mkdir()
        self.fake_old(fakebin / 'python.cmd')
        self.fake_old(fakebin / 'python3.cmd')
        # A version-selecting py invocation would fail; discovery must only list.
        (fakebin / 'py.cmd').write_text('@echo off\nif not "%~1"=="-0p" exit /b 9\necho  -V:3.12 * ' + sys.executable + '\nexit /b 0\n')
        env = dict(self.env, CER_PYTHON='', PATH=str(fakebin))
        p = self.invoke('guard', 'status', '--scope', 'project', '--project-root', str(self.project), '--json', env=env)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout)['registration'], 'ABSENT')
        self.assertEqual(list(self.project.iterdir()), [])

    def test_only_old_candidates_fail_without_writes(self):
        fakebin = self.root / 'fakebin'; fakebin.mkdir()
        self.fake_old(fakebin / 'python.cmd')
        env = dict(self.env, CER_PYTHON='', PATH=str(fakebin))
        p = self.invoke('install', '--scope', 'project', '--project-root', str(self.project), env=env)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn('3.11+', p.stderr)
        self.assertEqual(list(self.project.iterdir()), [])

    def test_script_failure_exit_code_is_preserved(self):
        p = self.invoke('install', '--scope', 'invalid')
        self.assertEqual(p.returncode, 2, p.stderr)

    def test_install_and_uninstall_wrappers(self):
        flags = ('--scope', 'project', '--project-root', str(self.project))
        for entry in ('install.ps1', 'uninstall.ps1'):
            p = self.invoke(*flags, '--dry-run', entry=entry)
            self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(list(self.project.iterdir()), [])

    def test_windows_powershell_51_probe_quoting(self):
        host = shutil.which('powershell.exe')
        if not host:
            self.skipTest('Windows PowerShell 5.1 unavailable')
        p = self.invoke('doctor', '--source-tree', str(ROOT), '--json', host=host)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout)['policy'], 'PASS')


if __name__ == '__main__':
    unittest.main()
