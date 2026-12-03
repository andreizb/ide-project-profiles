"""Exercise the installed extension in disposable Grok Build desktop workspaces on macOS."""
import json
import os
from pathlib import Path
import plistlib
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parent
EXTENSION_ID = 'andrei-local.automatic-project-extensions'
LANGUAGES = {'java': '.java', 'latex': '.tex', 'sql': '.sql'}
FIXTURES = {'java': '.java', 'latex': '.tex', 'python': '.py'}


def prepare(base, installed, version, report_only):
    extensions = base / 'extensions'
    extensions.mkdir()
    shutil.copytree(installed, extensions / f'{EXTENSION_ID}-{version}')
    probe = extensions / 'local-check.profile-verification-1.0.0'
    shutil.copytree(ROOT / 'probe', probe)
    (probe / 'context.json').write_text(json.dumps({'base': str(base), 'reportOnly': report_only}))
    (base / 'results').mkdir()
    for language, suffix in LANGUAGES.items():
        directory = extensions / f'verification.{language}-1.0.0'
        directory.mkdir()
        (directory / 'index.js').write_text('exports.activate=()=>{};')
        manifest = {
            'name': language, 'publisher': 'verification', 'version': '1.0.0',
            'engines': {'vscode': '^1.90.0'}, 'main': 'index.js',
            'activationEvents': [f'onLanguage:{language}'],
            'contributes': {'languages': [{'id': language, 'extensions': [suffix]}]},
        }
        (directory / 'package.json').write_text(json.dumps(manifest))
    for name, suffix in FIXTURES.items():
        project = base / 'fixtures' / name
        project.mkdir(parents=True)
        (project / f'example{suffix}').write_text('# local verification fixture\n')
    settings = base / 'data/User/settings.json'
    settings.parent.mkdir(parents=True)
    settings.write_text(json.dumps({
        'telemetry.telemetryLevel': 'off', 'update.mode': 'none',
        'extensions.autoUpdate': False, 'extensions.autoCheckUpdates': False,
    }))


def isolated_environment(base, app_resources):
    home = base / 'home'
    home.mkdir()
    temp = base / 'tmp'
    temp.mkdir()
    env = {k: os.environ[k] for k in ('PATH', 'LANG', 'LC_ALL') if k in os.environ}
    env.update(HOME=str(home), CFFIXED_USER_HOME=str(home), TMPDIR=str(temp))
    # Older bundles can start a local service. Keep its state and listener private.
    if (app_resources / 'cursor-byok/bootstrap.mjs').is_file():
        with socket.socket() as listener:
            listener.bind(('127.0.0.1', 0))
            address = f'127.0.0.1:{listener.getsockname()[1]}'
        database = home / 'verification.db'
        database.touch(mode=0o600)
        env.update(CURSOR_BYOK_PRIVATE_HOME=str(home), CURSOR_LISTEN_ADDR=address,
                   CURSOR_CONTROL_URL=f'http://{address}', CURSOR_DATABASE_URL=f'sqlite://{database}')
    return env


def disabled_ids(storage):
    database = storage / 'state.vscdb'
    # Inspect only the temporary host's native state, independently of the extension.
    connection = sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)
    try:
        row = connection.execute('SELECT value FROM ItemTable WHERE key = ?',
                                 ('extensionsIdentifiers/disabled',)).fetchone()
        return {entry['id'] for entry in json.loads(row[0])} if row else set()
    finally:
        connection.close()


def await_workspace(base, name, version, main, report_only):
    fixtures = {f'verification.{language}' for language in LANGUAGES}
    expected = {f'verification.{name}'} & fixtures
    project = base / 'fixtures' / name
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        if main.poll() is not None:
            raise RuntimeError(f'Isolated desktop process exited with status {main.returncode}')
        try:
            report = json.loads((base / 'results' / f'{name}.json').read_text())
            storage = Path(report['workspaceStorage']).resolve().parent
            if storage.parent != base / 'data/User/workspaceStorage':
                raise RuntimeError('Probe reported storage outside its disposable workspace')
            history = json.loads((storage / EXTENSION_ID / 'state.json').read_text())['workspaces']
            decision = history[project.as_uri()]
            planned = {entry['id'] for entry in decision['lastPlan']['extensions']}
            enabled = set(report['enabled'])
            if (len(history) == 1 and report['active'] and report['version'] == version
                    and planned & fixtures == expected
                    and enabled == (fixtures if report_only else expected)):
                if report_only and not report['reportOpened']:
                    (base / 'results' / f'{name}.open-report').touch()
                else:
                    os.kill(report['pid'], 0)
                    return report['pid'], storage, set() if report_only else fixtures - expected
        except (OSError, ValueError, KeyError, TypeError):
            pass
        time.sleep(1)
    problem = base / 'probe-error.txt'
    detail = problem.read_text()[:300] if problem.exists() else 'workspace state did not converge'
    raise RuntimeError(f'Isolated Grok Build host check failed for {name}: {detail}')


def verify_host(installed, cli):
    version = json.loads((installed / 'package.json').read_text())['version']
    product = json.loads((cli.parents[1] / 'product.json').read_text())
    engine = tuple(int(v) for v in product.get('vscodeVersion', '0.0').split('.')[:2])
    report_only = product['nameShort'] in ('Cursor', 'Grok Build') and engine >= (1, 147)
    contents = cli.parents[3]
    with (contents / 'Info.plist').open('rb') as stream:
        executable = contents / 'MacOS' / plistlib.load(stream)['CFBundleExecutable']
    with tempfile.TemporaryDirectory(prefix='ipp-host-', dir='/private/tmp') as folder:
        base = Path(folder).resolve()
        prepare(base, installed, version, report_only)
        env = isolated_environment(base, cli.parents[1])
        args = ['--classic', '--new-window', '--user-data-dir', base / 'data',
                '--extensions-dir', base / 'extensions', '--skip-welcome', '--skip-release-notes',
                '--disable-updates', '--disable-crash-reporter', '--use-inmemory-secretstorage',
                '--proxy-server=http://offline.invalid:9']
        # Keep a handle to this particular instance, including on error or interruption.
        # Subsequent CLI opens use the same private data directory.
        main = subprocess.Popen([executable, *args, base / 'fixtures/java'], cwd=base, env=env,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            hosts = []
            for name in FIXTURES:
                if name != 'java':
                    subprocess.run([cli, *args, base / 'fixtures' / name], env=env, cwd=base,
                                   stdout=subprocess.DEVNULL, check=True, timeout=30)
                hosts.append(await_workspace(base, name, version, main, report_only))
            if len({pid for pid, _, _ in hosts}) != 3 or len({path for _, path, _ in hosts}) != 3:
                raise RuntimeError('Expected three concurrent extension hosts with separate workspace state')
            for pid, _, _ in hosts:
                os.kill(pid, 0)
        finally:
            if main.poll() is None:
                main.terminate()
                try:
                    main.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    main.kill()
                    main.wait()
        for _, storage, expected_disabled in hosts:
            if disabled_ids(storage) != expected_disabled:
                raise RuntimeError('Unexpected native workspace disable list')
        if disabled_ids(base / 'data/User/globalStorage'):
            raise RuntimeError('Unexpected change to native global disable list')
        print(f'PASS: Grok Build activated {EXTENSION_ID}@{version} in three concurrent workspaces')
        if report_only:
            print('PASS: Java/LaTeX/Python recommendations verified in report-only mode; '
                  'all fixture extensions stayed enabled and all native disable lists stayed empty')
        else:
            print('PASS: workspace-specific enablement verified in Java/LaTeX/Python; global list stayed empty')


if __name__ == '__main__':
    verify_host(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).absolute())
