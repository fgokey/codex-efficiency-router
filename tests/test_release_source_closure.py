"""Distribution regression: private host history is not an official-host payload."""
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from release_package import source_payload, validate_release


class SourceClosureTests(unittest.TestCase):
    def test_staged_release_checks_its_own_guard_matcher(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            for name in ('VERSION', 'plugin.json', 'CHANGELOG.md', 'hooks/astra_write_guard.py',
                         'hooks/readonly_reader.py', 'hooks/hooks.json', 'policy/routing-policy.json'):
                destination = root/name
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT/name, destination)
            shutil.copytree(ROOT/'skills/codex-efficiency-router', root/'skills/codex-efficiency-router')
            self.assertEqual(validate_release(root), [])
            guard = root/'hooks/astra_write_guard.py'
            guard.write_text(guard.read_text(encoding='utf-8') +
                             "\nDISPATCH_MATCHER = '^unexpected_other_tool$'\n", encoding='utf-8')
            self.assertTrue(any('plugin hook' in error for error in validate_release(root)))

    def fixture(self, root):
        for name in ('VERSION', 'LICENSE', 'README.md', 'README.zh-CN.md', 'CHANGELOG.md',
                     'AGENTS.md', 'CONTRIBUTING.md', 'SECURITY.md', 'SUPPORT.md',
                     'CODE_OF_CONDUCT.md', '.editorconfig', '.gitattributes', '.gitignore',
                     'plugin.json', 'install.sh', 'install.ps1', 'uninstall.sh',
                     'uninstall.ps1', 'cer.ps1'):
            (root / name).write_bytes(b'fixture\n')
        (root / 'host').mkdir()
        (root / 'docs').mkdir()
        (root / 'docs/INSTALL.md').write_text(
            '[host patch](../host/required-agent-admission.patch)\n', encoding='utf-8')
        patch = root / 'host/required-agent-admission.patch'
        patch.write_bytes(b'diff --git a/example b/example\n')
        return patch

    def test_historical_host_patch_is_not_packaged(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            patch = self.fixture(root)
            payload = source_payload(root)
            self.assertNotIn('host/required-agent-admission.patch', payload)
            self.assertTrue(patch.is_file())

    def test_host_checkout_and_private_files_are_not_swept_into_package(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            self.fixture(root)
            for name in ('auth.json', 'unreviewed.patch', 'codex.exe', 'private.md'):
                (root / 'host' / name).write_bytes(b'not for distribution')
            payload = source_payload(root)
            self.assertEqual([n for n in payload if n.startswith('host/')], [])

    def test_missing_historical_patch_does_not_block_official_package(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            self.fixture(root).unlink()
            self.assertNotIn('host/required-agent-admission.patch', source_payload(root))

    def test_no_patch_requirement_without_documented_dependency(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            self.fixture(root).unlink()
            (root / 'docs/INSTALL.md').write_text('Native installation.\n', encoding='utf-8')
            self.assertNotIn('host/required-agent-admission.patch', source_payload(root))

    def test_historical_host_symlink_is_not_followed(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            patch = self.fixture(root)
            original = patch.read_bytes()
            patch.unlink()
            target = root / 'outside.patch'
            target.write_bytes(original)
            try:
                patch.symlink_to(target)
            except (OSError, NotImplementedError):
                self.skipTest('symlink unavailable without platform privilege')
            self.assertNotIn('host/required-agent-admission.patch', source_payload(root))


if __name__ == '__main__':
    unittest.main()
