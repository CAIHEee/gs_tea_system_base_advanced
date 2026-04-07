import type { ApiResponseData } from "@/types/api"

/** 用户信息 */
export interface User {
  id: number
  username: string
  role: string
  is_active: boolean
  created_at: string
  last_login: string | null
  updated_at?: string
}

/** 用户列表请求参数 */
export interface UserListParams {
  page?: number
  page_size?: number
}

/** 用户列表响应 */
export type UserListResponseData = ApiResponseData<User[]> & {
  total: number
  page: number
  page_size: number
  total_pages: number
}

/** 用户详情响应 */
export type UserDetailResponseData = ApiResponseData<User>

/** 创建用户请求参数 */
export interface UserCreateParams {
  username: string
  password: string
  role?: string
}

/** 更新用户请求参数 */
export interface UserUpdateParams {
  username?: string
  password?: string
  role?: string
  is_active?: boolean
}
