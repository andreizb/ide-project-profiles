#!/usr/bin/env python3
"""Build the branch-compatible plugin and an exact-SDK opening agent."""
from pathlib import Path
import argparse, hashlib, json, shutil, subprocess, zipfile, os, xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
BUILD = ROOT / 'build'
DIST = ROOT / 'dist'
DESCRIPTOR = ROOT / 'src/plugin/META-INF/plugin.xml'

def idea_sdk():
    home = os.environ.get('IDE_PROFILES_IDEA_HOME')
    if home:
        ide = Path(home).resolve()
        return ide, ide/'jbr/bin', ide/'product-info.json'
    ide = Path(os.environ.get('IDE_PROFILES_IDEA_APP', '/Applications/IntelliJ IDEA.app'))/'Contents'
    return ide, ide/'jbr/Contents/Home/bin', ide/'Resources/product-info.json'

def compile_java(java_bin, source, dest, cp=''):
    dest.mkdir(parents=True, exist_ok=True)
    cmd=[str(java_bin/'javac'), '--release', '21', '-encoding', 'UTF-8', '-d', str(dest)]
    if cp: cmd += ['-cp', cp]
    cmd += [str(p) for p in sorted(source.rglob('*.java'))]
    result=subprocess.run(cmd)
    if result.returncode: raise SystemExit(result.returncode)

def jar(path, directory, extra=None):
    path.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(directory.rglob('*')):
            if p.is_file(): z.write(p,p.relative_to(directory).as_posix())
        for name,data in (extra or {}).items(): z.writestr(name,data)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--probe-sdk', action='store_true',
                        help='Test source/agent on an SDK outside the published compatibility range')
    args = parser.parse_args()
    ide, java_bin, product_info = idea_sdk()
    info = json.loads(product_info.read_text())
    descriptor = ET.parse(DESCRIPTOR).getroot()
    version = descriptor.findtext('version')
    bounds = descriptor.find('idea-version')
    since = tuple(map(int, bounds.attrib['since-build'].split('.')))
    until_branch = int(bounds.attrib['until-build'].removesuffix('.*'))
    build = tuple(map(int, info['buildNumber'].split('.')))
    if not args.probe_sdk and not (since <= build and build[0] <= until_branch):
        parser.error(f"IDE build {info['buildNumber']} is outside {bounds.attrib['since-build']}–{bounds.attrib['until-build']}")

    if BUILD.exists(): shutil.rmtree(BUILD)
    BUILD.mkdir(); DIST.mkdir(exist_ok=True)
    compile_java(java_bin,ROOT/'src/bridge',BUILD/'bridge')
    jar(DIST/'profile-bridge.jar',BUILD/'bridge')
    asm=ide/'lib/intellij.libraries.asm.jar'
    compile_java(java_bin,ROOT/'src/agent',BUILD/'agent',f'{BUILD/"bridge"}:{asm}')
    with zipfile.ZipFile(asm) as z:
        for name in z.namelist():
            if name.endswith('.class'):
                target=BUILD/'agent'/name; target.parent.mkdir(parents=True,exist_ok=True); target.write_bytes(z.read(name))
    with zipfile.ZipFile(ide/'lib/intellij.platform.ide.impl.jar') as z:
        digest=hashlib.sha256(z.read('com/intellij/openapi/project/impl/ProjectManagerImpl.class')).hexdigest()
    jar(DIST/'profile-agent.jar',BUILD/'agent',{
        'META-INF/MANIFEST.MF':'Manifest-Version: 1.0\nPremain-Class: ro.andrei.ideprofiles.agent.ProfileAgent\n\n',
        'target.properties':f'build={info["buildNumber"]}\nsha256={digest}\n',
        'META-INF/LICENSE.asm.txt':(ROOT/'licenses/ASM.txt').read_bytes()})
    cp=':'.join([str(BUILD/'bridge')]+[str(p) for p in (ide/'lib').glob('*.jar')])
    compile_java(java_bin,ROOT/'src/plugin',BUILD/'plugin',cp)
    shutil.copytree(ROOT/'src/plugin/META-INF',BUILD/'plugin/META-INF')
    plugin_jar = DIST/'automatic-project-plugins/lib/automatic-project-plugins.jar'
    jar(plugin_jar,BUILD/'plugin')
    if not args.probe_sdk:
        with zipfile.ZipFile(DIST/f'automatic-project-plugins-{version}.zip','w',zipfile.ZIP_DEFLATED) as z:
            z.write(plugin_jar,plugin_jar.relative_to(DIST))
    print('Built agent, bridge, and plugin for IntelliJ '+info['version']+' ('+info['buildNumber']+')')

if __name__=='__main__': main()
