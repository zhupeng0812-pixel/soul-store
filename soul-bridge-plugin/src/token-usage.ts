export interface NormalizedTokenUsage {
  inputTokens: number;
  outputTokens: number;
  cacheReadTokens: number;
  cacheWriteTokens: number;
  totalTokens: number;
}

function readUsageNumber(usage: Record<string, unknown>, keys: string[]): number {
  for (const key of keys) {
    const value = usage[key];
    if (value === null || value === undefined || value === '') {
      continue;
    }
    const parsed = typeof value === 'number' ? value : Number(value);
    if (Number.isFinite(parsed)) {
      return Math.max(0, Math.trunc(parsed));
    }
  }
  return 0;
}

export function normalizeTokenUsage(usage: Record<string, unknown>): NormalizedTokenUsage {
  return {
    inputTokens: readUsageNumber(usage, [
      'input_tokens',
      'inputTokens',
      'prompt_tokens',
      'promptTokens',
      'input',
      'prompt',
    ]),
    outputTokens: readUsageNumber(usage, [
      'output_tokens',
      'outputTokens',
      'completion_tokens',
      'completionTokens',
      'output',
      'completion',
    ]),
    cacheReadTokens: readUsageNumber(usage, [
      'cache_read_input_tokens',
      'cacheReadInputTokens',
      'cacheReadTokens',
      'cacheRead',
    ]),
    cacheWriteTokens: readUsageNumber(usage, [
      'cache_creation_input_tokens',
      'cacheCreationInputTokens',
      'cacheWriteTokens',
      'cacheWrite',
    ]),
    totalTokens: readUsageNumber(usage, [
      'total_tokens',
      'totalTokens',
      'total',
    ]),
  };
}
