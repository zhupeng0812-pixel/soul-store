import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

import {
  buildRemoteChannelConsoleLinks,
  channelListToText,
  channelTextToList,
  normalizeRemoteChannelSettingsResponse,
} from '../src/desktop/utils/remote-channel.mjs'
import { normalizeRemoteOpenClawConfigResponse } from '../src/desktop/utils/remote-openclaw-config.mjs'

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
    dingtalk: {
      dm_policy: 'allowlist',
      allow_from: [' sender_1 ', '', null],
      group_policy: 'allowlist',
      separate_session_by_conversation: false,
      shared_memory_across_conversations: true,
      enable_media_upload: false,
      system_prompt: 'ding prompt',
      async_mode: true,
      ack_text: '处理中',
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
  assert.equal(result.dingtalk.dm_policy, 'allowlist')
  assert.deepEqual(result.dingtalk.allow_from, ['sender_1'])
  assert.equal(result.dingtalk.group_policy, 'allowlist')
  assert.equal(result.dingtalk.separate_session_by_conversation, false)
  assert.equal(result.dingtalk.shared_memory_across_conversations, true)
  assert.equal(result.dingtalk.enable_media_upload, false)
  assert.equal(result.dingtalk.system_prompt, 'ding prompt')
  assert.equal(result.dingtalk.async_mode, true)
  assert.equal(result.dingtalk.ack_text, '处理中')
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

test('normalizeRemoteOpenClawConfigResponse keeps config mode and sync metadata stable', () => {
  const result = normalizeRemoteOpenClawConfigResponse({
    mode: 'manual',
    generated_config: { gateway: { port: 17888 } },
    manual_config: { gateway: { port: 18789 } },
    effective_config: { gateway: { port: 18789 }, channels: { discord: { enabled: true } } },
    remote_synced: true,
    remote_path: '/opt/openclaw.json',
    runtime_apply_action: 'restart',
  })

  assert.equal(result.mode, 'manual')
  assert.deepEqual(result.generated_config, { gateway: { port: 17888 } })
  assert.deepEqual(result.manual_config, { gateway: { port: 18789 } })
  assert.deepEqual(result.effective_config, {
    gateway: { port: 18789 },
    channels: { discord: { enabled: true } },
  })
  assert.equal(result.remote_synced, true)
  assert.equal(result.remote_path, '/opt/openclaw.json')
  assert.equal(result.runtime_apply_action, 'restart')
  assert.equal(result.remote_sync_error, null)
})

test('remote workspace edit modal includes the channel configuration tab', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteWorkspaceEditModal.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /DesktopRemoteChannelConfigPanel/)
  assert.match(source, /DesktopRemoteOpenClawJsonEditor/)
  assert.match(source, /tab="渠道配置"/)
  assert.match(source, /tab="openclaw\.json"/)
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
  assert.match(source, /dingtalkDmPolicyOptions/)
  assert.match(source, /dingtalkAllowFromText/)
  assert.match(source, /form\.dingtalk\.shared_memory_across_conversations/)
  assert.match(source, /form\.dingtalk\.enable_media_upload/)
  assert.match(source, /form\.dingtalk\.async_mode/)
  assert.match(source, /form\.dingtalk\.ack_text/)
  assert.match(source, /<NButton\s+v-if="isManualMode"[\s\S]*?>\s*打开 openclaw\.json\s*<\/NButton>/)
  assert.doesNotMatch(source, /v-model:value="activeChannel"/)
})

test('remote openclaw json editor keeps modal-safe workspace and manual editing actions', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteOpenClawJsonEditor.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /const activeTab = ref<'generated' \| 'effective' \| 'manual'>\('generated'\)/)
  assert.match(source, /desktopApi\.cloud\.getRemoteOpenClawConfig/)
  assert.match(source, /desktopApi\.cloud\.updateRemoteOpenClawConfig/)
  assert.match(source, /复制到手工编辑区/)
  assert.match(source, /格式化 JSON/)
  assert.match(source, /手工 openclaw\.json 编辑器/)
  assert.match(source, /desktop-openclaw-json-tabs/)
  assert.match(source, /max-h-\[calc\(100vh-260px\)\] flex-col overflow-hidden/)
  assert.match(source, /if \(error instanceof SyntaxError\)/)
})
