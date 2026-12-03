# Maintenance

GitHub is the authoritative source. Work in a temporary clone, keep credentials in normal gh/OS credential storage, push reviewed source and lockfile changes, and remove the clone after verifying the remote commit. Never commit runtime receipts, user project names/paths, extension inventories, VM-options contents or diagnostics.

## IntelliJ upgrade

`src/plugin/META-INF/plugin.xml` supplies the companion version and compatible build range. Build the release ZIP with the SDK at `since-build` and verify that same archive on the releases it supports. The local installer compiles against the installed IDEA SDK and uses its bundled JDK. `build.py` also packages the bridge and ASM agent and records the target class fingerprint for that SDK. `AgentVerification` loads the real class with full JVM verification and exercises the injected early return. The agent leaves unknown class bytes untouched. Check the normal Home, Open and Recent Projects behavior after platform upgrades. Keep disabled descriptors in the catalog so switching stacks includes both enabled and disabled plugins.

The IntelliJ CI job uses the JetBrains release feed and pinned Plugin Verifier. It builds the distribution at `since-build`, tests and verifies on the current stable IDEA, and checks the newest EAP or RC when it advances beyond stable. EAP results are advisory and changes to the compatibility range require review. For a local replay on Linux, run `python3 tests/check_intellij.py baseline <output>` and repeat with `stable` and `eap`, reusing the output directory. Add `--idea /path/to/idea` to reuse an extracted SDK. The verifier reports the use of internal APIs. The GitHub check permits the existing display name and treats the bootstrap bridge as external because the JVM agent supplies it. The agent and installer tests exercise that bridge directly.

For Marketplace preparation, review the current naming and approval rules and how users would get the separately installed agent. Keep `ro.andrei.ideprofiles` and increase the descriptor version for every published update. Keep the existing profile storage path and installation directory to preserve user state. Use the versioned baseline ZIP from CI for distribution.

Do not treat IntelliJ Home as a user project. Do not toggle process-global plugins inside a process containing another user project. Preserve the normal trust prompt. Never copy someone else's credentials into fixtures. Defer paid-feature UI checks if licensing is not active; the source and installed-agent checks require no paid account.

## Grok Build desktop extension

`cursor/UPSTREAM.json` pins the original MIT source. The fork is editable TypeScript, not patches against a generated bundle. `package-lock.json` locks runtime and build tools with npm integrity hashes. Run `npm ci --ignore-scripts`, typecheck, build and tests. Package the runtime with `pack.py`; generated bundles/VSIX stay out of Git. Keep `andrei-local.automatic-project-extensions` stable to preserve existing configuration/history. The name is an upgrade identifier, not a credential.

The current macOS bundle ships `bin/grok-build`, an executable named `Cursor` and a `.cursor` data directory. The installer also accepts `IDE_PROFILES_GROK_BUILD_APP` for a nonstandard bundle location and retains `IDE_PROFILES_CURSOR_APP` for existing scripts. Keep the `cursor` receipt key for earlier installations.

Grok Build 3.32.25 reports `Cursor` through its extension API. Its VS Code 1.147.0 host did not retain workspace enablement writes. On this API generation and later the extension detects and reports recommendations without changing enablement. Revalidate native workspace support before enabling writes on newer builds.

On older compatible builds the internal workspace channel must have `_shared === false`. Never write the global disabled list. Verify writes and restore on mismatch. `verify_host.py` clones only the installed component into disposable native Grok Build hosts with synthetic language extensions; it checks three concurrent workspaces and removes its own test processes/files.

## Installer and publication

`install.sh` pins the downloaded archive to the API-resolved commit and rejects traversal, symlinks and special archive entries. Cleanup owns only the unique mktemp directory. `manage.py` validates/tests all build outputs before replacement, preserves other VM options and unrelated extension registrations, backs up the previous installation, and writes the source commit in its local receipt. A failure after replacement is explicit; backups are the recovery path. Do not describe this installer as an atomic multi-application transaction.

For release acceptance: audit the Git index/history for private data and generated files; push to the canonical GitHub repository; verify the intended public or authenticated README path from an unrelated directory; check the receipt's sourceCommit matches the published SHA and that no install temporary directory remains; run the installed verify helper after removing the download tree. Retain only installed runtime/configuration/backups on the Mac. Never remove the last source checkout until a fresh commit-pinned GitHub archive matches its tree.
