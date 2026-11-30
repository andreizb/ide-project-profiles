"""Check the baseline ZIP and the source installer against JetBrains IDEA builds."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from urllib.request import urlopen
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from manage import PLUGIN_ID, PLUGIN_JAR, plugin_supports

FEED = 'https://data.services.jetbrains.com/products/releases?code=IIU&type=release,eap'
VERIFIER_VERSION = '1.411'
VERIFIER_SHA256 = 'd6cc1c1f17761bb5efff187f98b63fb792c7ef2a2fb9202bb5dbea05ebc02bfa'
PLUGIN_ENTRY = f'automatic-project-plugins/{PLUGIN_JAR.as_posix()}'
DESCRIPTOR_ENTRY = 'META-INF/plugin.xml'


def build_number(release):
    return tuple(map(int, release['build'].split('.')))


def select_release(channel, baseline):
    with urlopen(FEED, timeout=60) as response:
        releases = json.load(response)['IIU']
    stable = max((r for r in releases if r['type'] == 'release'), key=build_number)
    if channel == 'stable':
        return stable
    if channel == 'baseline':
        return next(r for r in releases if r['type'] == 'release' and r['build'] == baseline)
    return max((r for r in releases if r['type'] == 'eap' and build_number(r) > build_number(stable)),
               key=build_number, default=None)


def download(url, checksum, destination):
    subprocess.run(['curl', '--fail', '--location', '--silent', '--show-error',
                    '--retry', '3', '--proto', '=https', '--proto-redir', '=https',
                    '--output', str(destination), url], check=True)
    digest = hashlib.sha256()
    with destination.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    if digest.hexdigest() != checksum:
        raise RuntimeError(f'Unexpected SHA-256 for {destination.name}')


def download_idea(release, work):
    target = release['downloads']['linux']
    with urlopen(target['checksumLink'], timeout=60) as response:
        checksum = response.read().decode().split()[0]
    archive = work / 'idea.tar.gz'
    download(target['link'], checksum, archive)
    ide = work / 'idea'
    ide.mkdir()
    subprocess.run(['tar', '-xzf', archive, '-C', ide, '--strip-components=1'], check=True)
    archive.unlink()
    return ide


def run_verifier(ide, archive, verifier, reports, expected_build):
    reports.parent.mkdir(parents=True, exist_ok=True)
    log = reports.with_suffix('.log')
    # The agent supplies the bootstrap bridge. The GitHub distribution also
    # keeps its existing name, which the Marketplace naming rule flags.
    with log.open('w') as output:
        result = subprocess.run([
            ide / 'jbr/bin/java', '-Xmx3g', '-XX:ActiveProcessorCount=4',
            f'-Dplugin.verifier.home.dir={verifier.parent / "home"}',
            '-jar', verifier, 'check-plugin', '-offline',
            '-mute', 'TemplateWordInPluginName', '-external-prefixes', 'ro.andrei.ideprofiles.bridge',
            '-verification-reports-dir', reports, archive, ide,
        ], stdout=output, stderr=subprocess.STDOUT)
    verdicts = list((reports / f'IU-{expected_build}' / 'plugins' / PLUGIN_ID).rglob('verification-verdict.txt'))
    for path in verdicts:
        print(f'{expected_build}: {path.read_text().strip()}')
    # The CLI can return zero for invalid ZIPs and binary compatibility errors.
    failures = {'compatibility-problems.txt', 'invalid-plugin.txt', 'missing-dependencies.txt'}
    failed = any(path.name in failures and path.stat().st_size for path in reports.rglob('*.txt'))
    if result.returncode or len(verdicts) != 1 or failed:
        print('\n'.join(log.read_text().splitlines()[-30:]), file=sys.stderr)
        return False
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('channel', choices=('baseline', 'stable', 'eap'))
    parser.add_argument('output', type=Path, help='Directory shared by the three checks')
    parser.add_argument('--idea', type=Path, help='Use an existing Linux IDEA SDK for this check')
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    source_descriptor = (ROOT / 'src/plugin/META-INF/plugin.xml').read_bytes()
    descriptor = ET.fromstring(source_descriptor)
    baseline = descriptor.find('idea-version').attrib['since-build']
    archive = output / f'automatic-project-plugins-{descriptor.findtext("version")}.zip'
    verifier = output / f'verifier-cli-{VERIFIER_VERSION}-all.jar'
    if not verifier.exists():
        download(f'https://github.com/JetBrains/intellij-plugin-verifier/releases/download/'
                 f'{VERIFIER_VERSION}/{verifier.name}', VERIFIER_SHA256, verifier)

    with tempfile.TemporaryDirectory(dir=output) as folder:
        release = None if args.idea else select_release(args.channel, baseline)
        if not args.idea and release is None:
            print('No IntelliJ IDEA EAP/RC build newer than the latest stable release.')
            return 0
        ide = args.idea.resolve() if args.idea else download_idea(release, Path(folder))
        info = json.loads((ide / 'product-info.json').read_text())
        build = info['buildNumber']
        if info['productCode'] != 'IU' or (release and build != release['build']):
            raise RuntimeError('The IDEA SDK does not match the requested JetBrains release.')
        if args.channel == 'baseline' and build != baseline:
            raise RuntimeError(f'Build the distribution using its minimum supported SDK ({baseline}).')
        print(f'Checking {args.channel}: {info["version"]} IU-{build}', flush=True)
        supported = plugin_supports(descriptor, build)
        env = dict(os.environ, IDE_PROFILES_IDEA_HOME=str(ide), TMPDIR=folder)
        command = [sys.executable, 'build.py']
        if args.channel == 'eap' or not supported:
            command.append('--probe-sdk')
        compiled = subprocess.run(command, cwd=ROOT, env=env).returncode == 0
        behavior = compiled and subprocess.run([sys.executable, 'run_tests.py'],
                                              cwd=ROOT, env=env).returncode == 0
        if behavior and supported and args.channel != 'eap':
            behavior = subprocess.run([sys.executable, 'tests/test_intellij_update.py'],
                                      cwd=ROOT, env=env).returncode == 0
        if args.channel == 'baseline' and compiled:
            shutil.copyfile(ROOT / 'dist' / archive.name, archive)
        if not archive.is_file():
            raise RuntimeError('Build and check the baseline ZIP first.')
        with zipfile.ZipFile(archive) as bundle, zipfile.ZipFile(io.BytesIO(bundle.read(PLUGIN_ENTRY))) as jar:
            if jar.read(DESCRIPTOR_ENTRY) != source_descriptor or descriptor.findtext('id') != PLUGIN_ID:
                raise RuntimeError('Unexpected descriptor in the distributable ZIP.')

        # Use the same baseline ZIP for stable and nightly checks, even when
        # checking binary compatibility on a build outside its descriptor.
        verified = run_verifier(ide, archive, verifier, output / 'reports' / args.channel, build)
        if not supported:
            print(f'IU-{build} is outside the ZIP range. This run does not expand support.')
        return 0 if behavior and verified and (supported or args.channel == 'eap') else 1


if __name__ == '__main__':
    raise SystemExit(main())
