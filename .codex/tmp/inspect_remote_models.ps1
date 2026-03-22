$ErrorActionPreference = 'Stop'
$script = Join-Path $env:TEMP 'inspect_remote_models.mjs'
$electronExe = 'D:/code/soul-store/soul-desktop/node_modules/electron/dist/electron.exe'
$stdout = 'D:/code/soul-store/.codex/tmp/inspect_remote_models.proc.stdout'
$stderr = 'D:/code/soul-store/.codex/tmp/inspect_remote_models.proc.stderr'
@'
import fs from "node:fs";
import { app } from "electron";
import { getCloudSession, listRemoteInstanceModels } from "D:/code/soul-store/soul-desktop/electron/cloud-manager.mjs";
const outputPath = "D:/code/soul-store/.codex/tmp/inspect_remote_models_output.json";
app.whenReady().then(async () => {
  try {
    const session = await getCloudSession();
    const models = await listRemoteInstanceModels("135bd36c-8fce-4aaf-8994-c6cb43819fa0");
    fs.writeFileSync(outputPath, JSON.stringify({ session, models }, null, 2));
  } catch (error) {
    fs.writeFileSync(outputPath, JSON.stringify({ error: error && error.stack ? error.stack : String(error) }, null, 2));
    process.exitCode = 1;
  } finally {
    app.quit();
  }
});
'@ | Set-Content -Path $script -Encoding UTF8
$proc = Start-Process -FilePath $electronExe -ArgumentList @($script) -Wait -PassThru -WindowStyle Hidden -RedirectStandardOutput $stdout -RedirectStandardError $stderr
Write-Host "EXIT=$($proc.ExitCode)"
