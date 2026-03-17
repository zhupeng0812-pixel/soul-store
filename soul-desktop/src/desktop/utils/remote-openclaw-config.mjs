function cloneJsonObject(value) {
  if (!value || typeof value !== 'object' || Array.isArray(value)) {
    return {}
  }
  return JSON.parse(JSON.stringify(value))
}

function toNullableString(value) {
  if (value == null) return null
  const normalized = String(value).trim()
  return normalized || null
}

export function normalizeRemoteOpenClawConfigResponse(payload = {}) {
  return {
    mode: payload?.mode === 'manual' ? 'manual' : 'generated',
    generated_config: cloneJsonObject(payload?.generated_config),
    manual_config:
      payload?.manual_config && typeof payload.manual_config === 'object' && !Array.isArray(payload.manual_config)
        ? cloneJsonObject(payload.manual_config)
        : null,
    effective_config: cloneJsonObject(payload?.effective_config),
    remote_synced: Boolean(payload?.remote_synced),
    remote_sync_error: toNullableString(payload?.remote_sync_error),
    remote_path: toNullableString(payload?.remote_path),
    runtime_applied: Boolean(payload?.runtime_applied),
    runtime_apply_action: toNullableString(payload?.runtime_apply_action),
    runtime_apply_error: toNullableString(payload?.runtime_apply_error),
  }
}
