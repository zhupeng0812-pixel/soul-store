import test from 'node:test'
import assert from 'node:assert/strict'

import {
  findRemoteModelBindingByTarget,
  findRemoteModelBinding,
  formatRemoteModelLabel,
  resolveDefaultRemoteModelBinding,
  resolveRemoteModelBadge,
  resolveRemoteModelBadgeRank,
  resolveRemoteModelIndicator,
  resolveRemoteModelSlashSelection,
  resolveRemoteModelSwitchTarget,
  rewriteRemoteModelSlashCommand,
} from '../src/desktop/utils/remote-model.mjs'

const REMOTE_MODELS = [
  {
    fullName: 'anthropic/claude-sonnet-4',
    displayName: 'Claude Sonnet 4',
    modelName: 'claude-sonnet-4',
    providerDisplayName: 'Anthropic',
    isDefault: true,
  },
  {
    fullName: 'openai/gpt-4.1',
    displayName: 'GPT-4.1',
    modelName: 'gpt-4.1',
    providerDisplayName: 'OpenAI',
    isDefault: false,
  },
]

test('formatRemoteModelLabel keeps provider information in the visible label', () => {
  assert.equal(formatRemoteModelLabel(REMOTE_MODELS[1]), 'GPT-4.1 \u00b7 OpenAI')
})

test('findRemoteModelBinding resolves the explicitly selected model without falling back', () => {
  assert.deepEqual(
    findRemoteModelBinding(REMOTE_MODELS, 'openai/gpt-4.1'),
    REMOTE_MODELS[1],
  )
  assert.equal(findRemoteModelBinding(REMOTE_MODELS, 'openai/missing'), null)
})

test('resolveRemoteModelSwitchTarget prefers gateway published names for slash commands', () => {
  assert.equal(
    resolveRemoteModelSwitchTarget(
      {
        fullName: 'platform/openrouter/z-ai/glm-5-turbo',
        modelName: 'glm-5-turbo',
        config: {
          gateway_published_name: 'zai/glm-5-turbo',
        },
      },
    ),
    'zai/glm-5-turbo',
  )
})

test('resolveRemoteModelSwitchTarget falls back to stripping the gateway runtime prefix', () => {
  assert.equal(
    resolveRemoteModelSwitchTarget(
      {
        fullName: 'platform/openrouter/z-ai/glm-5-turbo',
        modelName: 'glm-5-turbo',
      },
    ),
    'openrouter/z-ai/glm-5-turbo',
  )
})

test('resolveRemoteModelSwitchTarget keeps direct provider models untouched', () => {
  assert.equal(
    resolveRemoteModelSwitchTarget(
      {
        fullName: 'openai/gpt-4.1',
        modelName: 'gpt-4.1',
      },
    ),
    'openai/gpt-4.1',
  )
})

test('findRemoteModelBindingByTarget matches a gateway alias without the runtime provider prefix', () => {
  const gatewayModels = [
    {
      fullName: 'platform/openrouter/z-ai/glm-5-turbo',
      modelName: 'glm-5-turbo',
      displayName: 'GLM 5 Turbo',
      config: {
        gateway_published_name: 'zai/glm-5-turbo',
      },
    },
  ]

  assert.equal(
    findRemoteModelBindingByTarget(gatewayModels, 'zai/glm-5-turbo')?.fullName,
    'platform/openrouter/z-ai/glm-5-turbo',
  )
  assert.equal(
    findRemoteModelBindingByTarget(gatewayModels, 'glm-5-turbo')?.fullName,
    'platform/openrouter/z-ai/glm-5-turbo',
  )
})

test('resolveRemoteModelSlashSelection canonicalizes a /model command target', () => {
  const gatewayModels = [
    {
      fullName: 'platform/openrouter/z-ai/glm-5-turbo',
      modelName: 'glm-5-turbo',
      displayName: 'GLM 5 Turbo',
      config: {
        gateway_published_name: 'zai/glm-5-turbo',
      },
    },
  ]

  assert.equal(
    resolveRemoteModelSlashSelection('/model zai/glm-5-turbo', gatewayModels),
    'platform/openrouter/z-ai/glm-5-turbo',
  )
})

test('rewriteRemoteModelSlashCommand rewrites the outgoing command to the OpenClaw slash target', () => {
  assert.equal(
    rewriteRemoteModelSlashCommand('/model zai/glm-5-turbo', {
      fullName: 'platform/openrouter/z-ai/glm-5-turbo',
      config: {
        gateway_published_name: 'zai/glm-5-turbo',
      },
    }),
    '/model zai/glm-5-turbo',
  )
})

test('resolveDefaultRemoteModelBinding falls back to the instance default model', () => {
  assert.deepEqual(resolveDefaultRemoteModelBinding(REMOTE_MODELS), REMOTE_MODELS[0])
})

test('resolveRemoteModelBadge distinguishes current selection from instance default', () => {
  assert.equal(resolveRemoteModelBadge(REMOTE_MODELS[0], 'openai/gpt-4.1'), '\u9ed8\u8ba4')
  assert.equal(resolveRemoteModelBadge(REMOTE_MODELS[1], 'openai/gpt-4.1'), '\u5f53\u524d')
  assert.equal(
    resolveRemoteModelBadge({ ...REMOTE_MODELS[0] }, 'anthropic/claude-sonnet-4'),
    '\u5f53\u524d / \u9ed8\u8ba4',
  )
})

test('resolveRemoteModelBadgeRank sorts current models ahead of instance defaults', () => {
  assert.equal(
    resolveRemoteModelBadgeRank('\u5f53\u524d / \u9ed8\u8ba4') <
      resolveRemoteModelBadgeRank('\u9ed8\u8ba4'),
    true,
  )
  assert.equal(
    resolveRemoteModelBadgeRank('\u5f53\u524d') < resolveRemoteModelBadgeRank('\u9ed8\u8ba4'),
    true,
  )
})

test('resolveRemoteModelIndicator prefers the current selection over the instance default', () => {
  assert.deepEqual(
    resolveRemoteModelIndicator({
      currentModelFullName: 'openai/gpt-4.1',
      remoteInstanceModels: REMOTE_MODELS,
      loggedIn: true,
    }),
    {
      label: 'GPT-4.1 \u00b7 OpenAI',
      title: 'openai/gpt-4.1',
    },
  )
})

test('resolveRemoteModelIndicator preserves a raw current model name when bindings are stale', () => {
  assert.deepEqual(
    resolveRemoteModelIndicator({
      currentModelFullName: 'google/gemini-2.5-pro',
      remoteInstanceModels: REMOTE_MODELS,
      loggedIn: true,
    }),
    {
      label: 'google/gemini-2.5-pro',
      title: 'google/gemini-2.5-pro',
    },
  )
})
