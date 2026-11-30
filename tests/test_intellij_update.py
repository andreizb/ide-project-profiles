"""Exercise the macOS installer against a disposable installation and real IDEA JARs."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from build import idea_sdk
import manage


def main():
    sdk, jdk_bin, metadata = idea_sdk()
    info = json.loads(metadata.read_text())
    with tempfile.TemporaryDirectory(prefix='intellij-update-') as folder:
        home = Path(folder)
        idea = home / 'IntelliJ IDEA.app/Contents'
        (idea / 'Resources').mkdir(parents=True)
        (idea / 'Resources/product-info.json').write_text(json.dumps(info))
        (idea / 'jbr/Contents').mkdir(parents=True)
        (idea / 'jbr/Contents/Home').symlink_to(jdk_bin.parent)
        (idea / 'lib').symlink_to(sdk / 'lib')
        config = home / 'Library/Application Support/JetBrains' / info['dataDirectoryName']
        support = home / 'Library/Application Support/IDE Project Profiles'
        agent = home / 'Library/LaunchAgents/intellij-project-profiles'
        vm = config / 'idea.vmoptions'
        flag = f'-javaagent:{agent}/profile-agent.jar'
        target = config / 'plugins/automatic-project-plugins' / manage.PLUGIN_JAR
        target.parent.mkdir(parents=True)
        source_jar = ROOT / 'dist/automatic-project-plugins' / manage.PLUGIN_JAR
        with zipfile.ZipFile(source_jar) as current, zipfile.ZipFile(target, 'w') as old:
            for entry in current.namelist():
                data = current.read(entry)
                if entry == 'META-INF/plugin.xml':
                    descriptor = ET.fromstring(data)
                    descriptor.find('version').text = '0.2.0'
                    descriptor.find('idea-version').set('until-build', '263.7307.200')
                    data = ET.tostring(descriptor)
                old.writestr(entry, data)
        settings = config / 'options/example.xml'
        settings.parent.mkdir()
        settings.write_text('<synthetic-setting/>')
        overrides = config.with_name('AutomaticProjectPlugins') / '262.10968/example/manual-overrides.json'
        overrides.parent.mkdir(parents=True)
        overrides.write_text('{"enabled":["fixture.keep"],"disabled":[]}')
        vm.write_text(f'-Xmx2048m\n-Dfixture.keep=true\n{flag}\n')
        agent.mkdir(parents=True)
        for name in ('profile-agent.jar', 'profile-bridge.jar'):
            shutil.copy2(ROOT / 'dist' / name, agent / name)
        support.mkdir(parents=True)
        (support / 'installation.json').write_text('{"version":"0.2.0"}')
        preserved = {path: path.read_bytes() for path in (settings, overrides, vm)}
        run = manage.run

        def run_prebuilt(args, **kwargs):
            if args[1] not in (ROOT / 'build.py', ROOT / 'run_tests.py'):
                return run(args, **kwargs)

        with patch.multiple(manage, HOME=home, SUPPORT=support, AGENTS=agent, IDE=idea,
                            CURSOR=home / 'missing-cursor', run=run_prebuilt), \
             patch.object(sys, 'platform', 'darwin'), \
             patch.dict(os.environ, {'IDEA_VM_OPTIONS': str(vm)}):
            manage.install()
            receipt = manage.verify()
            assert receipt['version'] == manage.plugin_descriptor(source_jar).findtext('version')
            assert receipt['intellij']['version'] == receipt['version']
            assert receipt['intellij']['id'] == manage.PLUGIN_ID
            assert target.read_bytes() == source_jar.read_bytes()
            backup = Path(receipt['backup'])
            assert manage.plugin_descriptor(backup / 'automatic-project-plugins' / manage.PLUGIN_JAR).findtext('version') == '0.2.0'
            assert json.loads((backup / 'installation.json').read_text())['version'] == '0.2.0'
            for path, original in preserved.items():
                assert path.read_bytes() == original
            assert vm.read_text().splitlines().count(flag) == 1
        print('PASS: installer upgrade retains plugin identity, profile and IDE settings, VM options and backup')


if __name__ == '__main__':
    main()
