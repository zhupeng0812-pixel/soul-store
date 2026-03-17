

import type { UserInfo, UserType } from '../types'

const USER_TYPE_LEVEL: Record<UserType, number> = {
  normal: 0,
  admin: 1,
  superadmin: 2,
}

/** 是否为管理员（admin 或 superadmin） */
export function isAdmin(user: UserInfo | null): boolean {
  if (!user) return false
  return ['superadmin', 'admin'].includes(user.type)
}

export function isNormalUser(user: UserInfo | null): boolean {
  return user?.type === 'normal'
}

/** 是否为超级管理员 */
export function isSuperAdmin(user: UserInfo | null): boolean {
  return user?.type === 'superadmin'
}

export function userTypeLevel(userType?: UserType | null): number {
  if (!userType) return -1
  return USER_TYPE_LEVEL[userType] ?? -1
}

export function canAssignUserType(user: UserInfo | null, userType: UserType): boolean {
  if (!user) return false
  return userTypeLevel(user.type) >= userTypeLevel(userType)
}

export function canAccessSouls(user: UserInfo | null): boolean {
  if (!user) return false
  return ['superadmin', 'admin', 'normal'].includes(user.type)
}

export function canAccessTemplates(user: UserInfo | null): boolean {
  return !!user
}

export function canAccessShells(user: UserInfo | null): boolean {
  return !!user
}

export function canManageOpenClaw(user: UserInfo | null): boolean {
  return isAdmin(user)
}

export function canAccessEcs(user: UserInfo | null): boolean {
  if (!user) return false
  return isAdmin(user)
}

export function canAccessSettings(user: UserInfo | null): boolean {
  return isAdmin(user)
}

/** 技能审核队列（仅 admin） */
export function canReviewSkills(user: UserInfo | null): boolean {
  return isAdmin(user)
}

/** 监控页面（admin 或 superadmin） */
export function canAccessMonitoring(user: UserInfo | null): boolean {
  return isAdmin(user)
}

export function canAccessGraph(user: UserInfo | null): boolean {
  return isAdmin(user)
}

export function getDefaultHomePath(user: UserInfo | null): string {
  return isAdmin(user) ? '/' : '/chat'
}

/** Soul 可见性检查（public 对所有已登录用户可见，private 仅 admin 或所有者） */
export function canViewSoul(
  user: UserInfo | null,
  soul: { visibility?: string; owner_id?: string }
): boolean {
  if (!user) return false
  if (soul.visibility === 'public' || !soul.visibility) return true
  if (isAdmin(user)) return true
  return soul.owner_id === user.id
}
