import type { UserInfo } from '../types'

// Phase 1: 根据用户 type 简单判断；后续可改为从 /auth/me 返回 permissions 列表
export function canAccessSouls(user: UserInfo | null): boolean {
  if (!user) return false
  return ['superadmin', 'admin', 'normal'].includes(user.type)
}

export function canAccessTemplates(user: UserInfo | null): boolean {
  if (!user) return false
  return true
}

export function canAccessShells(user: UserInfo | null): boolean {
  if (!user) return false
  return true
}

export function canAccessEcs(user: UserInfo | null): boolean {
  if (!user) return false
  return true
}

export function canAccessSettings(user: UserInfo | null): boolean {
  if (!user) return false
  return ['superadmin', 'admin'].includes(user.type)
}
