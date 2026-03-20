function normalizeModelName(value) {
  return String(value || '').trim();
}

export function normalizeChatModelName(value) {
  return normalizeModelName(value);
}

export function findChatModelBinding(models = [], currentModelFullName) {
  const normalizedCurrentModel = normalizeModelName(currentModelFullName);
  if (!normalizedCurrentModel || !Array.isArray(models)) {
    return null;
  }

  return models.find((item) => normalizeModelName(item?.fullName) === normalizedCurrentModel) || null;
}

export function resolveDefaultChatModelBinding(models = []) {
  if (!Array.isArray(models) || models.length === 0) {
    return null;
  }

  return models.find((item) => Boolean(item?.isDefault)) || models[0] || null;
}

export function getChatModelDisplayName(model) {
  const rawLabel = String(model?.displayName || model?.modelName || '').trim();
  if (!rawLabel) {
    return String(model?.modelName || '').trim();
  }
  return rawLabel.split('·')[0]?.trim() || rawLabel;
}

export function formatChatModelLabel(model) {
  if (!model) return '';

  const fullName = normalizeModelName(model.fullName);
  const displayName =
    normalizeModelName(model.displayName) || normalizeModelName(model.modelName) || fullName;
  const provider = normalizeModelName(model.providerDisplayName);

  return provider ? `${displayName} · ${provider}` : displayName || fullName;
}

export function resolveChatModelBadge(model, currentModelFullName) {
  const normalizedFullName = normalizeModelName(model?.fullName);
  const normalizedCurrentModel = normalizeModelName(currentModelFullName);
  const isCurrent = Boolean(normalizedFullName) && normalizedFullName === normalizedCurrentModel;
  const isDefault = Boolean(model?.isDefault);

  if (isCurrent && isDefault) return '当前 / 默认';
  if (isCurrent) return '当前';
  if (isDefault) return '默认';
  return null;
}

function resolveChatModelBadgeRank(badge) {
  switch (badge) {
    case '当前 / 默认':
      return 0;
    case '当前':
      return 1;
    case '默认':
      return 2;
    default:
      return 3;
  }
}

export function sortChatModelBindings(models = [], currentModelFullName) {
  return [...models].sort((left, right) => {
    const leftBadge = resolveChatModelBadge(left, currentModelFullName);
    const rightBadge = resolveChatModelBadge(right, currentModelFullName);
    const badgeRankDiff = resolveChatModelBadgeRank(leftBadge) - resolveChatModelBadgeRank(rightBadge);
    if (badgeRankDiff !== 0) return badgeRankDiff;

    const sortOrderDiff = Number(left?.sortOrder || 0) - Number(right?.sortOrder || 0);
    if (sortOrderDiff !== 0) return sortOrderDiff;

    return formatChatModelLabel(left).localeCompare(formatChatModelLabel(right), 'zh-Hans-CN');
  });
}

export function modelSupportsImageInput(model) {
  const inputModalities = model?.inputModalities;
  if (!inputModalities?.length) {
    return true;
  }

  return inputModalities.some((modality) => String(modality).trim().toLowerCase() === 'image');
}

export function buildChatModelSwitchCommand(modelFullName) {
  const normalizedModelFullName = normalizeModelName(modelFullName);
  if (!normalizedModelFullName) {
    return '';
  }

  return `/model ${normalizedModelFullName}`;
}
