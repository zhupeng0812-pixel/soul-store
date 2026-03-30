import test from 'node:test'
import assert from 'node:assert/strict'

import {
  aggregateRuntimeSkillsBySlug,
  mergeStoreSkillsWithInstalledState,
} from '../src/desktop/skills/skills-center-model.mjs'

test('runtime skill aggregation keeps one row per slug and collects all paths', () => {
  const rows = aggregateRuntimeSkillsBySlug([
    {
      slug: '@demo/test',
      path: '/workspace/skills/test',
      description: 'workspace copy',
      scope: 'workspace',
      sourceRoot: '/workspace/skills',
      updatedAt: '2026-03-30T08:00:00.000Z',
    },
    {
      slug: '@demo/test',
      path: '/managed/skills/test',
      description: 'managed copy',
      scope: 'managed',
      sourceRoot: '/managed/skills',
      updatedAt: '2026-03-30T09:00:00.000Z',
    },
  ])

  assert.equal(rows.length, 1)
  assert.equal(rows[0].slug, '@demo/test')
  assert.deepEqual(rows[0].paths, ['/managed/skills/test', '/workspace/skills/test'])
  assert.deepEqual(rows[0].scopes, ['managed', 'workspace'])
  assert.equal(rows[0].pathCount, 2)
  assert.equal(rows[0].updatedAt, '2026-03-30T09:00:00.000Z')
})

test('store skills inherit installed status from runtime slug set', () => {
  const rows = mergeStoreSkillsWithInstalledState(
    [
      {
        id: 'skill-1',
        slug: '@demo/test',
        namespace: 'demo',
        name: 'test',
        displayName: 'Demo Test',
      },
      {
        id: 'skill-2',
        slug: '@demo/other',
        namespace: 'demo',
        name: 'other',
        displayName: 'Demo Other',
      },
    ],
    new Set(['@demo/test']),
  )

  assert.equal(rows[0].installed, true)
  assert.equal(rows[1].installed, false)
})

test('runtime skill aggregation preserves platform install metadata and blocks workspace uninstall', () => {
  const rows = aggregateRuntimeSkillsBySlug([
    {
      slug: '@demo/test',
      path: '/workspace/skills/@demo/test',
      scope: 'workspace',
      platformInstall: {
        id: 'install-1',
        skillId: 'skill-1',
        enabled: true,
        config: {},
        installState: 'installed',
        installedAt: '2026-03-30T08:00:00.000Z',
        updatedAt: '2026-03-30T08:00:00.000Z',
      },
    },
  ])

  assert.equal(rows.length, 1)
  assert.equal(rows[0].platformInstall?.id, 'install-1')
  assert.equal(rows[0].canUninstall, false)
})
