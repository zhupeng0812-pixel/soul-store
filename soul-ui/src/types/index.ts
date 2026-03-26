// 与 SoulStore Core Pydantic 模型对齐的 TS 类型

export interface LoginRequest {
  username: string
  password: string
}

export interface DingtalkConfig {
  enabled: boolean
  org_id?: string | null
  app_key: string
  redirect_uri: string
}

export interface DingtalkLoginOption {
  org_id: string
  org_name: string
}

export interface DingtalkLoginOptionsResponse {
  organizations: DingtalkLoginOption[]
}

export interface DingtalkDesktopLoginCompleteResponse {
  ok: boolean
  login_id: string
  status: string
  redirect: string
}

export interface TokenResponse {
  access_token: string
  refresh_token: string
  token_type: string
}

export type UserType = 'superadmin' | 'admin' | 'normal'

export interface UserInfo {
  id: string
  username: string
  display_name: string
  email: string | null
  phone?: string | null
  avatar?: string | null
  type: UserType
  org_id: string | null
  department_ids: string[]
  role_ids: string[]
  has_password?: boolean
  dingtalk_bound?: boolean
  dingtalk_sync_status?: string | null
}

// Soul
export interface SoulCreate {
  name: string
  owner_id?: string | null
  template_id?: string | null
  soul?: string
  identity?: string
  user?: string
  agents?: string
  bootstrap?: string
  tools?: string
  heartbeat?: string
  memory?: string
}

export interface SoulUpdate {
  name?: string
  soul?: string
  identity?: string
  user?: string
  agents?: string
  bootstrap?: string
  tools?: string
  heartbeat?: string
  memory?: string
}

export interface SoulResponse {
  id: string
  name: string
  version: number
  template_id: string | null
  soul: string
  identity: string
  user: string
  agents: string
  bootstrap: string
  tools: string
  heartbeat: string
  memory: string
  owner_id: string
  org_id: string | null
  visibility: string
  created_at: string
  updated_at: string
}

export interface SoulListResponse {
  id: string
  name: string
  version: number
  template_id: string | null
  owner_id: string
  owner_display_name?: string | null
  owner_username?: string | null
  owner_department_ids?: string[]
  owner_department_names?: string[]
  org_id: string | null
  created_at: string
  updated_at: string
}

export interface PaginatedSoulListResponse {
  total: number
  items: SoulListResponse[]
}

export interface SoulVersionResponse {
  id: string
  soul_id: string
  version: number
  soul: string
  identity: string
  user: string
  agents: string
  bootstrap: string
  tools: string
  heartbeat: string
  memory: string
  changed_by: string | null
  change_summary: string
  created_at: string
}

// Template
export interface TemplateCreate {
  name: string
  description?: string
  category?: string
  tags?: string[]
  icon?: string
  soul?: string
  identity?: string
  user?: string
  agents?: string
  bootstrap?: string
  tools?: string
  heartbeat?: string
}

export interface TemplateUpdate {
  name?: string
  description?: string
  category?: string
  tags?: string[]
  icon?: string
  soul?: string
  identity?: string
  user?: string
  agents?: string
  bootstrap?: string
  tools?: string
  heartbeat?: string
}

export interface TemplateResponse {
  id: string
  name: string
  description: string
  category: string
  tags: string[]
  icon: string
  is_builtin: boolean
  soul: string
  identity: string
  user: string
  agents: string
  bootstrap: string
  tools: string
  heartbeat: string
  usage_count: number
  author_id: string | null
  org_id: string | null
  created_at: string
  updated_at: string
}

export interface TemplateListResponse {
  id: string
  name: string
  description: string
  category: string
  tags: string[]
  icon: string
  is_builtin: boolean
  usage_count: number
  author_id: string | null
  org_id: string | null
  created_at: string
  updated_at: string
}

// Shell
export interface ShellCreate {
  name: string
  agent_type?: string
  source?: string
  provision?: Record<string, unknown>
  endpoints?: Record<string, unknown>
  network?: Record<string, unknown>
  capabilities?: Record<string, unknown>
  hardware?: Record<string, unknown>
}

export interface ShellResponse {
  id: string
  name: string
  shell_type: string
  agent_type: string
  source: string
  provision: Record<string, unknown>
  endpoints: Record<string, unknown>
  network: Record<string, unknown>
  capabilities: Record<string, unknown>
  hardware: Record<string, unknown>
  health: Record<string, unknown>
  org_id: string | null
  owner_id: string | null
  ecs_id: string | null
  soul_id: string | null
  created_at: string
  updated_at: string
}

export interface ShellListResponse {
  id: string
  name: string
  shell_type: string
  agent_type: string
  health: Record<string, unknown>
  org_id: string | null
  owner_id: string | null
  ecs_id: string | null
  soul_id: string | null
  created_at: string
  updated_at: string
}

export interface PaginatedShellListResponse {
  total: number
  items: ShellListResponse[]
}

export type ClientReleaseProduct = 'desktop' | 'mobile'
export type ClientReleaseChannel = 'stable' | 'beta' | 'internal'
export type ClientReleaseStatus = 'draft' | 'published' | 'archived'
export type ClientReleasePlatform = 'windows' | 'macos' | 'android' | 'ios'
export type ClientReleaseAssetRole = 'installer' | 'package' | 'store_link' | 'manifest' | 'blockmap'
export type ClientReleaseAssetDeliveryType = 'uploaded_file' | 'external_url'
export type ClientReleaseStorageBackend = 'local' | 'aliyun_oss' | 'external'
export type PublicDownloadStatus = 'ready' | 'beta' | 'coming_soon'

export interface ClientReleaseCreate {
  product: ClientReleaseProduct
  version: string
  build_number?: number | null
  channel: ClientReleaseChannel
  title?: string | null
  release_notes_markdown?: string | null
  upgrade_notes_markdown?: string | null
  force_update?: boolean
}

export interface ClientReleaseUpdate {
  product?: ClientReleaseProduct
  version?: string
  build_number?: number | null
  channel?: ClientReleaseChannel
  title?: string | null
  release_notes_markdown?: string | null
  upgrade_notes_markdown?: string | null
  force_update?: boolean
}

export interface ClientReleaseAssetResponse {
  id: string
  release_id: string
  platform: ClientReleasePlatform
  asset_role: ClientReleaseAssetRole
  delivery_type: ClientReleaseAssetDeliveryType
  is_primary: boolean
  is_public: boolean
  label: string | null
  original_file_name: string | null
  storage_backend: ClientReleaseStorageBackend
  external_url: string | null
  content_type: string | null
  file_size_bytes: number | null
  file_sha256: string | null
  sort_order: number
  note: string | null
  download_url: string | null
  created_at: string
  updated_at: string
}

export interface ClientReleaseResponse {
  id: string
  product: ClientReleaseProduct
  version: string
  build_number: number | null
  channel: ClientReleaseChannel
  status: ClientReleaseStatus
  title: string | null
  release_notes_markdown: string
  upgrade_notes_markdown: string
  force_update: boolean
  published_at: string | null
  created_by: string | null
  created_by_name: string | null
  updated_by: string | null
  updated_by_name: string | null
  asset_count: number
  assets: ClientReleaseAssetResponse[]
  created_at: string
  updated_at: string
}

export interface PublicClientDownloadItemResponse {
  product: ClientReleaseProduct
  platform: ClientReleasePlatform
  status: PublicDownloadStatus
  version: string | null
  build_number: number | null
  channel: ClientReleaseChannel | null
  label: string
  title: string | null
  note: string | null
  download_url: string | null
  published_at: string | null
  force_update: boolean
}

export interface PublicClientDownloadCatalogResponse {
  desktop: Record<string, PublicClientDownloadItemResponse>
  mobile: Record<string, PublicClientDownloadItemResponse>
}

export interface ClientUpdateCheckResponse {
  product: ClientReleaseProduct
  platform: ClientReleasePlatform
  channel: ClientReleaseChannel
  current_version: string | null
  current_build_number: number | null
  has_update: boolean
  latest_version: string | null
  latest_build_number: number | null
  published_at: string | null
  force_update: boolean
  upgrade_notes: string | null
  download_url: string | null
  download_page_url: string | null
}

// User
export interface UserCreate {
  username: string
  display_name?: string
  email?: string | null
  phone?: string | null
  password: string
  type?: UserType
  org_id?: string | null
  department_ids?: string[]
  role_ids?: string[]
}

export interface UserUpdate {
  display_name?: string
  email?: string | null
  phone?: string | null
  type?: UserType
  status?: string
  org_id?: string | null
  department_ids?: string[] | null
  role_ids?: string[] | null
}

export interface UserResponse {
  id: string
  username: string
  display_name: string
  email: string | null
  phone: string | null
  avatar: string | null
  type: UserType
  status: string
  org_id: string | null
  department_ids: string[]
  role_ids: string[]
  has_password: boolean
  last_login_at: string | null
  created_at: string
  updated_at: string
}

export interface UserListResponse {
  id: string
  username: string
  display_name: string
  type: UserType
  status: string
  org_id: string | null
  department_ids: string[]
  role_ids: string[]
  created_at: string
}

export interface PaginatedUserListResponse {
  total: number
  items: UserListResponse[]
}

export type UserResourceType = 'soul' | 'shell' | 'openclaw' | 'template' | 'skill'
export type UserResourceGroupType =
  | 'souls'
  | 'shells'
  | 'openclaw_instances'
  | 'templates'
  | 'skills'

export interface UserResourceSummary {
  id: string
  resource_type: UserResourceType
  name: string
  subtitle: string | null
  status: string | null
  created_at: string
  updated_at: string | null
  extra: Record<string, unknown>
}

export interface UserResourceGroupResponse {
  group_type: UserResourceGroupType
  label: string
  count: number
  items: UserResourceSummary[]
}

export interface UserResourceOverviewResponse {
  user: UserResponse
  groups: UserResourceGroupResponse[]
}

// Org & Department
export interface OrgResponse {
  id: string
  name: string
  logo: string | null
  owner_id: string | null
  plan: string
  settings: Record<string, unknown>
  created_at: string
  updated_at: string
}

export interface OrgListResponse {
  id: string
  name: string
  plan: string
  created_at: string
}

export interface DepartmentResponse {
  id: string
  org_id: string
  name: string
  parent_id: string | null
  sort_order: number
  leader_user_id: string | null
  created_at: string
  updated_at: string
}

export type DingtalkLoginPolicy = 'synced_only' | 'auto_create_within_org'

export interface OrgDingtalkConfigResponse {
  id: string
  org_id: string
  enabled: boolean
  app_key: string
  redirect_uri: string
  login_policy: DingtalkLoginPolicy
  corp_id: string | null
  has_secret: boolean
  app_secret_masked: string
  last_verified_at: string | null
  last_verified_result_json: Record<string, unknown>
  created_at: string
  updated_at: string
}

export interface OrgDingtalkConfigUpsert {
  enabled: boolean
  app_key: string
  app_secret?: string | null
  redirect_uri: string
  login_policy: DingtalkLoginPolicy
  corp_id?: string | null
}

export interface OrgOpenClawWebSearchConfigResponse {
  id: string
  org_id: string
  enabled: boolean
  provider: string
  has_api_key: boolean
  api_key_masked: string
  created_at: string
  updated_at: string
}

export interface OrgOpenClawWebSearchConfigUpsert {
  enabled: boolean
  provider: string
  api_key?: string | null
}

export interface DingtalkConfigVerifyResponse {
  ok: boolean
  detail: string
  corp_id: string | null
  checked_at: string
}

export interface DingtalkSyncJobResponse {
  id: string
  org_id: string
  trigger_mode: string
  status: string
  started_by: string | null
  started_at: string | null
  finished_at: string | null
  summary_json: Record<string, unknown>
  error_message: string | null
  created_at: string
  updated_at: string
}

// Role
export interface RoleResponse {
  id: string
  org_id: string | null
  name: string
  display_name: string
  description: string
  is_builtin: boolean
  permissions: string[]
  created_at: string
  updated_at: string
}

export interface RoleListResponse {
  id: string
  name: string
  display_name: string
  is_builtin: boolean
  org_id: string | null
  created_at: string
}

// Possession
export interface PossessionListResponse {
  id: string
  soul_id: string
  shell_id: string
  created_at: string
}

// ApiKey
export interface ApiKeyListResponse {
  id: string
  name: string
  key_prefix: string
  last_used_at?: string | null
  created_at: string
}

export interface ApiKeyCreateResponse {
  id: string
  name: string
  key: string
  key_prefix: string
  permissions: string[]
  created_at: string
}

export type OpenClawImageSourceType = 'registry' | 'uploaded_archive' | 'remote_archive'

export interface OpenClawImageResponse {
  id: string
  org_id: string | null
  name: string
  source_type: OpenClawImageSourceType
  image_ref: string
  archive_url: string | null
  original_file_name: string | null
  stored_path: string | null
  file_size_bytes: number | null
  file_sha256: string | null
  note: string | null
  uploaded_by: string | null
  uploaded_by_name: string | null
  is_builtin: boolean
  enabled: boolean
  instance_count: number
  created_at: string
  updated_at: string
}

// OpenClaw Instance
export interface OpenClawInstanceCreate {
  name: string
  source?: 'platform' | 'local_manual'
  ecs_id?: string
  soul_id?: string | null
  image_id?: string | null
  llm_access_mode?: 'gateway' | 'direct'
  model_provider?: string
  model_name?: string
  api_key?: string
  browser_enabled?: boolean
  kimi_web_search_enabled?: boolean
}

export interface OpenClawInstanceUpdate {
  name?: string
  soul_id?: string | null
  image_id?: string | null
  llm_access_mode?: 'gateway' | 'direct'
  model_provider?: string
  model_name?: string
  api_key?: string
  browser_enabled?: boolean
  kimi_web_search_enabled?: boolean
}

export interface OpenClawInstanceResponse {
  id: string
  name: string
  shell_type: string
  agent_type: string
  source: string
  provision: Record<string, unknown>
  endpoints: Record<string, unknown>
  network: Record<string, unknown>
  capabilities: Record<string, unknown>
  hardware: Record<string, unknown>
  health: Record<string, unknown>
  org_id: string | null
  owner_id: string | null
  ecs_id: string | null
  soul_id: string | null
  created_at: string
  updated_at: string
  gateway_token: string | null
  bridge_token: string | null
  image_id: string | null
  image_name: string | null
  image_source_type: OpenClawImageSourceType | null
  image_ref: string | null
  llm_access_mode: 'gateway' | 'direct'
  llm_client_key_id: string | null
  llm_last_synced_at: string | null
  llm_sync_error: string | null
  model_provider: string | null
  model_name: string | null
  deploy_status: string
  deployed_at: string | null
  bridge_connected: boolean
  platform_os?: string | null
  chat_ready?: boolean
  chat_ready_blockers?: string[]
  soul_agent_status?: string | null
  soul_agent_last_sync?: string | null
  soul_agent_container_name?: string | null
}

export interface OpenClawInstanceListResponse {
  id: string
  name: string
  shell_type: string
  agent_type: string
  health: Record<string, unknown>
  org_id: string | null
  owner_id: string | null
  ecs_id: string | null
  soul_id: string | null
  created_at: string
  updated_at: string
  image_id: string | null
  image_name: string | null
  image_source_type: OpenClawImageSourceType | null
  image_ref: string | null
  llm_access_mode: 'gateway' | 'direct'
  llm_client_key_id: string | null
  deploy_status: string
  bridge_connected: boolean
  model_provider: string | null
  model_name: string | null
  platform_os?: string | null
  chat_ready?: boolean
  chat_ready_blockers?: string[]
}

export interface PaginatedOpenClawInstanceListResponse {
  total: number
  items: OpenClawInstanceListResponse[]
}

export type OpenClawJsonConfigMode = 'generated' | 'manual'

export interface OpenClawFeishuChannelConfig {
  enabled: boolean
  app_id: string
  app_secret: string
  bot_name: string | null
  domain: string | null
  connection_mode: 'websocket' | 'webhook'
  verification_token: string | null
  encrypt_key: string | null
  dm_policy: 'pairing' | 'allowlist' | 'open' | 'disabled'
  allow_from: string[]
  group_policy: 'open' | 'allowlist' | 'disabled'
  group_allow_from: string[]
}

export interface OpenClawDiscordChannelConfig {
  enabled: boolean
  token: string
  dm_policy: 'open' | 'allowlist' | 'disabled'
  allow_from: string[]
  group_mode: 'open' | 'disabled'
  require_mention: boolean
}

export interface OpenClawDingtalkChannelConfig {
  enabled: boolean
  client_id: string
  client_secret: string
  dm_policy: 'open' | 'pairing' | 'allowlist'
  allow_from: string[]
  group_policy: 'open' | 'allowlist'
  separate_session_by_conversation: boolean
  shared_memory_across_conversations: boolean
  enable_media_upload: boolean
  system_prompt: string
  async_mode: boolean
  ack_text: string
  session_timeout_ms: number
}

export interface OpenClawChannelSettings {
  feishu: OpenClawFeishuChannelConfig
  discord: OpenClawDiscordChannelConfig
  dingtalk: OpenClawDingtalkChannelConfig
}

export interface OpenClawChannelSettingsResponse extends OpenClawChannelSettings {
  remote_synced: boolean
  remote_sync_error: string | null
  remote_path: string | null
  runtime_applied: boolean
  runtime_apply_action: string | null
  runtime_apply_error: string | null
}

export interface OpenClawJsonConfigResponse {
  mode: OpenClawJsonConfigMode
  generated_config: Record<string, unknown>
  manual_config: Record<string, unknown> | null
  effective_config: Record<string, unknown>
  remote_synced: boolean
  remote_sync_error: string | null
  remote_path: string | null
  runtime_applied: boolean
  runtime_apply_action: string | null
  runtime_apply_error: string | null
}

// Chat
export interface ChatAttachment {
  type: 'image' | 'file'
  path: string
  name: string
  size: number
  mime_type?: string | null
}

export interface ChatSendRequest {
  instance_id: string
  message: string
  session_key?: string
  model?: string
  thinking?: string
  reasoning_level?: 'on' | 'off' | 'stream'
  verbose_level?: 'off' | 'on' | 'full'
  attachments?: ChatAttachment[]
}

export interface ChatSendResponse {
  message_id: string
  session_key: string
}

export interface ChatMessageResponse {
  id: string
  instance_id: string
  session_key: string
  role: string
  content: string | null
  metadata_json: Record<string, unknown> | null
  run_id: string | null
  parent_message_id: string | null
  created_at: string
  attachments?: ChatAttachment[]
}

export interface ChatSessionResponse {
  session_key: string
  instance_id: string
  owner_id?: string | null
  model?: string | null
  message_count: number
  last_message_at: string | null
  first_message: string | null
  title: string | null
  total_tokens: number
}

export interface ChatStatusEventPayload {
  instanceId?: string
  sessionKey?: string
  runId?: string | null
  phase: string
  source?: string | null
  rawPhase?: string | null
  message?: string | null
  toolName?: string | null
  isError?: boolean | null
  seq?: number | null
  ts?: number | null
}

export interface ChatToolEventPayload {
  instanceId?: string
  sessionKey?: string
  runId?: string | null
  toolCallId: string
  toolName?: string | null
  phase: string
  isError?: boolean | null
  args?: unknown
  argsSummary?: string | null
  result?: unknown
  partialResult?: unknown
  resultSummary?: string | null
  meta?: Record<string, unknown> | null
  seq?: number | null
  ts?: number | null
}

export interface ChatReasoningEventPayload {
  instanceId?: string
  sessionKey?: string
  runId?: string | null
  phase: string
  text?: string | null
  delta?: string | null
  seq?: number | null
  ts?: number | null
}

// Sync
export interface SyncStatusResponse {
  status?: string
  local_version?: number
  remote_version?: number
  has_update?: boolean
}

// ECS
export interface EcsSshConfig {
  host: string
  port?: number
  username: string
  auth_type: 'password' | 'key'
  password?: string
  private_key?: string
  passphrase?: string
}

export interface EcsCreate {
  name: string
  description?: string
  provider: string
  region?: string
  instance_id?: string
  instance_type?: string
  image_id?: string
  network?: Record<string, unknown>
  hardware?: Record<string, unknown>
  ssh: EcsSshConfig
  tags?: string[]
}

export interface EcsUpdate {
  name?: string
  description?: string
  region?: string
  instance_id?: string
  instance_type?: string
  image_id?: string
  network?: Record<string, unknown>
  hardware?: Record<string, unknown>
  ssh?: EcsSshConfig
  tags?: string[]
  status?: string
}

export interface EcsResponse {
  id: string
  name: string
  description: string | null
  provider: string
  region: string | null
  instance_id: string | null
  instance_type: string | null
  image_id: string | null
  network: Record<string, unknown> | null
  hardware: Record<string, unknown> | null
  ssh: { host: string; port: number; username: string; auth_type: string }
  status: string
  shell_id: string | null
  org_id: string | null
  owner_id: string
  tags: string[]
  created_at: string
  updated_at: string
}

export interface EcsListResponse {
  id: string
  name: string
  provider: string
  region: string | null
  status: string
  shell_id: string | null
  tags: string[] | null
  network: Record<string, unknown> | null
  created_at: string
  updated_at: string
}

export interface SshTestResult {
  success: boolean
  message: string
  server_info?: { hostname: string; os: string; kernel: string; uptime: string }
}

export interface SshExecRequest {
  command: string
  timeout?: number
  working_directory?: string
}

export interface SshExecResponse {
  exit_code: number
  stdout: string
  stderr: string
  duration_ms: number
}

// Deploy Log
export interface DeployLogResponse {
  id: string
  action: 'deploy' | 'stop' | 'restart'
  status: 'running' | 'success' | 'failed'
  log_text: string | null
  started_at: string
  finished_at: string | null
}

// ── Phase 9: Model Management ──────────────────────────

export interface ModelProviderCreate {
  name: string
  display_name: string
  api_type: string
  base_url: string
  api_key?: string
  enabled?: boolean
  config?: Record<string, any>
}

export interface ModelCreate {
  model_id: string
  display_name: string
  description?: string
  reasoning?: boolean
  input_modalities?: string[]
  output_modalities?: string[]
  context_window?: number
  max_tokens?: number
  cost_input?: number
  cost_output?: number
  cost_cache_read?: number
  cost_cache_write?: number
  enabled?: boolean
  sort_order?: number
  config?: Record<string, any>
}

export interface ModelResponse {
  id: string
  provider_id: string
  provider: { id: string; name: string; display_name: string } | null
  model_id: string
  display_name: string
  description: string | null
  full_name: string
  reasoning: boolean
  input_modalities: string[]
  output_modalities: string[]
  context_window: number | null
  max_tokens: number | null
  cost_input: number | null
  cost_output: number | null
  cost_cache_read: number | null
  cost_cache_write: number | null
  enabled: boolean
  sort_order: number
  config: Record<string, any>
  created_at: string
  updated_at: string
}

export interface InstanceModelItem {
  model_id: string
  is_default: boolean
  api_key?: string | null
  config?: Record<string, any>
}

export interface InstanceModelResponse {
  id: string
  model: ModelResponse | null
  is_default: boolean
  has_api_key: boolean
  config: Record<string, any>
  sort_order: number
}

export interface TestResult {
  success: boolean
  latency_ms: number
  first_token_ms: number | null
  message: string
  response_preview: string | null
  error: { code: string; detail: string } | null
  tested_at: string
}

export interface PlaygroundSessionCreate {
  model_id: string
  title?: string
  params?: Record<string, any>
}

export interface PlaygroundSessionResponse {
  id: string
  user_id: string
  model: ModelResponse | null
  title: string | null
  params: Record<string, any>
  message_count: number
  created_at: string
  updated_at: string
}

export interface PlaygroundMessageResponse {
  id: string
  session_id: string
  role: string
  content: string | null
  token_input: number | null
  token_output: number | null
  latency_ms: number | null
  first_token_ms: number | null
  error: string | null
  cost_usd: number | null
  created_at: string
}

// ── Phase 9 Extras ───────────────────────────────────────

export interface ModelProviderResponse {
  id: string
  org_id: string | null
  name: string
  display_name: string
  api_type: string
  base_url: string
  has_api_key: boolean
  is_builtin: boolean
  enabled: boolean
  model_count: number
  config: Record<string, any>
  last_check_at: string | null
  last_check_ok: boolean | null
  created_at: string
  updated_at: string
}

export interface ProviderHealthLog {
  id: string
  provider_id: string
  success: boolean
  latency_ms: number | null
  error: string | null
  checked_at: string
}

export interface ProbeAllResult {
  probed: number
  ok: number
  fail: number
}

// Graph Visualization
export interface GraphNode {
  id: string
  type: string
  label: string
  data: Record<string, any>
}

export interface GraphEdge {
  id: string
  source: string
  target: string
  type: string
}

export interface GraphResponse {
  nodes: GraphNode[]
  edges: GraphEdge[]
}

export interface SystemPromptTemplate {
  id: string
  name: string
  content: string
  org_id: string | null
  created_by: string | null
  created_at: string
  updated_at: string
}
