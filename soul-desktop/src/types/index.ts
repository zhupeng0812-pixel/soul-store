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
}
