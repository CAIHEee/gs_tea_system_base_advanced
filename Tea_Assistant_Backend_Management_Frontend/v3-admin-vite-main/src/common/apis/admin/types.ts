import type { ApiResponseData, PaginatedApiResponseData } from "@/types/api"

/** 鐢ㄦ埛淇℃伅 */
export interface User {
  id: number
  username: string
  role: string
  is_active: boolean
  created_at: string
  last_login: string | null
  updated_at?: string
}

/** 鐢ㄦ埛鍒楄〃璇锋眰鍙傛暟 */
export interface UserListParams {
  page?: number
  page_size?: number
}

/** 鐢ㄦ埛鍒楄〃鍝嶅簲 */
export type UserListResponseData = PaginatedApiResponseData<User>

/** 鐢ㄦ埛璇︽儏鍝嶅簲 */
export type UserDetailResponseData = ApiResponseData<User>

/** 鍒涘缓鐢ㄦ埛璇锋眰鍙傛暟 */
export interface UserCreateParams {
  username: string
  password: string
  role?: string
}

/** 鏇存柊鐢ㄦ埛璇锋眰鍙傛暟 */
export interface UserUpdateParams {
  username?: string
  password?: string
  role?: string
  is_active?: boolean
}
