import { apiClient } from './client'
import type { UserQuotaSummary } from './monitoring'

export interface LLMClientKeyResponse {
  id: string
  user_id: string
  org_id: string | null
  name: string
  key_prefix: string
  status: string
  is_default: boolean
  source_type: string
  notes: string | null
  expires_at: string | null
  revoked_at: string | null
  last_used_at: string | null
  allowed_endpoints: string[]
  allowed_models: string[]
  metadata_json: Record<string, unknown>
  created_at: string
  updated_at: string
}

export interface LLMClientKeyCreateResponse extends LLMClientKeyResponse {
  key: string
}

export interface LLMGatewayPublishedModel {
  published_name: string
  litellm_model: string
  provider_name: string | null
  model_id: string | null
  display_name: string | null
  source: string
}

export interface LLMGatewayAccessInfoResponse {
  base_url: string
  default_key_id: string
  default_key_prefix: string
  supported_endpoints: string[]
  models: LLMGatewayPublishedModel[]
  quota_summary: UserQuotaSummary
}

export interface LLMGatewayRequestResponse {
  id: string
  request_id: string
  org_id: string | null
  user_id: string | null
  client_key_id: string | null
  route_id: string | null
  instance_id: string | null
  provider_id: string | null
  model_id: string | null
  session_key: string | null
  run_id: string | null
  source_type: string
  endpoint: string
  http_method: string
  model_requested: string | null
  model_published: string | null
  litellm_model: string | null
  provider_name: string | null
  stream: boolean
  upstream_request_id: string | null
  response_status_code: number | null
  upstream_status_code: number | null
  latency_ms: number | null
  record_status: string
  error_type: string | null
  error_message: string | null
  prompt_tokens: number
  completion_tokens: number
  total_tokens: number
  usage_payload_raw: Record<string, unknown> | null
  created_at: string
  updated_at: string
}

export interface LLMModelRouteResponse {
  id: string
  org_id: string | null
  provider_id: string | null
  model_id: string | null
  published_name: string
  litellm_model: string
  provider_name_snapshot: string | null
  model_name_snapshot: string | null
  enabled: boolean
  notes: string | null
  config: Record<string, unknown>
  created_at: string
  updated_at: string
}

export interface LLMModelRouteCreate {
  provider_id?: string | null
  model_id?: string | null
  published_name?: string | null
  litellm_model?: string | null
  enabled?: boolean
  notes?: string | null
  config?: Record<string, unknown>
}

export interface LLMModelRouteUpdate {
  published_name?: string | null
  litellm_model?: string | null
  enabled?: boolean | null
  notes?: string | null
  config?: Record<string, unknown> | null
}

export const listMyLLMClientKeys = () =>
  apiClient.get<LLMClientKeyResponse[]>('/api/v1/llm-client-keys').then(r => r.data)

export const createLLMClientKey = (body: {
  name: string
  notes?: string
  allowed_models?: string[]
  expires_at?: string | null
}) =>
  apiClient.post<LLMClientKeyCreateResponse>('/api/v1/llm-client-keys', body).then(r => r.data)

export const rotateLLMClientKey = (keyId: string) =>
  apiClient.post<LLMClientKeyCreateResponse>(`/api/v1/llm-client-keys/${keyId}/rotate`).then(r => r.data)

export const revokeLLMClientKey = (keyId: string) =>
  apiClient.delete(`/api/v1/llm-client-keys/${keyId}`).then(r => r.data)

export const getLLMGatewayAccessInfo = () =>
  apiClient.get<LLMGatewayAccessInfoResponse>('/api/v1/llm-client-keys/access-info').then(r => r.data)

export const listUserLLMClientKeys = (userId: string) =>
  apiClient.get<LLMClientKeyResponse[]>(`/api/v1/llm-client-keys/users/${userId}`).then(r => r.data)

export const listLLMModelRoutes = () =>
  apiClient.get<LLMModelRouteResponse[]>('/api/v1/llm-model-routes').then(r => r.data)

export const createLLMModelRoute = (body: LLMModelRouteCreate) =>
  apiClient.post<LLMModelRouteResponse>('/api/v1/llm-model-routes', body).then(r => r.data)

export const updateLLMModelRoute = (routeId: string, body: LLMModelRouteUpdate) =>
  apiClient.put<LLMModelRouteResponse>(`/api/v1/llm-model-routes/${routeId}`, body).then(r => r.data)

export const deleteLLMModelRoute = (routeId: string) =>
  apiClient.delete(`/api/v1/llm-model-routes/${routeId}`).then(r => r.data)

export const listLLMGatewayRequests = (params?: {
  limit?: number
  user_id?: string
  client_key_id?: string
  source_type?: string
  instance_id?: string
}) =>
  apiClient.get<LLMGatewayRequestResponse[]>('/api/v1/llm-gateway/requests', { params }).then(r => r.data)
