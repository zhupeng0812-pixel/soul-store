import assert from 'node:assert/strict'
import test from 'node:test'
import { createJsonLineParser, createSseDataParser } from '../electron/runtime/runtime-streams.mjs'

test('createJsonLineParser handles fragmented ndjson payloads', () => {
  const records = []
  const parser = createJsonLineParser((payload) => {
    records.push(payload)
  })

  parser.feed('{"message":{"content":"Hel')
  parser.feed('lo"}}\n{"message":{"content":" Wo')
  parser.feed('rld"}}\n')
  parser.flush()

  assert.deepEqual(records, [
    { message: { content: 'Hello' } },
    { message: { content: ' World' } },
  ])
})

test('createSseDataParser handles fragmented sse payloads', () => {
  const records = []
  const parser = createSseDataParser((payload) => {
    records.push(payload)
  })

  parser.feed('data: {"choices":[{"delta":{"content":"Hel"}}]}\n')
  parser.feed('\n')
  parser.feed('data: {"choices":[{"delta":{"content":"lo"}}]}\n')
  parser.feed('\n')
  parser.feed('data: [DONE]\n\n')
  parser.flush()

  assert.deepEqual(records, [
    { choices: [{ delta: { content: 'Hel' } }] },
    { choices: [{ delta: { content: 'lo' } }] },
  ])
})
