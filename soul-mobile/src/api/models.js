import apiClient from './client';

function normalizeInstanceModelBinding(item) {
  return {
    id: item.id,
    modelId: item.model?.id || '',
    providerId: item.model?.provider_id || null,
    providerName: item.model?.provider?.name || null,
    providerDisplayName: item.model?.provider?.display_name || null,
    modelName: item.model?.model_id || '',
    displayName: item.model?.display_name || item.model?.model_id || 'Unknown model',
    fullName: item.model?.full_name || item.model?.model_id || '',
    inputModalities: Array.isArray(item.model?.input_modalities)
      ? item.model.input_modalities
      : ['text'],
    config: item.config && typeof item.config === 'object' ? item.config : {},
    isDefault: Boolean(item.is_default),
    sortOrder: Number(item.sort_order || 0),
  };
}

export async function listInstanceModels(instanceId) {
  const { data } = await apiClient.get(`/models/instances/${instanceId}/models`);
  return Array.isArray(data) ? data.map(normalizeInstanceModelBinding) : [];
}
