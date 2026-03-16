import test from 'node:test';
import assert from 'node:assert/strict';

import { normalizeTokenUsage } from '../dist/token-usage.js';

test('normalizeTokenUsage supports camelCase usage keys', () => {
  assert.deepEqual(
    normalizeTokenUsage({
      inputTokens: 123,
      outputTokens: 45,
      cacheReadTokens: 6,
      cacheWriteTokens: 7,
      totalTokens: 168,
    }),
    {
      inputTokens: 123,
      outputTokens: 45,
      cacheReadTokens: 6,
      cacheWriteTokens: 7,
      totalTokens: 168,
    },
  );
});

test('normalizeTokenUsage supports snake_case and short aliases', () => {
  assert.deepEqual(
    normalizeTokenUsage({
      input_tokens: 88,
      output: 12,
      cache_read_input_tokens: 3,
      cacheWrite: 4,
      total: 100,
    }),
    {
      inputTokens: 88,
      outputTokens: 12,
      cacheReadTokens: 3,
      cacheWriteTokens: 4,
      totalTokens: 100,
    },
  );
});
