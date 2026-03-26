import { describe, expect, it } from 'vitest'
import { buildOpenClawCreatePayload, formatChatReadyBlockers } from '../openclawLocalManual'

describe('openclaw local manual helpers', () => {
  it('formats chat blockers into readable labels', () => {
    expect(formatChatReadyBlockers(['bridge_offline', 'soul_not_synced'])).toEqual([
      'Bridge 未连接',
      'Soul 尚未完成首次同步',
    ])
  })

  it('builds a local manual create payload without ecs or image requirements', () => {
    const payload = buildOpenClawCreatePayload({
      createMode: 'local_manual',
      name: 'local-agent',
      soulId: 'soul-1',
      ecsId: 'ecs-1',
      imageId: 'image-1',
      llmAccessMode: 'gateway',
      modelProvider: 'google',
      modelName: 'google/gemini-2.5-flash',
      apiKey: undefined,
    })

    expect(payload).toMatchObject({
      source: 'local_manual',
      name: 'local-agent',
      soul_id: 'soul-1',
      llm_access_mode: 'gateway',
      model_provider: 'google',
      model_name: 'google/gemini-2.5-flash',
    })
    expect(payload).not.toHaveProperty('ecs_id')
    expect(payload).not.toHaveProperty('image_id')
  })

  it('includes runtime toggles in platform create payload', () => {
    const payload = buildOpenClawCreatePayload({
      createMode: 'platform',
      name: 'managed-agent',
      ecsId: 'ecs-1',
      imageId: 'image-1',
      browserEnabled: false,
      kimiWebSearchEnabled: true,
      llmAccessMode: 'gateway',
      modelProvider: 'google',
      modelName: 'google/gemini-2.5-flash',
    })

    expect(payload).toMatchObject({
      source: 'platform',
      ecs_id: 'ecs-1',
      image_id: 'image-1',
      browser_enabled: false,
      kimi_web_search_enabled: true,
    })
  })
})
