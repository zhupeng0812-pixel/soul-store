import type { UserInfo } from '../types'

export type DesktopWorkspaceType = 'local_temp' | 'local_shell' | 'remote_shell'
export type DesktopShellBindingType = 'none' | 'local' | 'remote'
export type DesktopWorkbenchMode = 'chat' | 'split' | 'file'
export type DesktopSessionMode = 'ask' | 'plan' | 'agent'
export type DesktopRunOrigin = 'local' | 'remote'
export type DesktopModelApiType = 'openai_compatible' | 'ollama'
export type DesktopRunState =
  | 'created'
  | 'planning'
  | 'tool_pending'
  | 'waiting_for_approval'
  | 'running'
  | 'completed'
  | 'failed'
  | 'cancelled'
export type DesktopMessageRole = 'user' | 'assistant' | 'system'
export type DesktopMessageStatus = 'streaming' | 'completed' | 'failed'
export type DesktopArtifactType = 'file' | 'summary' | 'handoff' | 'note'
export type DesktopStorageKind = 'local' | 'remote' | 'cache'
export type DesktopSensitiveActionStatus =
  | 'pending'
  | 'approved'
  | 'rejected'
  | 'running'
  | 'completed'
  | 'failed'
export type DesktopRuntimeEventType =
  | 'run.created'
  | 'run.state_changed'
  | 'run.mode_selected'
  | 'run.planning_started'
  | 'run.plan_ready'
  | 'step.started'
  | 'step.completed'
  | 'message.delta'
  | 'message.completed'
  | 'tool.proposed'
  | 'tool.approved'
  | 'tool.rejected'
  | 'tool.started'
  | 'tool.completed'
  | 'tool.failed'
  | 'artifact.created'
  | 'run.completed'
  | 'run.failed'
export type DesktopCloudConnectionStatus = 'disconnected' | 'connected' | 'refreshing' | 'error'
export type DesktopRemoteInstanceRequestStatus =
  | 'pending_review'
  | 'approved'
  | 'rejected'
  | 'provisioning'
  | 'fulfilled'
  | 'failed'
  | 'cancelled'

export interface DesktopWorkspace {
  workspaceId: string
  name: string
  workspaceType: DesktopWorkspaceType
  shellBindingType: DesktopShellBindingType
  shellName: string | null
  shellDescription: string
  memoryPolicy: string
  localRootPath: string | null
  remoteInstanceId: string | null
  remoteRootPath: string
  serverOrigin: string
  accountId: string
  materialRoot: string
  outputRoot: string
  favorite: boolean
  primary: boolean
  lastOpenedAt: string
  createdAt: string
  updatedAt: string
}

export interface DesktopShellBinding {
  bindingId: string
  bindingType: DesktopShellBindingType
  shellName: string
  shellIdentityRef: string
  memoryPolicy: string
  orgId: string | null
}

export interface DesktopModelProvider {
  providerId: string
  name: string
  displayName: string
  apiType: DesktopModelApiType
  baseUrl: string
  apiKeyRef: string
  enabled: boolean
  config?: Record<string, unknown>
}

export interface DesktopModelConfig {
  modelId: string
  providerId: string
  name: string
  displayName: string
  description: string
  supportsTools: boolean
  temperature?: number
  maxTokens?: number | null
  enabled: boolean
  sortOrder: number
  config?: Record<string, unknown>
}

export interface DesktopResolvedModelConfig {
  provider: DesktopModelProvider
  model: DesktopModelConfig
}

export interface DesktopWorkspaceLayoutPreferences {
  lastWorkbenchMode: DesktopWorkbenchMode | null
  collaborateSidebarWidth: number | null
  fileSidebarWidth: number | null
  workbenchSplitRatio: number | null
}

export interface DesktopSettings {
  onboardingCompleted: boolean
  uiScale: number
  locale: string
  theme: string
  themePreset: string
  defaultWorkspaceType: DesktopWorkspaceType
  account: {
    serverUrl: string
  }
  workspace: {
    reopenLastWorkspaceOnLaunch: boolean
    restoreTabsOnLaunch: boolean
    confirmBeforeDiscardingChanges: boolean
    showHiddenFiles?: boolean
  } & DesktopWorkspaceLayoutPreferences
  modelProviders: DesktopModelProvider[]
  models: DesktopModelConfig[]
}

export interface DesktopFileEntry {
  key: string
  name: string
  relativePath: string
  isDir: boolean
  size: number
  updatedAt: string
  previewKind: string
}

export interface DesktopRemoteDirectoryCatalog {
  workspaceId: string
  remoteInstanceId: string
  relativePath: string
  items: DesktopFileEntry[]
  fingerprint: string
  dirty: boolean
  lastRemoteSyncedAt: string | null
  lastAccessedAt: string | null
}

export interface DesktopFileContent {
  kind: string
  size: number
  content?: string
  dataUrl?: string
  mimeType?: string
  contentType?: string | null
  absolutePath?: string
  updatedAt?: string | null
  versionToken?: string | null
  previewState?: 'ready' | 'too_large'
  previewMessage?: string
}

export interface DesktopRemoteFileWriteOptions {
  baseVersionToken?: string | null
  force?: boolean
  captureConflict?: boolean
}

export interface DesktopRemoteFileWriteSuccess {
  ok: true
  path?: string
  size?: number
  updatedAt?: string | null
  versionToken?: string | null
}

export interface DesktopRemoteFileWriteConflict {
  ok: false
  conflict: true
  detail: string
  errorCode: string
  currentVersionToken: string | null
  remoteUpdatedAt: string | null
  remoteSize: number | null
  canForce: boolean
}

export type DesktopRemoteFileWriteResult =
  | DesktopRemoteFileWriteSuccess
  | DesktopRemoteFileWriteConflict

export interface DesktopEditorTab {
  filePath: string
  title: string
  kind: string
  draft: string
  savedContent: string
  dirty: boolean
  absolutePath: string | null
  updatedAt: string
}

export interface DesktopWorkspaceViewState {
  workspaceId: string
  selectedFile: string | null
  expandedKeys: string[]
  openTabs: string[]
  activeTab: string | null
  lastSessionId: string | null
  chatComposerDraft: string | null
  lastWorkbenchMode: DesktopWorkbenchMode | null
  workspaceSidebarCollapsed: boolean | null
  fileSidebarCollapsed: boolean | null
  collaborateSidebarWidth: number | null
  fileSidebarWidth: number | null
  workbenchSplitRatio: number | null
  preferredRemoteModel: string | null
  filePreviewMode: 'file' | 'browser'
  lastBrowserUrl: string | null
  lastBrowserTitle: string | null
  updatedAt: string
}

export interface DesktopSession {
  sessionId: string
  workspaceId: string
  backendSessionKey: string | null
  title: string
  mode: DesktopSessionMode
  modelId: string | null
  modelProfileId?: string | null
  contextRefs: string[]
  remoteWorkspaceScopeKey?: string | null
  remoteSummaryFingerprint?: string | null
  lastRemoteSummarySyncedAt?: string | null
  lastRemoteMessagesSyncedAt?: string | null
  remoteCacheStatus?: 'fresh' | 'warm' | 'dirty' | 'error'
  createdAt: string
  updatedAt: string
}

export interface DesktopMessage {
  messageId: string
  sessionId: string
  runId: string | null
  role: DesktopMessageRole
  origin: DesktopRunOrigin
  content: string
  status: DesktopMessageStatus
  attachments: Array<{
    type: 'image' | 'file'
    name: string
    path: string
    size: number
    mimeType?: string | null
  }>
  createdAt: string
  updatedAt: string
}

export interface DesktopRun {
  runId: string
  sessionId: string
  workspaceId: string
  origin: DesktopRunOrigin
  mode: DesktopSessionMode
  state: DesktopRunState
  lastEventId: string | null
  resumeRef: string | null
  latestSummary: string
  createdAt: string
  updatedAt: string
}

export interface DesktopRuntimeEvent {
  eventId: string
  runId: string
  sessionId: string
  workspaceId: string
  origin: DesktopRunOrigin
  type: DesktopRuntimeEventType
  payload: Record<string, unknown>
  createdAt: string
}

export interface DesktopArtifact {
  artifactId: string
  workspaceId: string
  sessionId: string | null
  runId: string | null
  artifactType: DesktopArtifactType
  storageKind: DesktopStorageKind
  pathOrRef: string
  title: string
  createdAt: string
}

export interface DesktopSensitiveAction {
  actionId: string
  workspaceId: string
  sessionId: string | null
  runId: string | null
  scope: DesktopRunOrigin
  actionType: string
  summary: string
  target: string
  status: DesktopSensitiveActionStatus
  createdAt: string
  updatedAt: string
}

export interface DesktopLocalRuntimeTestResult {
  ok: boolean
  providerType: string
  detail: string
}

export interface DesktopCloudSession {
  loggedIn: boolean
  serverUrl: string
  status: DesktopCloudConnectionStatus
  user: UserInfo | null
}

export interface DesktopDingtalkConfig {
  enabled: boolean
  orgId?: string | null
  appKey: string
  redirectUri: string
}

export interface DesktopDingtalkLoginOption {
  orgId: string
  orgName: string
}

export interface DesktopDingtalkDesktopLoginStart {
  mode: 'desktop' | 'legacy'
  loginId: string | null
  orgId?: string | null
  appKey: string
  redirectUri: string
  state: string | null
  pollToken: string | null
  redirect: string
  authUrl: string | null
  expiresAt: string | null
}

export interface DesktopDingtalkDesktopLoginStatus {
  loginId: string
  orgId?: string | null
  status: string
  redirect: string
  expiresAt: string
  authorizedAt?: string | null
  exchangedAt?: string | null
  errorMessage?: string | null
}

export interface DesktopDingtalkDocsAuthorizationStatus {
  capabilitySet: string[]
  status: string
  authRequestId: string | null
  authorizationId?: string | null
  expiresAt: string | null
  grantedAt?: string | null
  updatedAt?: string | null
}

export interface DesktopDingtalkDocsAuthorizationRequest {
  authRequestId: string
  capabilitySet: string[]
  status: string
  authUrl: string
  expiresAt: string | null
  requestedAt: string | null
  completedAt?: string | null
  authorizationId?: string | null
  errorMessage?: string | null
}

export interface DesktopDingtalkDocsResource {
  resourceId: string
  authorizationStatus: string
  mode: string
  resource: {
    nodeId: string
    workspaceId: string
    name: string
    type?: string | null
    category?: string | null
    extension?: string | null
    url?: string | null
    hasChildren?: boolean
    size?: number | null
    createTime?: string | null
    modifiedTime?: string | null
  } | null
}

export interface DesktopDingtalkDocsFolder {
  authorizationStatus: string
  mode: string
  folder: {
    resourceId: string
    workspaceId: string
    name: string
    docKey?: string | null
    url?: string | null
    parentResourceId?: string | null
  } | null
}

export interface DesktopDingtalkDocsEditOperation {
  op: string
  sheet?: string | null
  range?: string | null
  header?: string[] | null
  rows?: unknown[][] | null
  expectedValues?: unknown[][] | null
  values?: unknown[][] | null
  selector?: string | null
  description?: string | null
  content?: string | null
}

export interface DesktopDingtalkDocsEditSession {
  editSessionId: string
  resourceId: string
  workspaceId?: string | null
  resourceName?: string | null
  contentFormat: string
  sourceVersion?: string | null
  sourceContentHash?: string | null
  sourceContent: string
  changeRequest?: string | null
  proposedOperations: DesktopDingtalkDocsEditOperation[]
  appliedOperations: DesktopDingtalkDocsEditOperation[]
  status: string
  executor?: string | null
  resultVersion?: string | null
  resultContentHash?: string | null
  resultContent?: string | null
  resultSummary?: string | null
  conflictReason?: string | null
  errorMessage?: string | null
  traceId?: string | null
  createdAt?: string | null
  updatedAt?: string | null
  completedAt?: string | null
}

export interface DesktopDingtalkDocsEditResultResource {
  resourceId?: string | null
  resourceType?: string | null
  workspaceId?: string | null
  title?: string | null
  url?: string | null
}

export interface DesktopDingtalkDocsEditExecutionEvent {
  executionId: string
  editSessionId: string
  sequenceNo: number
  eventType: string
  level: string
  message: string
  details: Record<string, unknown>
  operations: DesktopDingtalkDocsEditOperation[]
  createdAt?: string | null
}

export interface DesktopDingtalkDocsEditExecution {
  executionId: string
  editSessionId: string
  executor: string
  executionMode: string
  executorRef?: string | null
  requestedOperations: DesktopDingtalkDocsEditOperation[]
  appliedOperations: DesktopDingtalkDocsEditOperation[]
  status: string
  resultVersion?: string | null
  resultContentHash?: string | null
  resultContent?: string | null
  resultSummary?: string | null
  conflictReason?: string | null
  errorMessage?: string | null
  resultResource?: DesktopDingtalkDocsEditResultResource | null
  traceId?: string | null
  startedAt?: string | null
  updatedAt?: string | null
  finishedAt?: string | null
  events?: DesktopDingtalkDocsEditExecutionEvent[]
}

export interface DesktopDingtalkDocsEditExecutionHandoff {
  handoffId: string
  editSessionId: string
  executionId: string
  executor?: string | null
  handoffMode: string
  status?: string | null
  token: string
  expiresAt?: string | null
  createdAt?: string | null
  lastUsedAt?: string | null
  fetchUrl?: string | null
  appendEventUrl?: string | null
  finishUrl?: string | null
}

export interface DesktopDingtalkDocsEditTimeline {
  session: DesktopDingtalkDocsEditSession
  executions: DesktopDingtalkDocsEditExecution[]
}

export type DesktopOpenClawConfigMode = 'generated' | 'manual'

export interface DesktopRemoteFeishuChannelConfig {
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

export interface DesktopRemoteDiscordChannelConfig {
  enabled: boolean
  token: string
  dm_policy: 'open' | 'allowlist' | 'disabled'
  allow_from: string[]
  group_mode: 'open' | 'disabled'
  require_mention: boolean
}

export interface DesktopRemoteDingtalkChannelConfig {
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

export interface DesktopRemoteChannelSettings {
  feishu: DesktopRemoteFeishuChannelConfig
  discord: DesktopRemoteDiscordChannelConfig
  dingtalk: DesktopRemoteDingtalkChannelConfig
}

export interface DesktopRemoteChannelSettingsResponse extends DesktopRemoteChannelSettings {
  config_mode: DesktopOpenClawConfigMode
  remote_synced: boolean
  remote_sync_error: string | null
  remote_path: string | null
  runtime_applied: boolean
  runtime_apply_action: string | null
  runtime_apply_error: string | null
}

export interface DesktopOpenClawJsonConfigResponse {
  mode: DesktopOpenClawConfigMode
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

export interface DesktopRemoteWorkspaceSummary {
  workspace: DesktopWorkspace
  bridgeConnected: boolean
  deployStatus: string
  modelName: string | null
  soulId: string | null
  ownerId: string | null
  orgId: string | null
  updatedAt: string
}

export interface DesktopWorkspaceFileQuoteRequest {
  workspaceId: string
  filePath: string
  fileKind: string
  selectionText: string
  lineStart: number | null
  lineEnd: number | null
  columnStart: number | null
  columnEnd: number | null
  language: string | null
}

export type DesktopWorkspaceBrowserQuoteKind =
  | 'selection'
  | 'link'
  | 'page-summary'
  | 'page-structure'

export interface DesktopEmbeddedBrowserHeadingSnapshot {
  level: number
  text: string
  id: string | null
}

export interface DesktopEmbeddedBrowserLinkSnapshot {
  text: string
  url: string
}

export interface DesktopEmbeddedBrowserButtonSnapshot {
  text: string
  type: string | null
}

export interface DesktopEmbeddedBrowserFormControlSnapshot {
  tagName: string
  type: string | null
  name: string | null
  label: string | null
  placeholder: string | null
}

export interface DesktopEmbeddedBrowserFormSnapshot {
  action: string | null
  method: string | null
  controls: DesktopEmbeddedBrowserFormControlSnapshot[]
}

export interface DesktopEmbeddedBrowserTableSnapshot {
  caption: string | null
  headers: string[]
  rowCount: number
  columnCount: number
  sampleRows: string[][]
}

export interface DesktopEmbeddedBrowserPageStructureSnapshot {
  title: string
  url: string
  capturedAt: string
  summaryText: string
  excerptBlocks: string[]
  headings: DesktopEmbeddedBrowserHeadingSnapshot[]
  links: DesktopEmbeddedBrowserLinkSnapshot[]
  buttons: DesktopEmbeddedBrowserButtonSnapshot[]
  forms: DesktopEmbeddedBrowserFormSnapshot[]
  tables: DesktopEmbeddedBrowserTableSnapshot[]
}

export interface DesktopEmbeddedBrowserQuotePayload {
  kind: DesktopWorkspaceBrowserQuoteKind
  pageUrl: string
  pageTitle: string
  selectionText?: string
  linkUrl?: string | null
  linkText?: string | null
  contextText?: string | null
  summaryText?: string | null
  structure?: DesktopEmbeddedBrowserPageStructureSnapshot | null
}

export interface DesktopWorkspaceBrowserQuoteRequest {
  workspaceId: string
  kind: DesktopWorkspaceBrowserQuoteKind
  pageUrl: string
  pageTitle: string
  selectionText?: string
  linkUrl?: string | null
  linkText?: string | null
  contextText?: string | null
  summaryText?: string | null
  structureMarkdownPath?: string | null
  structureJsonPath?: string | null
}

export interface DesktopRemoteWorkspacePage {
  items: DesktopRemoteWorkspaceSummary[]
  total: number
  limit: number
  offset: number
}

export interface DesktopRemoteInstanceRequest {
  id: string
  orgId: string | null
  requesterId: string
  reviewedBy: string | null
  instanceId: string | null
  targetEcsId: string | null
  imageId: string | null
  requestedModelIds: string[]
  defaultModelId: string | null
  soulId: string | null
  name: string
  reason: string | null
  modelProvider: string | null
  modelName: string | null
  modelBaseUrl: string | null
  status: DesktopRemoteInstanceRequestStatus
  approvalMode: string
  reviewNote: string | null
  failureReason: string | null
  reviewedAt: string | null
  fulfilledAt: string | null
  createdAt: string
  updatedAt: string
}

export interface DesktopRemoteCatalogModel {
  id: string
  providerId: string
  providerName: string | null
  providerDisplayName: string | null
  modelId: string
  displayName: string
  description: string | null
  fullName: string
  enabled: boolean
}

export interface DesktopRemoteSoulSummary {
  id: string
  name: string
  version: number
  createdAt: string
  updatedAt: string
}

export interface DesktopRemoteInstanceModelBinding {
  id: string
  modelId: string
  providerId: string | null
  providerName: string | null
  providerDisplayName: string | null
  modelName: string
  displayName: string
  fullName: string
  config: Record<string, unknown>
  inputModalities: string[]
  isDefault: boolean
  sortOrder: number
}

export interface DesktopRemoteRuntimeModel {
  id: string
  fullName: string
  modelId: string | null
  providerName: string | null
  providerDisplayName: string | null
  modelName: string
  displayName: string
  inputModalities: string[]
  reasoning: boolean
  isDefault: boolean
  sortOrder: number
  config: Record<string, unknown>
}

export interface DesktopRemoteRuntimeModelsResponse {
  mode: 'generated' | 'manual'
  primaryModelFullName: string | null
  models: DesktopRemoteRuntimeModel[]
}

export interface DesktopChatClientCapabilities {
  client: 'soul-desktop'
  virtualSkills: string[]
  browser: {
    open: {
      enabled: boolean
      mode: 'confirm'
      actionType: 'browser.open'
    }
  }
}

export interface DesktopRemoteLogSummary {
  instanceId: string
  logs: string
}

export interface DesktopRemoteSkillCatalogItem {
  id: string
  slug: string
  displayName: string
  description: string | null
  version: string
  category: string
  tags: string[]
  status: string
  isBuiltin: boolean
  installCount: number
  createdAt: string
  requiresBins: string[]
  requiresEnv: string[]
  sourceType: string
  visibility: string
  latestReleaseId?: string | null
  latestApprovedReleaseId?: string | null
  latestReleaseStatus?: string | null
  latestApprovedVersion?: string | null
}

export interface DesktopRemoteSkillReleaseSummary {
  id: string
  version: string
  releaseStatus: string
}

export interface DesktopRemoteInstanceSkill {
  id: string
  instanceId: string
  skillId: string
  releaseId?: string | null
  enabled: boolean
  config: Record<string, unknown>
  installState?: string
  runtimeStatus?: string | null
  lastSyncedAt?: string | null
  lastError?: string | null
  installedAt: string
  updatedAt?: string
  skill?: DesktopRemoteSkillCatalogItem
  release?: DesktopRemoteSkillReleaseSummary | null
}

export interface DesktopRemoteInstanceSkillCatalogItem {
  skill: DesktopRemoteSkillCatalogItem
  latestApprovedRelease?: DesktopRemoteSkillReleaseSummary | null
  compatible: boolean
  missingBins: string[]
  missingEnv: string[]
  osMismatch: boolean
}

export interface DesktopRemoteEnvironmentCapability {
  key: string
  label: string
  installed: boolean
  version: string | null
  source: string | null
  health: string
}

export interface DesktopRemoteEnvironmentOverview {
  instanceId: string
  instanceName: string
  runtimeType: string
  platformOs: string
  packageManager: string | null
  supportsManagedInstall: boolean
  liveProbeOk: boolean
  persistenceMode: string
  availableBins: string[]
  availableEnv: string[]
  capabilities: DesktopRemoteEnvironmentCapability[]
  lastEnvironmentChangeAt: string | null
  notes: string[]
}

export interface DesktopRemoteEnvironmentRecipe {
  recipeKey: string
  label: string
  description: string
  capabilityKeys: string[]
  supported: boolean
  unavailableReason: string | null
  requiresRestart: boolean
  requiresRebuild: boolean
  persistenceMode: string
}

export interface DesktopRemoteEnvironmentMissingCapability {
  key: string
  label: string
  requirementType: string
  requiredValues: string[]
  recipeKey: string | null
  supported: boolean
  message: string
}

export interface DesktopRemoteEnvironmentDiagnosis {
  scope: 'instance' | 'skill'
  instanceId: string
  instanceName: string
  skillId: string | null
  skillSlug: string | null
  skillDisplayName: string | null
  platformOs: string
  supportsManagedInstall: boolean
  missingCapabilities: DesktopRemoteEnvironmentMissingCapability[]
  unsupportedRequirements: string[]
  recommendedRecipes: DesktopRemoteEnvironmentRecipe[]
  needsRestart: boolean
  requiresRebuild: boolean
  persistenceMode: string
  notes: string[]
}

export interface DesktopRemoteEnvironmentTask {
  id: string
  instanceId: string
  instanceName: string
  recipeKey: string
  recipeLabel: string
  capabilityKeys: string[]
  triggerSource: string
  skillId: string | null
  skillSlug: string | null
  status: string
  createdAt: string
  startedAt: string | null
  finishedAt: string | null
  logs: string[]
  error: string | null
  requiresRestart: boolean
  requiresRebuild: boolean
  persistenceMode: string
}

export interface DesktopRemoteSkillRoot {
  scope: string
  path: string
  exists: boolean
}

export interface DesktopRemoteAppSkillEntry {
  slug: string
  path: string
  updatedAt?: string | null
  description?: string | null
  scope: string
  sourceRoot?: string | null
}

export interface DesktopRemoteAppSkillList {
  root: string
  rootExists: boolean
  roots: DesktopRemoteSkillRoot[]
  entries: DesktopRemoteAppSkillEntry[]
}

export interface DesktopRemoteRuntimeSkillPlatformSkill {
  id: string
  slug: string
  displayName: string
  description: string | null
  category: string
  isBuiltin: boolean
  sourceType: string | null
  visibility: string | null
}

export interface DesktopRemoteRuntimeSkillPlatformRelease {
  id: string
  version: string
  releaseStatus: string
}

export interface DesktopRemoteRuntimeSkillPlatformInstall {
  id: string
  skillId: string
  releaseId?: string | null
  enabled: boolean
  config: Record<string, unknown>
  installState: string
  runtimeStatus?: string | null
  lastSyncedAt?: string | null
  lastError?: string | null
  installedAt: string
  updatedAt: string
  skill?: DesktopRemoteRuntimeSkillPlatformSkill | null
  release?: DesktopRemoteRuntimeSkillPlatformRelease | null
}

export interface DesktopRemoteRuntimeSkillEntry {
  slug: string
  path: string
  updatedAt?: string | null
  description?: string | null
  scope: string
  sourceRoot?: string | null
  enabled: boolean
  config: Record<string, unknown>
  platformInstall?: DesktopRemoteRuntimeSkillPlatformInstall | null
}

export interface DesktopRemoteRuntimeSkillMismatch {
  slug: string
  reason: string
  enabled: boolean
  config: Record<string, unknown>
  platformInstall: DesktopRemoteRuntimeSkillPlatformInstall
}

export interface DesktopRemoteRuntimeSkillList {
  root: string
  rootExists: boolean
  roots: DesktopRemoteSkillRoot[]
  currentAgentId: string
  configPath?: string | null
  configExists: boolean
  configLoaded: boolean
  configError?: string | null
  entries: DesktopRemoteRuntimeSkillEntry[]
  mismatches: DesktopRemoteRuntimeSkillMismatch[]
}

export interface DesktopRemoteRuntimeSkillUpdatePayload {
  enabled?: boolean
  config?: Record<string, unknown>
}

export interface DesktopRemoteCronJob {
  id: string
  name: string
  description: string | null
  enabled: boolean | null
  scheduleType: string | null
  scheduleValue: string | null
  scheduleLabel: string | null
  timezone: string | null
  nextRunAt: string | null
  lastRunAt: string | null
  lastRunStatus: string | null
  lastRunError: string | null
  sessionTarget: string | null
  deliveryType: string | null
  sourceSessionKey: string | null
  sourceSessionId: string | null
  agentId: string | null
  createdAt: string | null
  updatedAt: string | null
  raw: Record<string, unknown>
}

export interface DesktopRemoteCronRun {
  id: string
  jobId: string | null
  jobName: string | null
  triggeredAt: string | null
  startedAt: string | null
  finishedAt: string | null
  status: string | null
  durationMs: number | null
  deliveryStatus: string | null
  errorMessage: string | null
  source: string | null
  raw: Record<string, unknown>
}

export interface DesktopRemoteCronActionResult {
  ok: boolean
  jobId: string
  runId: string | null
  detail: string | null
  raw: Record<string, unknown>
}

export interface DesktopCloudEvent {
  channelId: string
  instanceId: string
  sessionKey: string
  type: 'connected' | 'token' | 'message' | 'error' | 'status' | 'tool' | 'reasoning'
  payload: Record<string, unknown>
}

export interface DesktopRemoteOfficeSyncSession {
  ok: true
  channelId: string
  instanceId: string
  relativePath: string
  localPath: string
  executablePath: string
  reused: boolean
}

export interface DesktopRemoteOfficeEditorConfig {
  mode: 'online' | 'fallback'
  docsBaseUrl: string | null
  config: Record<string, unknown> | null
  fallbackReason: string | null
}

export interface DesktopRemoteOfficeForceSaveResult {
  ok: true
  status: 'saved' | 'no_changes'
  callbackStatus: number | null
}

export interface DesktopRemoteHtmlPreviewSession {
  ok: true
  previewId: string
  entryPath: string
  url: string
}

export interface DesktopHandoffExportResult {
  outputDir: string
  summaryPath: string
}

export interface DesktopUpdateCheck {
  supported: boolean
  currentVersion: string
  latestVersion: string | null
  status:
    | 'idle'
    | 'checking'
    | 'up_to_date'
    | 'update_available'
    | 'downloading'
    | 'downloaded'
    | 'error'
    | 'not_configured'
  detail: string
  releaseDate?: string | null
  downloadPercent?: number | null
  downloadedBytes?: number | null
  totalBytes?: number | null
  canInstall?: boolean
  upgradeNotes?: string | null
  downloadUrl?: string | null
  downloadPageUrl?: string | null
  downloadedFileName?: string | null
  downloadedFilePath?: string | null
}

export interface DesktopLaunchState {
  previousExitWasClean: boolean
  launchInProgress: boolean
  lastLaunchAt: string | null
  lastExitAt: string | null
  lastOpenedWorkspaceId: string | null
  lastOpenedFile: string | null
}

export interface DesktopAppPaths {
  userData: string
  desktopHome: string
  diagnosticsDir: string
  handoffsDir: string
  stateFile: string
  stateBackupFile: string
  secretsFile: string
}

export interface DesktopBridge {
  env: {
    isDesktop: boolean
    platform: string
  }
  app: {
    getVersion(): Promise<string>
    getLaunchState(): Promise<DesktopLaunchState>
    getPaths(): Promise<DesktopAppPaths>
    getUpdateState(): Promise<DesktopUpdateCheck>
    checkForUpdates(): Promise<DesktopUpdateCheck>
    installUpdate(): Promise<{ ok: true }>
    onUpdate(listener: (payload: DesktopUpdateCheck) => void): () => void
    selectDirectory(): Promise<string | null>
    selectFiles(): Promise<string[]>
    getPathForFile(file: File): string
    materializeDroppedFiles(
      files: Array<{ name: string; bytes: Uint8Array | ArrayBuffer }>,
    ): Promise<string[]>
    saveClipboardImage(filename?: string | null): Promise<string | null>
    writeTextFile(
      targetDir: string,
      filename: string,
      content: string,
    ): Promise<{ ok: true; savedTo: string }>
    openPath(targetPath: string): Promise<string>
    openExternal(targetUrl: string): Promise<void>
    revealPath(targetPath: string): Promise<void>
    sendSaveShortcut(): Promise<{ ok: boolean }>
    exportDiagnostics(): Promise<string>
    minimizeWindow(): Promise<{ ok: true }>
    toggleMaximizeWindow(): Promise<{ ok: boolean; isMaximized: boolean }>
    closeWindow(): Promise<{ ok: true }>
  }
  workspaces: {
    list(): Promise<DesktopWorkspace[]>
    listRecent(limit?: number): Promise<DesktopWorkspace[]>
    get(workspaceId: string): Promise<DesktopWorkspace | null>
    create(payload: Partial<DesktopWorkspace> & { name: string; workspaceType: DesktopWorkspaceType }): Promise<DesktopWorkspace>
    update(workspaceId: string, patch: Partial<DesktopWorkspace>): Promise<DesktopWorkspace>
    delete(workspaceId: string): Promise<{ ok: true }>
    touch(workspaceId: string): Promise<DesktopWorkspace>
    upgradeToLocalShell(workspaceId: string, payload: { shellName: string; shellDescription?: string; memoryPolicy?: string }): Promise<DesktopWorkspace>
    cloneToLocalTemp(
      workspaceId: string,
      payload: { targetRootPath: string; name: string; shellName?: string | null },
    ): Promise<DesktopWorkspace>
  }
  workspaceView: {
    getState(workspaceId: string): Promise<DesktopWorkspaceViewState>
    updateState(
      workspaceId: string,
      patch: Partial<DesktopWorkspaceViewState>,
    ): Promise<DesktopWorkspaceViewState>
  }
  sessions: {
    list(workspaceId: string): Promise<DesktopSession[]>
    get(sessionId: string): Promise<DesktopSession | null>
    create(payload: {
      workspaceId: string
      title: string
      mode?: DesktopSessionMode
      modelId?: string | null
      contextRefs?: string[]
      backendSessionKey?: string | null
    }): Promise<DesktopSession>
    update(sessionId: string, patch: Partial<DesktopSession>): Promise<DesktopSession>
    delete(sessionId: string): Promise<{ ok: true }>
    listMessages(sessionId: string): Promise<DesktopMessage[]>
    listRuns(sessionId: string): Promise<DesktopRun[]>
    listArtifacts(sessionId: string): Promise<DesktopArtifact[]>
    listEvents(runId: string): Promise<DesktopRuntimeEvent[]>
    listActions(workspaceId: string, limit?: number): Promise<DesktopSensitiveAction[]>
  }
  cache: {
    getRemoteDirectoryCatalog(
      workspaceId: string,
      remoteInstanceId: string,
      relativePath?: string | null,
    ): Promise<DesktopRemoteDirectoryCatalog | null>
  }
  settings: {
    get(): Promise<DesktopSettings>
    set(patch: Partial<DesktopSettings>): Promise<DesktopSettings>
    getSecret(key: string): Promise<string | null>
    setSecret(key: string, value: string | null): Promise<{ ok: true }>
  }
  files: {
    list(workspaceId: string, relativePath?: string): Promise<DesktopFileEntry[]>
    read(workspaceId: string, relativePath: string): Promise<DesktopFileContent>
    write(workspaceId: string, relativePath: string, content: string): Promise<{ ok: true }>
    importLocal(
      workspaceId: string,
      localPath: string,
      targetRelativePath: string,
    ): Promise<{ ok: true; relativePath: string }>
    mkdir(workspaceId: string, relativePath: string): Promise<{ ok: true }>
    rename(workspaceId: string, fromRelativePath: string, toRelativePath: string): Promise<{ ok: true }>
    delete(workspaceId: string, relativePath: string): Promise<{ ok: true }>
  }
  runtime: {
    startRun(payload: {
      workspaceId: string
      sessionId?: string | null
      mode: DesktopSessionMode
      message: string
      modelId: string
      contextRefs: string[]
      workspace?: DesktopWorkspace | null
    }): Promise<{ session: DesktopSession; run: DesktopRun }>
    cancelRun(runId: string): Promise<{ ok: true }>
    respondTool(payload: {
      runId: string
      toolCallId: string
      decision: 'approve' | 'reject'
      targetRelativePath?: string
    }): Promise<{ ok: true }>
    testProvider(providerId: string): Promise<DesktopLocalRuntimeTestResult>
    testModel(modelId: string): Promise<DesktopLocalRuntimeTestResult>
    onEvent(listener: (event: DesktopRuntimeEvent) => void): () => void
  }
  cloud: {
    login(payload: { serverUrl: string; username: string; password: string }): Promise<DesktopCloudSession>
    loginWithDingtalk(payload: {
      serverUrl: string
      authCode: string
      orgId?: string | null
    }): Promise<DesktopCloudSession>
    logout(): Promise<{ ok: true }>
    getSession(): Promise<DesktopCloudSession>
    getDingtalkLoginOptions(serverUrl: string): Promise<{ organizations: DesktopDingtalkLoginOption[] }>
    getDingtalkConfig(serverUrl: string, orgId?: string | null): Promise<DesktopDingtalkConfig>
    startDingtalkDesktopLogin(payload: {
      serverUrl: string
      orgId?: string | null
      redirect?: string | null
    }): Promise<DesktopDingtalkDesktopLoginStart>
    getDingtalkDesktopLoginStatus(payload: {
      serverUrl: string
      loginId: string
      pollToken: string
    }): Promise<DesktopDingtalkDesktopLoginStatus>
    exchangeDingtalkDesktopLogin(payload: {
      serverUrl: string
      loginId: string
      pollToken: string
    }): Promise<DesktopCloudSession>
    startDingtalkDocsAuthorization(payload: {
      capabilitySet: string[]
    }): Promise<DesktopDingtalkDocsAuthorizationRequest>
    getDingtalkDocsAuthorizationStatus(payload: {
      capabilitySet: string[]
    }): Promise<DesktopDingtalkDocsAuthorizationStatus>
    getDingtalkDocsAuthorizationRequest(authRequestId: string): Promise<DesktopDingtalkDocsAuthorizationRequest>
    getDingtalkDocsResource(resourceId: string): Promise<DesktopDingtalkDocsResource>
    createDingtalkDocsFolder(payload: {
      workspaceId: string
      name: string
      parentResourceId?: string | null
    }): Promise<DesktopDingtalkDocsFolder>
    createDingtalkDocsEditSession(payload: {
      resourceId: string
      workspaceId?: string | null
      resourceName?: string | null
      contentFormat?: string | null
      sourceVersion?: string | null
      sourceContentHash?: string | null
      sourceContent: string
      changeRequest?: string | null
      proposedOperations?: DesktopDingtalkDocsEditOperation[]
      traceId?: string | null
    }): Promise<DesktopDingtalkDocsEditSession>
    getDingtalkDocsEditSession(editSessionId: string): Promise<DesktopDingtalkDocsEditSession>
    submitDingtalkDocsEditSessionResult(
      editSessionId: string,
      payload: {
        status: string
        executor: string
        resultVersion?: string | null
        resultContentHash?: string | null
        resultContent?: string | null
        resultSummary?: string | null
        conflictReason?: string | null
        errorMessage?: string | null
        appliedOperations?: DesktopDingtalkDocsEditOperation[]
      },
    ): Promise<DesktopDingtalkDocsEditSession>
    startDingtalkDocsEditExecution(
      editSessionId: string,
      payload: {
        executor: string
        executionMode?: string | null
        executorRef?: string | null
        requestedOperations?: DesktopDingtalkDocsEditOperation[]
        traceId?: string | null
      },
    ): Promise<DesktopDingtalkDocsEditExecution>
    issueDingtalkDocsEditExecutionHandoff(
      editSessionId: string,
      executionId: string,
      payload: {
        handoffMode?: string | null
        ttlSeconds?: number | null
      },
    ): Promise<DesktopDingtalkDocsEditExecutionHandoff>
    appendDingtalkDocsEditExecutionEvent(
      editSessionId: string,
      executionId: string,
      payload: {
        eventType: string
        level?: string | null
        message: string
        details?: Record<string, unknown>
        operations?: DesktopDingtalkDocsEditOperation[]
      },
    ): Promise<DesktopDingtalkDocsEditExecutionEvent>
    finishDingtalkDocsEditExecution(
      editSessionId: string,
      executionId: string,
      payload: {
        status: string
        resultVersion?: string | null
        resultContentHash?: string | null
        resultContent?: string | null
        resultSummary?: string | null
        conflictReason?: string | null
        errorMessage?: string | null
        appliedOperations?: DesktopDingtalkDocsEditOperation[]
        resultResource?: DesktopDingtalkDocsEditResultResource | null
      },
    ): Promise<{
      session: DesktopDingtalkDocsEditSession
      execution: DesktopDingtalkDocsEditExecution
    }>
    getDingtalkDocsEditTimeline(editSessionId: string): Promise<DesktopDingtalkDocsEditTimeline>
    requestRemoteInstance(payload: {
      name: string
      reason?: string | null
      soulId?: string | null
      models?: string[]
      defaultModelId?: string | null
    }): Promise<DesktopRemoteInstanceRequest>
    listRemoteModels(): Promise<DesktopRemoteCatalogModel[]>
    listRemoteSouls(limit?: number): Promise<DesktopRemoteSoulSummary[]>
    listRemoteInstanceRequests(limit?: number): Promise<DesktopRemoteInstanceRequest[]>
    getRemoteInstanceRequest(requestId: string): Promise<DesktopRemoteInstanceRequest>
    retryRemoteInstanceRequest(requestId: string): Promise<DesktopRemoteInstanceRequest>
    deleteRemoteInstanceRequest(requestId: string): Promise<{ ok: true }>
    listRemoteWorkspaces(): Promise<DesktopRemoteWorkspaceSummary[]>
    listRemoteWorkspacesPage(params?: {
      search?: string
      limit?: number
      offset?: number
    }): Promise<DesktopRemoteWorkspacePage>
    openRemoteWorkspace(instanceId: string): Promise<DesktopWorkspace>
    updateRemoteWorkspace(
      instanceId: string,
      payload: {
        name: string
        soulId?: string | null
        modelIds: string[]
        defaultModelId?: string | null
      },
    ): Promise<DesktopRemoteWorkspaceSummary>
    getRemoteChannelSettings(instanceId: string): Promise<DesktopRemoteChannelSettingsResponse>
    updateRemoteChannelSettings(
      instanceId: string,
      payload: DesktopRemoteChannelSettings,
    ): Promise<DesktopRemoteChannelSettingsResponse>
    getRemoteOpenClawConfig(instanceId: string): Promise<DesktopOpenClawJsonConfigResponse>
    listRemoteRuntimeModels(instanceId: string): Promise<DesktopRemoteRuntimeModelsResponse>
    updateRemoteOpenClawConfig(
      instanceId: string,
      payload: {
        mode: DesktopOpenClawConfigMode
        config: Record<string, unknown> | null
      },
    ): Promise<DesktopOpenClawJsonConfigResponse>
    restartRemoteWorkspace(instanceId: string): Promise<DesktopRemoteWorkspaceSummary>
    deleteRemoteWorkspace(instanceId: string): Promise<{ ok: true }>
    getRemoteLogSummary(instanceId: string): Promise<DesktopRemoteLogSummary>
    getRemoteEnvironmentOverview(instanceId: string): Promise<DesktopRemoteEnvironmentOverview>
    listRemoteEnvironmentRecipes(instanceId: string): Promise<DesktopRemoteEnvironmentRecipe[]>
    diagnoseRemoteEnvironment(
      instanceId: string,
      payload?: { skillId?: string | null; skillSlug?: string | null },
    ): Promise<DesktopRemoteEnvironmentDiagnosis>
    createRemoteEnvironmentTask(
      instanceId: string,
      payload: { recipeKey: string; triggerSource?: string; skillId?: string | null; skillSlug?: string | null },
    ): Promise<DesktopRemoteEnvironmentTask>
    listRemoteEnvironmentTasks(instanceId: string): Promise<DesktopRemoteEnvironmentTask[]>
    getRemoteEnvironmentTask(instanceId: string, taskId: string): Promise<DesktopRemoteEnvironmentTask>
    listAppSkills(instanceId: string): Promise<DesktopRemoteAppSkillList>
    listRuntimeSkills(instanceId: string): Promise<DesktopRemoteRuntimeSkillList>
    updateRuntimeSkill(
      instanceId: string,
      slug: string,
      payload: DesktopRemoteRuntimeSkillUpdatePayload,
    ): Promise<DesktopRemoteRuntimeSkillEntry>
    listFiles(instanceId: string, relativePath?: string): Promise<DesktopFileEntry[]>
    readFile(instanceId: string, relativePath: string): Promise<DesktopFileContent>
    writeFile(
      instanceId: string,
      relativePath: string,
      content: string,
      options?: DesktopRemoteFileWriteOptions,
    ): Promise<DesktopRemoteFileWriteResult>
    mkdir(instanceId: string, relativePath: string): Promise<{ ok: true }>
    renameFile(instanceId: string, fromRelativePath: string, toRelativePath: string): Promise<{ ok: true }>
    deleteFile(instanceId: string, relativePath: string): Promise<{ ok: true }>
    startUploadFiles(instanceId: string, localPaths: string[], targetDir?: string): Promise<{ uploadId: string }>
    waitForUpload(uploadId: string): Promise<{ ok: true; uploaded: string[] }>
    cancelUpload(uploadId: string): Promise<{ ok: true }>
    uploadFiles(instanceId: string, localPaths: string[], targetDir?: string): Promise<{ ok: true; uploaded: string[] }>
    downloadFile(instanceId: string, relativePath: string, targetDir: string): Promise<{ ok: true; savedTo: string }>
    createRemoteHtmlPreview(instanceId: string, relativePath: string): Promise<DesktopRemoteHtmlPreviewSession>
    disposeRemoteHtmlPreview(previewId: string): Promise<{ ok: true }>
    getRemoteOfficeConfig(instanceId: string, relativePath: string): Promise<DesktopRemoteOfficeEditorConfig>
    forceSaveOfficeDocument(
      instanceId: string,
      relativePath: string,
      payload?: { documentKey?: string | null },
    ): Promise<DesktopRemoteOfficeForceSaveResult>
    openOfficeDocument(instanceId: string, relativePath: string): Promise<DesktopRemoteOfficeSyncSession>
    listRemoteInstanceModels(instanceId: string): Promise<DesktopRemoteInstanceModelBinding[]>
    listChatSessions(instanceId: string): Promise<Array<{
      sessionKey: string
      title: string | null
      model: string | null
      messageCount: number
      lastMessageAt: string | null
      firstMessage: string | null
      totalTokens: number
      summaryFingerprint: string
    }>>
    listChatMessages(
      instanceId: string,
      sessionKey: string,
      options?: {
        limit?: number
        beforeMessageId?: string | null
        afterMessageId?: string | null
        summaryFingerprint?: string | null
      },
    ): Promise<DesktopMessage[]>
    sendChatMessage(payload: {
      instanceId: string
      sessionKey?: string
      message: string
      model?: string | null
      thinking?: string | null
      reasoningLevel?: 'on' | 'off' | 'stream' | null
      verboseLevel?: 'off' | 'on' | 'full' | null
      clientCapabilities?: DesktopChatClientCapabilities | null
      attachments?: Array<{ path: string; name: string; size: number; type: 'image' | 'file'; mimeType?: string | null }>
    }): Promise<{ sessionKey: string; messageId: string }>
    updateChatSession(
      instanceId: string,
      sessionKey: string,
      patch: { title?: string | null; model?: string | null },
    ): Promise<{ sessionKey: string; title: string | null; model: string | null }>
    renameChatSession(instanceId: string, sessionKey: string, title: string): Promise<{ ok: true }>
    deleteChatSession(instanceId: string, sessionKey: string): Promise<{ ok: true }>
    startChatStream(instanceId: string, sessionKey: string, channelId: string): Promise<{ ok: true }>
    stopChatStream(channelId: string): Promise<{ ok: true }>
    onEvent(listener: (event: DesktopCloudEvent) => void): () => void
    listSkills(params?: { q?: string; category?: string; status?: string }): Promise<DesktopRemoteSkillCatalogItem[]>
    listInstanceSkillCatalog(instanceId: string): Promise<DesktopRemoteInstanceSkillCatalogItem[]>
    listInstanceSkills(instanceId: string): Promise<DesktopRemoteInstanceSkill[]>
    installSkill(
      instanceId: string,
      payload: { skillId?: string; releaseId?: string; config?: Record<string, unknown> },
    ): Promise<DesktopRemoteInstanceSkill>
    updateInstanceSkill(
      instanceId: string,
      skillId: string,
      payload: { enabled?: boolean; config?: Record<string, unknown> },
    ): Promise<DesktopRemoteInstanceSkill>
    uninstallSkill(instanceId: string, skillId: string): Promise<{ ok: true }>
    listCronJobs(instanceId: string, params?: { refreshStatus?: boolean }): Promise<DesktopRemoteCronJob[]>
    getCronJob(instanceId: string, jobId: string): Promise<DesktopRemoteCronJob>
    updateCronJob(
      instanceId: string,
      jobId: string,
      payload: {
        name?: string
        description?: string
        enabled?: boolean
        scheduleType?: string
        scheduleValue?: string
        timezone?: string
        sessionTarget?: string
        delivery?: Record<string, unknown>
        rawPatch?: Record<string, unknown>
      },
    ): Promise<DesktopRemoteCronJob>
    runCronJob(instanceId: string, jobId: string): Promise<DesktopRemoteCronActionResult>
    deleteCronJob(instanceId: string, jobId: string): Promise<{ ok: true }>
    listCronRuns(instanceId: string, params?: { jobId?: string; limit?: number }): Promise<DesktopRemoteCronRun[]>
  }
  handoff: {
    export(payload: {
      workspaceId: string
      sessionId: string
      title: string
      summary: string
      nextSteps: string[]
      messageIds: string[]
      artifactIds: string[]
    }): Promise<DesktopHandoffExportResult>
  }
}
