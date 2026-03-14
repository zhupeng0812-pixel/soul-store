import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

import {
  buildRemoteChannelConsoleLinks,
  channelListToText,
  channelTextToList,
  normalizeRemoteChannelSettingsResponse,
} from '../src/desktop/utils/remote-channel.mjs'

test('normalizeRemoteChannelSettingsResponse merges API payload into stable defaults', () => {
  const result = normalizeRemoteChannelSettingsResponse({
    config_mode: 'manual',
    feishu: {
      enabled: true,
      app_id: 'cli-feishu',
      allow_from: [' ou_1 ', '', null],
    },
    discord: {
      token: 'discord-token',
      require_mention: false,
    },
    remote_synced: true,
    remote_path: '/opt/openclaw.json',
  })

  assert.equal(result.config_mode, 'manual')
  assert.equal(result.feishu.enabled, true)
  assert.equal(result.feishu.app_id, 'cli-feishu')
  assert.deepEqual(result.feishu.allow_from, ['ou_1'])
  assert.equal(result.discord.require_mention, false)
  assert.equal(result.discord.group_mode, 'open')
  assert.equal(result.dingtalk.session_timeout_ms, 1800000)
  assert.equal(result.remote_synced, true)
  assert.equal(result.remote_path, '/opt/openclaw.json')
})

test('channel list text helpers trim blank lines consistently', () => {
  assert.equal(channelListToText(['ou_1', 'ou_2']), 'ou_1\nou_2')
  assert.deepEqual(channelTextToList('ou_1\n\n ou_2 \n'), ['ou_1', 'ou_2'])
})

test('buildRemoteChannelConsoleLinks points to web channel and raw json tabs', () => {
  assert.deepEqual(
    buildRemoteChannelConsoleLinks('https://soul.example.com/', 'urn:uuid:$instance-1'),
    {
      channelsUrl: 'https://soul.example.com/openclaw/instance-1?tab=channels',
      openclawJsonUrl: 'https://soul.example.com/openclaw/instance-1?tab=openclaw-json',
    },
  )
})

test('remote workspace edit modal includes the channel configuration tab', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteWorkspaceEditModal.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /DesktopRemoteChannelConfigPanel/)
  assert.match(source, /tab="渠道配置"/)
  assert.match(source, /emit\('refreshed', summary\)/)
  assert.match(source, /maxHeight: 'calc\(100vh - 32px\)'/)
  assert.match(source, /max-h-\[calc\(100vh-260px\)\] overflow-y-auto pr-1/)
  assert.match(source, /@close="emit\('update:show', false\)"/)
})

test('remote channel panel uses channel matrix layout and keeps modal-safe scrolling', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteChannelConfigPanel.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /const activeChannel = ref<ChannelKey>\('dingtalk'\)/)
  assert.match(source, /const channelDefinitions = \[/)
  assert.match(source, /const channelCards = computed\(/)
  assert.match(source, /max-h-\[calc\(100vh-260px\)\] flex-col overflow-hidden/)
  assert.match(source, /min-h-0 flex-1 space-y-4 overflow-y-auto pr-1/)
  assert.match(source, /v-for="item in channelCards"/)
  assert.match(source, /grid gap-2 sm:grid-cols-2 xl:grid-cols-3/)
  assert.match(source, /statusTitle = computed/)
  assert.match(source, /enabledChannelCount = computed/)
  assert.match(source, /configuredChannelCount = computed/)
  assert.match(source, /<section class="space-y-3 border-t border-\[var\(--desktop-border\)\] pt-4">/)
  assert.match(source, /v-if="feishuUsesWebhook"/)
  assert.match(source, /<NButton\s+v-if="isManualMode"[\s\S]*?>\s*打开 openclaw\.json\s*<\/NButton>/)
  assert.doesNotMatch(source, /v-model:value="activeChannel"/)
})
