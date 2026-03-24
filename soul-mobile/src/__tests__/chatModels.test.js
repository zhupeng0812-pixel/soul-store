import {
  buildChatModelSwitchCommand,
  findChatModelBinding,
  findChatModelBindingByTarget,
  formatChatModelLabel,
  getChatModelDisplayName,
  modelSupportsImageInput,
  normalizeChatModelName,
  resolveChatModelBadge,
  resolveDefaultChatModelBinding,
  resolveStoredChatModelFullName,
  sortChatModelBindings,
} from '../utils/chatModels';

describe('chatModels', () => {
  const models = [
    {
      id: 'model-2',
      providerDisplayName: 'OpenAI',
      modelName: 'gpt-4.1-mini',
      displayName: 'GPT 4.1 Mini',
      fullName: 'openai/gpt-4.1-mini',
      inputModalities: ['text'],
      isDefault: false,
      sortOrder: 2,
    },
    {
      id: 'model-1',
      providerDisplayName: 'Anthropic',
      modelName: 'claude-sonnet-4',
      displayName: 'Claude Sonnet 4',
      fullName: 'anthropic/claude-sonnet-4',
      inputModalities: ['text', 'image'],
      isDefault: true,
      sortOrder: 1,
    },
    {
      id: 'model-3',
      providerDisplayName: 'OpenRouter',
      modelName: 'glm-5-turbo',
      displayName: 'GLM 5 Turbo',
      fullName: 'platform/zai/glm-5-turbo',
      config: { gateway_published_name: 'zai/glm-5-turbo' },
      inputModalities: ['text'],
      isDefault: false,
      sortOrder: 3,
    },
  ];

  test('resolves current and default model bindings', () => {
    expect(findChatModelBinding(models, 'openai/gpt-4.1-mini')?.id).toBe('model-2');
    expect(findChatModelBinding(models, 'zai/glm-5-turbo')?.id).toBe('model-3');
    expect(findChatModelBindingByTarget(models, 'glm-5-turbo')?.id).toBe('model-3');
    expect(resolveStoredChatModelFullName(models, 'zai/glm-5-turbo')).toBe('platform/zai/glm-5-turbo');
    expect(resolveDefaultChatModelBinding(models)?.id).toBe('model-1');
  });

  test('formats labels and display names', () => {
    expect(getChatModelDisplayName(models[0])).toBe('GPT 4.1 Mini');
    expect(formatChatModelLabel(models[0])).toBe('GPT 4.1 Mini · OpenAI');
  });

  test('normalizes model names and builds switch commands', () => {
    expect(normalizeChatModelName('  openai/gpt-4.1-mini  ')).toBe('openai/gpt-4.1-mini');
    expect(buildChatModelSwitchCommand(' openai/gpt-4.1-mini ')).toBe('/model openai/gpt-4.1-mini');
    expect(buildChatModelSwitchCommand('')).toBe('');
  });

  test('reports model badges and sorts current model first', () => {
    expect(resolveChatModelBadge(models[0], 'openai/gpt-4.1-mini')).toBe('当前');
    expect(resolveChatModelBadge(models[1], 'openai/gpt-4.1-mini')).toBe('默认');
    expect(sortChatModelBindings(models, 'openai/gpt-4.1-mini').map((item) => item.id)).toEqual([
      'model-2',
      'model-1',
      'model-3',
    ]);
  });

  test('detects image input capability', () => {
    expect(modelSupportsImageInput(models[0])).toBe(false);
    expect(modelSupportsImageInput(models[1])).toBe(true);
    expect(modelSupportsImageInput(null)).toBe(true);
  });
});
