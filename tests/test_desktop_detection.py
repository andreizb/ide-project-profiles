"""Check desktop bundle selection and the vendor's extension registry on any host."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import manage


class DesktopDetection(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.apps = Path(temp.name)
        overrides = patch.dict(os.environ, IDE_PROFILES_GROK_BUILD_APP='', IDE_PROFILES_CURSOR_APP='')
        overrides.start()
        self.addCleanup(overrides.stop)

    def bundle(self, name, *commands):
        resources = self.apps / name / 'Contents/Resources/app'
        (resources / 'bin').mkdir(parents=True)
        (resources / 'product.json').write_text(json.dumps({'dataFolderName': '.cursor'}))
        for command in commands:
            cli = resources / 'bin' / command
            cli.touch(mode=0o755)
        return resources / 'bin'

    def test_current_bundle_prefers_desktop_cli_and_keeps_registry(self):
        self.bundle('Cursor.app', 'cursor')
        commands = self.bundle('Grok Build.app', 'cursor', 'grok-build')
        cli = manage.desktop_cli(self.apps)
        self.assertEqual(cli, commands / 'grok-build')
        self.assertEqual(manage.desktop_registry(cli), manage.HOME / '.cursor/extensions/extensions.json')

    def test_legacy_and_explicit_overrides(self):
        legacy = self.bundle('Cursor.app', 'cursor')
        self.assertEqual(manage.desktop_cli(self.apps), legacy / 'cursor')
        current = self.bundle('Grok Build.app', 'cursor')
        self.assertEqual(manage.desktop_cli(self.apps), current / 'cursor')
        with patch.dict(os.environ, IDE_PROFILES_CURSOR_APP=str(self.apps / 'Cursor.app')):
            self.assertEqual(manage.desktop_cli(self.apps), legacy / 'cursor')
            with patch.dict(os.environ, IDE_PROFILES_GROK_BUILD_APP=str(self.apps / 'Grok Build.app')):
                self.assertEqual(manage.desktop_cli(self.apps), current / 'cursor')

    def test_earlier_receipt_uses_existing_cursor_registry(self):
        home = self.apps
        support = home / 'support'
        support.mkdir()
        extension_id = 'andrei-local.automatic-project-extensions'
        registry = home / '.cursor/extensions/extensions.json'
        installed = registry.parent / (extension_id + '-0.2.0')
        (installed / 'dist').mkdir(parents=True)
        (installed / 'package.json').write_text('{"version": "0.2.0"}')
        bundle = installed / 'dist/extension.js'
        bundle.write_text('// fixture')
        registry.write_text(json.dumps([{'identifier': {'id': extension_id},
                                         'location': {'path': str(installed)}, 'version': '0.2.0'}]))
        receipt = {'cursor': {'id': extension_id, 'version': '0.2.0', 'bundleSha256': manage.digest(bundle)}}
        (support / 'installation.json').write_text(json.dumps(receipt))
        with patch.multiple(manage, HOME=home, SUPPORT=support):
            self.assertEqual(manage.verify(), receipt)

    def test_absent_and_broken_bundles(self):
        self.assertIsNone(manage.desktop_cli(self.apps))
        self.bundle('Grok Build.app')
        with self.assertRaisesRegex(RuntimeError, 'No Grok Build desktop CLI'):
            manage.desktop_cli(self.apps)


if __name__ == '__main__':
    unittest.main()
