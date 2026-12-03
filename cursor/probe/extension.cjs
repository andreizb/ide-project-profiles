const vscode = require('vscode');
const fs = require('node:fs/promises');
const path = require('node:path');

exports.activate = async context => {
  const {base, reportOnly} = JSON.parse(await fs.readFile(path.join(__dirname, 'context.json'), 'utf8'));
  const folder = vscode.workspace.workspaceFolders?.[0];
  if (!folder?.uri.fsPath.startsWith(path.join(base, 'fixtures') + path.sep)) return;

  const file = path.join(base, 'results', folder.name + '.json');
  let reportOpened = false;
  let busy = false;
  const timer = setInterval(async () => {
    if (busy) return;
    busy = true;
    try {
      const extension = vscode.extensions.getExtension('andrei-local.automatic-project-extensions');
      if (reportOnly && extension?.isActive && !reportOpened) {
        // Python requests the user-facing report after it observes a complete detection.
        const request = path.join(base, 'results', folder.name + '.open-report');
        if (await fs.stat(request).then(() => true, () => false)) {
          await vscode.commands.executeCommand('autoDisableExtensions.showReport');
          reportOpened = vscode.workspace.textDocuments.some(doc => doc.languageId === 'markdown' &&
            doc.getText().includes('Report only.') && doc.getText().includes('**Workspace:** ' + folder.name));
        }
      }
      const report = {
        pid: process.pid,
        reportOpened,
        active: extension?.isActive,
        version: extension?.packageJSON.version,
        enabled: vscode.extensions.all.map(e => e.id.toLowerCase()).filter(id => id.startsWith('verification.')),
        workspaceStorage: context.storageUri?.fsPath,
      };
      await fs.writeFile(file, JSON.stringify(report));
    } catch (error) {
      await fs.writeFile(path.join(base, 'probe-error.txt'), String(error));
    } finally {
      busy = false;
    }
  }, 1500);
  context.subscriptions.push({dispose: () => clearInterval(timer)});
};
