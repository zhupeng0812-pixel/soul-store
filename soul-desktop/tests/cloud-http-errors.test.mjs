import test from 'node:test'
import assert from 'node:assert/strict'

import {
  formatCloudErrorDetail,
  mapCloudHttpError,
} from '../src/shared/cloud-http-errors.mjs'

test('cloud http errors keep actionable 503 detail for runtime skills failures', () => {
  assert.equal(
    mapCloudHttpError(503, 'OpenClaw container is offline'),
    'OpenClaw 容器离线，当前无法读取运行时技能目录',
  )
  assert.equal(
    mapCloudHttpError(503, 'Failed to inspect OpenClaw app skills: docker exec permission denied'),
    '读取运行时技能目录失败：docker exec permission denied',
  )
  assert.equal(
    mapCloudHttpError(503, 'soul-agent is offline: cannot connect to 127.0.0.1'),
    '远程文件服务未就绪，请刷新远程或重新部署实例',
  )
  assert.equal(mapCloudHttpError(503, ''), '远程实例离线或桥接未连接')
})

test('cloud error detail formatter flattens structured payloads', () => {
  assert.equal(
    formatCloudErrorDetail({
      detail: [
        { message: 'first' },
        { detail: 'second' },
      ],
    }),
    'first; second',
  )
})
