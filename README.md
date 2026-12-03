# IDE Project Profiles

IntelliJ IDEA automatically selects plugins for each project. Grok Build desktop (formerly Cursor) detects the project stack and recommends extensions for each workspace. Grok Build 3.32.25 runs in **report-only mode**.

## Install or update on macOS

Quit IntelliJ completely first. Keep IntelliJ IDEA and/or Grok Build installed in `/Applications`. The installer looks for `Grok Build.app` first and supports the older `Cursor.app` bundle. Install Python 3.9+ and Node.js 22+ with npm; IntelliJ supplies its own JDK and SDK. For a public repository, no GitHub account is required. Download and review the bootstrap, then run it:

```sh
curl -fL https://raw.githubusercontent.com/andreizb/ide-project-profiles/main/install.sh -o ide-project-profiles-install.sh
bash ide-project-profiles-install.sh
```

The installer resolves an exact GitHub commit, downloads it to a unique short-path temporary directory under `/private/tmp`, builds from source, runs the checks, installs the available components, and verifies the installed IntelliJ agent and Grok Build extension hosts. Its exit trap removes the downloaded source, npm cache, dependencies, generated test data and build output on success or failure. No checkout is retained or needed at runtime. It does not install IDEs, buy or activate licenses, or change account credentials.

Only this project's plugins are installed. Other language plugins/extensions remain managed through their native marketplaces. Existing configuration, Java VM flags, extension identities and workspace choices are preserved. A new IntelliJ JVM or Grok Build window/reload applies an update. Installation fails before replacing runtime files if source build or tests fail. Backups and a persistent installation receipt are retained locally; a failure after replacement is reported with those backups available for recovery.

To verify the installed components later, without a checkout:

```sh
python3 "$HOME/Library/Application Support/IDE Project Profiles/manage.py" verify
```

For private access, install GitHub CLI and run `gh auth login`. Download the same bootstrap with:

```sh
gh api -H 'Accept: application/vnd.github.raw+json' repos/andreizb/ide-project-profiles/contents/install.sh > ide-project-profiles-install.sh
bash ide-project-profiles-install.sh
```

The bootstrap tries the public GitHub API first and can fall back to `gh` for private access or an anonymous rate limit. Credentials stay in gh/OS credential storage. To pin a maintenance commit, download the bootstrap at the same full commit SHA (replace `main` in the raw URL or add `?ref=SHA` to the contents API path), then run `IDE_PROFILES_REF=SHA bash ide-project-profiles-install.sh`. Delete the downloaded bootstrap when you are done.

## Behavior

**IntelliJ:** a fingerprint-checked Java agent intercepts project opening. A companion plugin detects source/manifests/imported metadata, retains required dependencies and manual choices, and prepares independent configuration, system, downloaded-plugin and log directories for each canonical project path. Multiple projects use separate processes. Opening the same project reuses its process. The IDE-owned 2026.3 Home project bypasses user-project routing. The empty welcome process leaves the Dock before launching the project process and recovers if startup fails.

Git projects use tracked and unignored files. Other projects use a bounded file count with no arbitrary package-depth limit. Unclassified plugins remain enabled. Empty/incomplete detection retains plugins and warns. Backup and Sync is disabled only in managed configurations to prevent project states merging.

The optional `macOS Priority` keymap is enabled by this installer. It derives from JetBrains' macOS System Shortcuts keymap and removes competing IDE bindings reported by macOS. Native Command-M is preserved. This does not edit macOS shortcut settings or fix unrelated JetBrains Runtime native window-tiling issues.

**Grok Build desktop.** Open a local folder in a classic editor window and click the status item to open **Extension Report**. On 3.32.25 (VS Code API 1.147.0), use **Extensions → ⚙ → Enable (Workspace)** or **Disable (Workspace)** to apply a recommendation. The extension keeps its identifier, rules and workspace history. Existing workspace choices remain in effect.

Earlier compatible hosts can apply the selection automatically, verify the workspace write and reload the window. Built-ins, application-scoped extensions and remote access remain available. Incomplete scans retain extensions conservatively.

## Local installed data

- Agent/bridge: `~/Library/LaunchAgents/intellij-project-profiles/`.
- Companion: the current IntelliJ configuration's `plugins/automatic-project-plugins/`.
- Agent flag: the effective custom IntelliJ `idea.vmoptions`, ordinarily inside that same configuration directory. Existing overrides are respected if valid.
- Independent IntelliJ profiles: `~/Library/Application Support/JetBrains/AutomaticProjectPlugins/`. The legacy `262.10968` namespace stays stable for settings continuity; it is not the currently installed IDE build.
- Grok Build extension: the registry and runtime directory declared by the desktop bundle, currently `~/.cursor/extensions/`. Decision history stays in each Grok Build workspace's own storage.
- Installer receipt, verification result, maintenance helper and rollback files: `~/Library/Application Support/IDE Project Profiles/`.

All account credentials remain with the native applications/Keychain. None are needed in this repository. Local receipts, project inventories, logs, configurations, caches and historical repair evidence are deliberately excluded.

## Build and maintain

```sh
python3 build.py
python3 run_tests.py
cd cursor
npm ci --ignore-scripts
npm run typecheck
npm run build
npm test
python3 pack.py
```

There are eight Java suites covering the exact IDE opening bytecode, unsupported fingerprint and missing-bridge recovery, plugin selection/dependencies, snapshot independence and migration, Dock failure/retry behavior, and the 2026.3 Home exception. Grok Build tests cover language/dependency selection, independent state, manual choices, workspace scope and rollback. The installer additionally runs the **installed** agent against the real SDK class and the installed Grok Build bundle in isolated Java/LaTeX/Python native hosts. The desktop check opens three synthetic projects with a temporary home, user-data directory and extension registry. It observes startup activation and checks the enabled extensions in each workspace.

### IntelliJ compatibility and ZIP updates

Automatic Project Plugins 0.2.1 (`ro.andrei.ideprofiles`) targets IntelliJ IDEA 2026.3 starting at build `263.7307.200`, through patches of branch `263`. The distributable is built against the minimum supported SDK. The agent activates only if the installed `ProjectManagerImpl` matches its recorded class fingerprint. If an IDE patch changes that class, rerun the GitHub installer to compile and test the agent for the patched IDE. A new platform branch requires a compatibility review.

Use the GitHub source installer above for a fresh install or a complete update. It installs the plugin, agent and bridge together and keeps IDE settings, VM flags and per-project profiles. With an agent already verified for your IDE, you can update the companion using **Settings → Plugins → ⚙ → Install Plugin from Disk** and `automatic-project-plugins-0.2.1.zip`. Restart IntelliJ when prompted. A companion updated from disk may need manual updates. A future Marketplace listing or a GitHub-hosted custom plugin repository could provide companion updates through the IDE. Either channel would still need a separate way to install and verify the agent and bridge.

See [MAINTENANCE.md](MAINTENANCE.md), [dependencies.json](dependencies.json), and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Grok Build internal APIs can change; unsupported shapes stop enablement writes.

## Removal and rollback

To remove the desktop extension, uninstall Automatic Project Extensions in the Extensions view. On an older host that applied selections automatically, run **Enable All Extensions Here** in each managed workspace first. On a report-only host, use **Enable (Workspace)** to undo any earlier workspace disables you want to reverse.

For IntelliJ, remove only the `-javaagent:.../intellij-project-profiles/profile-agent.jar` option from the recorded VM-options file and uninstall Automatic Project Plugins through the IDE, then restart. Keep the inactive agent JARs while any older per-project VM-options copies may still reference them. The installation receipt names the backup directory. Restoring that directory's `idea.vmoptions`, old agent/bridge and companion files while IntelliJ is closed reverts the update. Preserve project profile directories unless you deliberately want to reset settings.

### Restore the previous Grok Build extension

For an upgrade from the repository's 0.2.0, rebuild that exact version and reinstall it through the desktop CLI. This command targets the normal desktop profile. Reload the editor window afterward.

```sh
(
  set -eu
  src="$(mktemp -d /private/tmp/ipp-rollback.XXXXXXXX)"
  trap 'rm -rf -- "$src"' EXIT
  git clone --quiet --no-checkout https://github.com/andreizb/ide-project-profiles.git "$src/repo"
  git -C "$src/repo" checkout --quiet --detach c9b299b5f3edb58ae6dcdea3b54e1d3bf45a1397
  cd "$src/repo/cursor"
  npm ci --ignore-scripts --no-audit --no-fund --cache "$src/npm-cache"
  npm run build
  python3 pack.py
  cli="/Applications/Grok Build.app/Contents/Resources/app/bin/grok-build"
  "$cli" --install-extension "$PWD/dist/automatic-project-extensions.vsix" --force
  "$cli" --list-extensions --show-versions | grep -Fx 'andrei-local.automatic-project-extensions@0.2.0'
)
```

For a different previous build, install its original VSIX. The native CLI handles the registry. For a complete rollback of a combined installation, use the backup directory recorded in `installation.json` to restore the IntelliJ files described above. After restoring both components, restore the previous `installation.json`, `manage.py` and `verification.json` from that backup if present, then run the installed verification command. A receipt for the newer extension will flag a downgrade during verification.
