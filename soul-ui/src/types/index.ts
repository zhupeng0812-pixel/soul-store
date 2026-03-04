// 与 SoulStore Core Pydantic 模型对齐的 TS 类型

export interface LoginRequest {
  username: string
  password: string
}

export interface TokenResponse {
  access_token: string
  refresh_token: string
  token_type: string
}

export interface UserInfo {
  id: string
  username: string
  display_name: string
  email: string | null
  phone?: string | null
  avatar?: string | null
  type: string
  org_id: string | null
  department_ids: string[]
  role_ids: string[]
}

// Soul
export interface SoulCreate {
  name: string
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
  created_at: string
  updated_at: string
}

export interface SoulListResponse {
  id: string
  name: string
  version: number
  template_id: string | null
  owner_id: string
  org_id: string | null
  created_at: string
  updated_at: string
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
  org_id?: string | null
}

export interface ShellResponse {
  id: string
  name: string
  agent_type: string
  source: string
  provision: Record<string, unknown>
  endpoints: Record<string, unknown>
  network: Record<string, unknown>
  capabilities: Record<string, unknown>
  hardware: Record<string, unknown>
  health: Record<string, unknown>
  org_id: string | null
  created_at: string
  updated_at: string
}

export interface ShellListResponse {
  id: string
  name: string
  agent_type: string
  health: Record<string, unknown>
  org_id: string | null
  created_at: string
  updated_at: string
}

// User
export interface UserCreate {
  username: string
  display_name?: string
  email?: string | null
  phone?: string | null
  password: string
  type?: string
  org_id?: string | null
  department_ids?: string[]
  role_ids?: string[]
}

export interface UserUpdate {
  display_name?: string
  email?: string | null
  phone?: string | null
  type?: string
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
  type: string
  status: string
  org_id: string | null
  department_ids: string[]
  role_ids: string[]
  last_login_at: string | null
  created_at: string
  updated_at: string
}

export interface UserListResponse {
  id: string
  username: string
  display_name: string
  type: string
  status: string
  org_id: string | null
  department_ids: string[]
  role_ids: string[]
  created_at: string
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
  prefix: string
  created_at: string
}

export interface ApiKeyCreateResponse {
  id: string
  name: string
  key: string
  prefix: string
  created_at: string
}

// OpenClaw Instance
export interface OpenClawInstanceCreate {
  name: string
  ecs_id: string
  soul_id?: string | null
  org_id?: string | null
  model_provider?: string
  model_name?: string
  api_key?: string
}

export interface OpenClawInstanceUpdate {
  name?: string
  soul_id?: string | null
  model_provider?: string
  model_name?: string
  api_key?: string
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
  ecs_id: string | null
  soul_id: string | null
  created_at: string
  updated_at: string
  gateway_token: string | null
  bridge_token: string | null
  model_provider: string | null
  model_name: string | null
  deploy_status: string
  deployed_at: string | null
  bridge_connected: boolean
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
  ecs_id: string | null
  soul_id: string | null
  created_at: string
  updated_at: string
  deploy_status: string
  bridge_connected: boolean
  model_provider: string | null
  model_name: string | null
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
  message_count: number
  last_message_at: string | null
  first_message: string | null
  title: string | null
  total_tokens: number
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
