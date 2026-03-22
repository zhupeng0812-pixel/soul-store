/**
 * @typedef {import('../types').DesktopRemoteInstanceModelBinding | import('../types').DesktopRemoteRuntimeModel} DesktopRemoteModelOption
 */

const GATEWAY_RUNTIME_PROVIDER_ALIAS = 'platform'

function normalizeModelName(value) {
  return String(value || '').trim()
}

function resolveRemoteModelGatewayPublishedName(model) {
  const config = model?.config
  if (!config || typeof config !== 'object') {
    return ''
  }
  return normalizeModelName(config.gateway_published_name)
}

/**
 * @param {DesktopRemoteModelOption[]} [models=[]]
 * @param {string | null | undefined} currentModelFullName
 * @returns {DesktopRemoteModelOption | null}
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
 * @param {DesktopRemoteModelOption | null | undefined} model
 * @returns {string}
 */
export function resolveRemoteModelSwitchTarget(model) {
  const gatewayPublishedName = resolveRemoteModelGatewayPublishedName(model)
  if (gatewayPublishedName) {
    return gatewayPublishedName
  }
  const normalizedFullName = normalizeModelName(model?.fullName)
  const gatewayPrefix = `${GATEWAY_RUNTIME_PROVIDER_ALIAS}/`
  if (normalizedFullName.toLowerCase().startsWith(gatewayPrefix)) {
    return normalizedFullName.slice(gatewayPrefix.length)
  }
  return normalizedFullName
}

function resolveRemoteModelRuntimeAlias(model) {
  const gatewayPublishedName = resolveRemoteModelGatewayPublishedName(model)
  if (gatewayPublishedName) {
    return gatewayPublishedName
  }
  const normalizedFullName = normalizeModelName(model?.fullName)
  const gatewayPrefix = `${GATEWAY_RUNTIME_PROVIDER_ALIAS}/`
  if (normalizedFullName.toLowerCase().startsWith(gatewayPrefix)) {
    return normalizedFullName.slice(gatewayPrefix.length)
  }
  return ''
}

/**
 * @param {DesktopRemoteModelOption[]} [models=[]]
 * @param {string | null | undefined} target
 * @returns {DesktopRemoteModelOption | null}
 */
export function findRemoteModelBindingByTarget(models = [], target) {
  const normalizedTarget = normalizeModelName(target).toLowerCase()
  if (!normalizedTarget || !Array.isArray(models)) {
    return null
  }

  const fullNameMatch =
    models.find((item) => normalizeModelName(item?.fullName).toLowerCase() === normalizedTarget) ||
    null
  if (fullNameMatch) {
    return fullNameMatch
  }

  const predicates = [
    (item) => resolveRemoteModelRuntimeAlias(item).toLowerCase() === normalizedTarget,
    (item) => normalizeModelName(item?.modelName).toLowerCase() === normalizedTarget,
    (item) => normalizeModelName(item?.displayName).toLowerCase() === normalizedTarget,
  ]

  for (const predicate of predicates) {
    const matches = models.filter(predicate)
    if (matches.length === 1) {
      return matches[0]
    }
  }

  return null
}

function parseRemoteModelSlashCommand(text) {
  const normalized = normalizeModelName(text)
  if (!normalized.startsWith('/')) return null

  const withoutSlash = normalized.slice(1).trim()
  const spaceIndex = withoutSlash.indexOf(' ')
  if (spaceIndex < 0) return null

  const commandName = withoutSlash.slice(0, spaceIndex).trim().toLowerCase()
  if (commandName !== 'model') return null

  const rawTarget = withoutSlash.slice(spaceIndex + 1).trim()
  if (!rawTarget) return null

  return { rawTarget }
}

/**
 * @param {string | null | undefined} text
 * @param {DesktopRemoteModelOption[]} [models=[]]
 * @returns {string | null}
 */
export function resolveRemoteModelSlashSelection(text, models = []) {
  const parsed = parseRemoteModelSlashCommand(text)
  if (!parsed) {
    return null
  }
  return findRemoteModelBindingByTarget(models, parsed.rawTarget)?.fullName || null
}

/**
 * @param {string | null | undefined} text
 * @param {string | null | undefined} modelFullName
 * @returns {string}
 */
export function rewriteRemoteModelSlashCommand(text, modelOrFullName) {
  const parsed = parseRemoteModelSlashCommand(text)
  const switchTarget =
    typeof modelOrFullName === 'string'
      ? resolveRemoteModelSwitchTarget({ fullName: modelOrFullName })
      : resolveRemoteModelSwitchTarget(modelOrFullName)
  if (!parsed || !switchTarget) {
    return String(text || '')
  }
  return `/model ${switchTarget}`
}

/**
 * @param {DesktopRemoteModelOption[]} [models=[]]
 * @returns {DesktopRemoteModelOption | null}
 */
export function resolveDefaultRemoteModelBinding(models = []) {
  if (!Array.isArray(models) || models.length === 0) {
    return null
  }

  return models.find((item) => Boolean(item?.isDefault)) || models[0] || null
}

/**
 * @param {DesktopRemoteModelOption | null | undefined} model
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
 * @param {DesktopRemoteModelOption | null | undefined} model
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
 *   remoteInstanceModels?: DesktopRemoteModelOption[],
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
