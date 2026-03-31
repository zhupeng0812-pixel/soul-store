import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

import {
  normalizeSkillHomeCatalogItem,
  normalizeSkillHomeCatalogCacheEntry,
  normalizeSkillHomeCredentialDescriptors,
  shouldRefreshSkillHomeCatalog,
} from '../src/desktop/skills/skill-home-store.mjs'
import { defaultState, mergeState } from '../electron/state-model.mjs'

test('skill-home cache entry normalizes server origin and keeps catalog metadata', () => {
  const entry = normalizeSkillHomeCatalogCacheEntry({
    serverOrigin: 'https://soulstore.ciqtek.com/',
    catalogVersion: 12,
    checkedAt: '2026-03-30T10:00:00.000Z',
    skills: [{ slug: '@demo/test' }],
  })

  assert.equal(entry.serverOrigin, 'https://soulstore.ciqtek.com')
  assert.equal(entry.catalogVersion, 12)
  assert.equal(entry.checkedAt, '2026-03-30T10:00:00.000Z')
  assert.deepEqual(entry.skills, [{ slug: '@demo/test' }])
})

test('skill-home refresh decision only turns true when catalog version changes', () => {
  assert.equal(
    shouldRefreshSkillHomeCatalog(
      { catalogVersion: 12 },
      { catalog_version: 12, updated_at: '2026-03-30T10:00:00.000Z' },
    ),
    false,
  )
  assert.equal(
    shouldRefreshSkillHomeCatalog(
      { catalogVersion: 12 },
      { catalog_version: 13, updated_at: '2026-03-30T10:00:00.000Z' },
    ),
    true,
  )
})

test('skill-home detail response credentials normalize to desktop descriptor fields', () => {
  const apiPayload = {
    namespace: 'user',
    name: 'credential-descriptor-canary',
    description: '用于验证 skill-home 凭证描述符链路的最小 canary skill',
    latest_version: '0.1.0',
    credentials: [
      {
        id: 'openai_api_key',
        env: 'OPENAI_API_KEY',
        label: 'OpenAI API Key',
        description: '用于验证 credentials 描述符会被 skill-home 正确解析并返回',
        secret: true,
        required: true,
        input: 'password',
        help_url: 'https://platform.openai.com/api-keys',
      },
    ],
  }

  const item = normalizeSkillHomeCatalogItem(apiPayload)
  const credentials = normalizeSkillHomeCredentialDescriptors(apiPayload.credentials)

  assert.equal(item.slug, '@user/credential-descriptor-canary')
  assert.equal(item.latestVersion, '0.1.0')
  assert.deepEqual(credentials, [
    {
      id: 'openai_api_key',
      env: 'OPENAI_API_KEY',
      label: 'OpenAI API Key',
      description: '用于验证 credentials 描述符会被 skill-home 正确解析并返回',
      secret: true,
      required: true,
      input: 'password',
      helpUrl: 'https://platform.openai.com/api-keys',
      group: null,
    },
  ])
})

test('desktop state reserves a dedicated remote cache bucket for skill-home catalogs', () => {
  const state = defaultState()
  assert.deepEqual(state.remoteCache.skillHomeCatalogs, [])

  const merged = mergeState({
    remoteCache: {
      skillHomeCatalogs: [{
        serverOrigin: 'https://soulstore.ciqtek.com',
        catalogVersion: 9,
        checkedAt: '2026-03-30T10:00:00.000Z',
        skills: [{ slug: '@demo/test' }],
      }],
    },
  })

  assert.equal(merged.remoteCache.skillHomeCatalogs.length, 1)
  assert.equal(merged.remoteCache.skillHomeCatalogs[0].catalogVersion, 9)
  assert.equal(merged.remoteCache.skillHomeCatalogs[0].serverOrigin, 'https://soulstore.ciqtek.com')
})

test('desktop bridge exposes skill-home catalog and detail methods', async () => {
  const preloadSource = await fs.readFile(
    new URL('../electron/preload.mjs', import.meta.url),
    'utf8',
  )
  const mainSource = await fs.readFile(
    new URL('../electron/main.mjs', import.meta.url),
    'utf8',
  )
  const apiSource = await fs.readFile(
    new URL('../src/desktop/api/desktop.ts', import.meta.url),
    'utf8',
  )
  const cloudSource = await fs.readFile(
    new URL('../electron/cloud-manager.mjs', import.meta.url),
    'utf8',
  )

  assert.match(preloadSource, /listSkillHomeCatalog:/)
  assert.match(preloadSource, /getSkillHomeSkillDetail:/)
  assert.match(preloadSource, /installSkillHomeSkill:/)
  assert.match(preloadSource, /uninstallRuntimeSkill:/)
  assert.match(preloadSource, /getOpenClawSecretEnv:/)
  assert.match(preloadSource, /updateOpenClawSecretEnv:/)
  assert.match(mainSource, /desktop:cloud:list-skill-home-catalog/)
  assert.match(mainSource, /desktop:cloud:get-skill-home-skill-detail/)
  assert.match(mainSource, /desktop:cloud:install-skill-home-skill/)
  assert.match(mainSource, /desktop:cloud:uninstall-runtime-skill/)
  assert.match(mainSource, /desktop:cloud:get-openclaw-secret-env/)
  assert.match(mainSource, /desktop:cloud:update-openclaw-secret-env/)
  assert.match(apiSource, /listSkillHomeCatalog:/)
  assert.match(apiSource, /getSkillHomeSkillDetail:/)
  assert.match(apiSource, /installSkillHomeSkill:/)
  assert.match(apiSource, /uninstallRuntimeSkill:/)
  assert.match(apiSource, /getOpenClawSecretEnv:/)
  assert.match(apiSource, /updateOpenClawSecretEnv:/)
  assert.match(cloudSource, /export async function listSkillHomeCatalog/)
  assert.match(cloudSource, /export async function getSkillHomeSkillDetail/)
  assert.match(cloudSource, /export async function installSkillHomeSkill/)
  assert.match(cloudSource, /export async function uninstallRuntimeSkill/)
  assert.match(cloudSource, /export async function getOpenClawSecretEnv/)
  assert.match(cloudSource, /export async function updateOpenClawSecretEnv/)
})

test('skills view uses cache-first skill-home loading path', async () => {
  const viewSource = await fs.readFile(
    new URL('../src/desktop/views/DesktopSkillsView.vue', import.meta.url),
    'utf8',
  )

  assert.match(viewSource, /desktopApi\.cache\.getSkillHomeCatalog/)
  assert.match(viewSource, /desktopApi\.cloud\.listSkillHomeCatalog/)
})
