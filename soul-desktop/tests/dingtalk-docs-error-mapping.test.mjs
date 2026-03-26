import test from 'node:test'
import assert from 'node:assert/strict'

import {
  mapDingtalkDocsHttpError,
} from '../src/desktop/utils/dingtalk-docs-errors.mjs'

test('mapDingtalkDocsHttpError keeps 404 actionable for missing docs routes', () => {
  assert.equal(
    mapDingtalkDocsHttpError(404, 'Not Found'),
    '钉钉文档能力未就绪: Not Found',
  )
})

test('mapDingtalkDocsHttpError keeps 409 detail for docs configuration issues', () => {
  assert.equal(
    mapDingtalkDocsHttpError(409, 'DingTalk client is not configured'),
    '钉钉文档能力配置不完整: DingTalk client is not configured',
  )
})

test('mapDingtalkDocsHttpError falls back to generic guidance when detail is missing', () => {
  assert.equal(
    mapDingtalkDocsHttpError(404, ''),
    '钉钉文档能力未就绪，请检查云端服务是否已部署最新 docs 能力',
  )
})
