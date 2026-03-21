import test from 'node:test'
import assert from 'node:assert/strict'

import {
  findRemoteModelBinding,
  formatRemoteModelLabel,
  resolveDefaultRemoteModelBinding,
  resolveRemoteModelBadge,
  resolveRemoteModelBadgeRank,
  resolveRemoteModelIndicator,
  resolveRemoteModelSwitchTarget,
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

test('resolveRemoteModelSwitchTarget prefers modelName when it is unique', () => {
  assert.equal(
    resolveRemoteModelSwitchTarget(
      {
        fullName: 'openrouter/xiaomi/mimo-v2-pro',
        modelName: 'xiaomi/mimo-v2-pro',
      },
      REMOTE_MODELS,
    ),
    'xiaomi/mimo-v2-pro',
  )
})

test('resolveRemoteModelSwitchTarget falls back to fullName when modelName is duplicated', () => {
  const duplicateModels = [
    {
      fullName: 'openai/gpt-4.1',
      modelName: 'gpt-4.1',
    },
    {
      fullName: 'azure/gpt-4.1',
      modelName: 'gpt-4.1',
    },
  ]

  assert.equal(
    resolveRemoteModelSwitchTarget(duplicateModels[0], duplicateModels),
    'openai/gpt-4.1',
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
