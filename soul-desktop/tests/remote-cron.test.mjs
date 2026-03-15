import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('remote cron actions use best-effort action recording after remote success', async () => {
  const source = await fs.readFile(
    new URL('../electron/cloud-manager.mjs', import.meta.url),
    'utf8',
  )

  assert.match(source, /async function recordRemoteAction\(instanceId, action\)/)
  assert.match(source, /\[desktop-cloud\] skip remote action record/)
  assert.match(
    source,
    /export async function updateRemoteCronJob[\s\S]*?await recordRemoteAction\(instanceId, \{[\s\S]*?actionType: 'remote_cron_update'/,
  )
  assert.match(
    source,
    /export async function runRemoteCronJob[\s\S]*?await recordRemoteAction\(instanceId, \{[\s\S]*?actionType: 'remote_cron_run'/,
  )
  assert.match(
    source,
    /export async function deleteRemoteCronJob[\s\S]*?await recordRemoteAction\(instanceId, \{[\s\S]*?actionType: 'remote_cron_delete'/,
  )
  assert.doesNotMatch(
    source,
    /export async function runRemoteCronJob[\s\S]*?const workspace = await ensureWorkspaceForCurrentCloudSession\(instanceId\)/,
  )
})

test('desktop cron view preserves updated jobs when the refreshed list omits them', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/views/DesktopCronView.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /function mergePreservedJob\(/)
  assert.match(source, /preserveJob\?: DesktopRemoteCronJob \| null/)
  assert.match(source, /jobs\.value = mergePreservedJob\(fetchedJobs, options\.preserveJob\)/)
  assert.match(source, /await selectJob\(matched\.id, matched\)/)
  assert.match(source, /async function selectJob\(jobId: string, fallbackJob: DesktopRemoteCronJob \| null = null\)/)
  assert.match(source, /if \(fallbackJob\?\.id === jobId\)/)
  assert.match(source, /await loadJobs\(\{ selectJobId: updated\.id, preserveJob: updated \}\)/)
  assert.match(source, /<aside class="desktop-panel-strong flex min-h-0 flex-col overflow-hidden p-4">/)
  assert.match(source, /<div class="desktop-scrollbar min-h-0 flex-1 overflow-y-auto pr-1">/)
})
