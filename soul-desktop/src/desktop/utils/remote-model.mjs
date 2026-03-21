/** @typedef {import('../types').DesktopRemoteInstanceModelBinding} DesktopRemoteInstanceModelBinding */

function normalizeModelName(value) {
  return String(value || '').trim()
}

/**
 * @param {DesktopRemoteInstanceModelBinding[]} [models=[]]
 * @param {string | null | undefined} currentModelFullName
 * @returns {DesktopRemoteInstanceModelBinding | null}
 */
export function findRemoteModelBinding(models = [], currentModelFullName) {
  const normalizedCurrentModel = normalizeModelName(currentModelFullName)
  if (!normalizedCurrentModel || !Array.isArray(models)) {
    return null
  }

  return (
    models.find((item) => normalizeModelName(item?.fullName) === normalizedCurrentModel) || null
  )
}

/**
 * Prefer the shortest stable `/model` target that still uniquely identifies a binding.
 * This aligns the picker with manual slash commands that often use `modelName`.
 *
 * @param {DesktopRemoteInstanceModelBinding | null | undefined} model
 * @param {DesktopRemoteInstanceModelBinding[]} [models=[]]
 * @returns {string}
 */
export function resolveRemoteModelSwitchTarget(model, models = []) {
  const normalizedModelName = normalizeModelName(model?.modelName)
  const normalizedFullName = normalizeModelName(model?.fullName)
  if (!normalizedModelName) {
    return normalizedFullName
  }

  const sameModelNameCount = Array.isArray(models)
    ? models.filter(
        (item) =>
          normalizeModelName(item?.modelName).toLowerCase() === normalizedModelName.toLowerCase(),
      ).length
    : 0

  if (sameModelNameCount <= 1) {
    return normalizedModelName
  }

  return normalizedFullName || normalizedModelName
}

/**
 * @param {DesktopRemoteInstanceModelBinding[]} [models=[]]
 * @returns {DesktopRemoteInstanceModelBinding | null}
 */
export function resolveDefaultRemoteModelBinding(models = []) {
  if (!Array.isArray(models) || models.length === 0) {
    return null
  }

  return models.find((item) => Boolean(item?.isDefault)) || models[0] || null
}

/**
 * @param {DesktopRemoteInstanceModelBinding | null | undefined} model
 * @returns {string}
 */
export function formatRemoteModelLabel(model) {
  if (!model) return ''

  const fullName = normalizeModelName(model.fullName)
  const displayName =
    normalizeModelName(model.displayName) || normalizeModelName(model.modelName) || fullName
  const provider = normalizeModelName(model.providerDisplayName)

  return provider ? `${displayName} \u00b7 ${provider}` : displayName || fullName
}

/**
 * @param {DesktopRemoteInstanceModelBinding | null | undefined} model
 * @param {string | null | undefined} currentModelFullName
 * @returns {string | null}
 */
export function resolveRemoteModelBadge(model, currentModelFullName) {
  const normalizedFullName = normalizeModelName(model?.fullName)
  const normalizedCurrentModel = normalizeModelName(currentModelFullName)
  const isCurrent = Boolean(normalizedFullName) && normalizedFullName === normalizedCurrentModel
  const isDefault = Boolean(model?.isDefault)

  if (isCurrent && isDefault) return '\u5f53\u524d / \u9ed8\u8ba4'
  if (isCurrent) return '\u5f53\u524d'
  if (isDefault) return '\u9ed8\u8ba4'
  return null
}

/**
 * @param {string | null | undefined} badge
 * @returns {number}
 */
export function resolveRemoteModelBadgeRank(badge) {
  switch (badge) {
    case '\u5f53\u524d / \u9ed8\u8ba4':
      return 0
    case '\u5f53\u524d':
      return 1
    case '\u9ed8\u8ba4':
      return 2
    default:
      return 3
  }
}

/**
 * @param {{
 *   currentModelFullName?: string | null,
 *   remoteInstanceModels?: DesktopRemoteInstanceModelBinding[],
 *   loadingModels?: boolean,
 *   remoteModelError?: string,
 *   loggedIn?: boolean,
 * }} params
 * @returns {{ label: string, title: string } | null}
 */
export function resolveRemoteModelIndicator({
  currentModelFullName = null,
  remoteInstanceModels = [],
  loadingModels = false,
  remoteModelError = '',
  loggedIn = false,
} = {}) {
  const currentModel = findRemoteModelBinding(remoteInstanceModels, currentModelFullName)
  if (currentModel) {
    return {
      label: formatRemoteModelLabel(currentModel),
      title: normalizeModelName(currentModel.fullName) || formatRemoteModelLabel(currentModel),
    }
  }

  const normalizedCurrentModel = normalizeModelName(currentModelFullName)
  if (normalizedCurrentModel) {
    return {
      label: normalizedCurrentModel,
      title: normalizedCurrentModel,
    }
  }

  const fallbackModel = resolveDefaultRemoteModelBinding(remoteInstanceModels)
  if (fallbackModel) {
    return {
      label: formatRemoteModelLabel(fallbackModel),
      title: normalizeModelName(fallbackModel.fullName) || formatRemoteModelLabel(fallbackModel),
    }
  }

  if (loadingModels) {
    return {
      label: '\u52a0\u8f7d\u6a21\u578b\u4e2d',
      title: '\u6b63\u5728\u52a0\u8f7d\u5f53\u524d\u8fdc\u7a0b\u5b9e\u4f8b\u53ef\u7528\u6a21\u578b',
    }
  }

  if (!loggedIn) {
    return null
  }

  if (remoteModelError || !remoteInstanceModels.length) {
    return {
      label: '\u670d\u52a1\u7aef\u9ed8\u8ba4',
      title:
        remoteModelError ||
        '\u5f53\u524d\u5b9e\u4f8b\u672a\u7ed1\u5b9a\u6a21\u578b\uff0c\u5c06\u56de\u9000\u5230\u670d\u52a1\u7aef\u9ed8\u8ba4\u6a21\u578b',
    }
  }

  return {
    label: '\u672a\u9009\u62e9\u6a21\u578b',
    title: '\u5f53\u524d\u4f1a\u8bdd\u8fd8\u672a\u9009\u62e9\u6a21\u578b',
  }
}
