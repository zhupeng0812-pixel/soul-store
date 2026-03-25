import type {
  DesktopWorkspaceBrowserQuoteRequest,
  DesktopWorkspaceFileQuoteRequest,
} from '../types'

export const DESKTOP_OPEN_REMOTE_WORKSPACE_REQUEST = 'desktop:open-remote-workspace-request'
export const DESKTOP_SKILLS_SEARCH_REQUEST = 'desktop:skills-search-requested'
export const DESKTOP_WORKSPACE_SESSION_REQUEST = 'desktop:workspace-session-requested'
export const DESKTOP_WORKSPACE_CHAT_QUOTE_REQUEST = 'desktop:workspace-chat-quote-requested'
export const DESKTOP_WORKSPACE_BROWSER_CONTINUATION_REQUEST = 'desktop:workspace-browser-continuation-requested'
export const DESKTOP_WORKSPACE_BROWSER_OPEN_REQUEST = 'desktop:workspace-browser-open-requested'

export interface DesktopSkillsSearchRequestDetail {
  query: string
}

export interface DesktopWorkspaceSessionRequestDetail {
  workspaceId: string
  sessionId: string | null
  sessionKey?: string | null
}

export interface DesktopWorkspaceBrowserOpenRequestDetail {
  workspaceId: string
  url: string
  title?: string | null
  reason?: string | null
  source?: 'assistant' | 'user'
}

export type DesktopWorkspaceChatQuoteRequestDetail =
  | DesktopWorkspaceFileQuoteRequest
  | DesktopWorkspaceBrowserQuoteRequest

export function dispatchDesktopCommandEvent<T>(eventName: string, detail: T) {
  window.dispatchEvent(new CustomEvent<T>(eventName, { detail }))
}
