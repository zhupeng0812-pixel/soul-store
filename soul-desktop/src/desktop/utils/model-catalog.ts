import type {
  DesktopModelConfig,
  DesktopModelProvider,
  DesktopResolvedModelConfig,
  DesktopSettings,
} from '../types'

export function listEnabledProviders(settings: DesktopSettings | null | undefined): DesktopModelProvider[] {
  return (settings?.modelProviders || []).filter((provider) => provider.enabled !== false)
}

export function listEnabledModels(settings: DesktopSettings | null | undefined): DesktopModelConfig[] {
  return (settings?.models || []).filter((model) => model.enabled !== false)
}

export function resolveModelConfig(
  settings: DesktopSettings | null | undefined,
  modelId: string | null | undefined,
): DesktopResolvedModelConfig | null {
  if (!settings || !modelId) return null
  const model = settings.models.find((item) => item.modelId === modelId)
  if (!model) return null
  const provider = settings.modelProviders.find((item) => item.providerId === model.providerId)
  if (!provider) return null
  return {
    provider,
    model,
  }
}

export function buildModelOptions(settings: DesktopSettings | null | undefined) {
  return listEnabledProviders(settings)
    .map((provider) => {
      const models = listEnabledModels(settings)
        .filter((model) => model.providerId === provider.providerId)
        .sort((a, b) => {
          if (a.sortOrder !== b.sortOrder) return a.sortOrder - b.sortOrder
          return a.displayName.localeCompare(b.displayName)
        })

      return {
        type: 'group' as const,
        key: provider.providerId,
        label: provider.displayName,
        children: models.map((model) => ({
          label: `${model.displayName} · ${model.name}`,
          value: model.modelId,
        })),
      }
    })
    .filter((item) => item.children.length > 0)
}

export function getFirstAvailableModelId(settings: DesktopSettings | null | undefined): string {
  return listEnabledModels(settings)[0]?.modelId || ''
}
