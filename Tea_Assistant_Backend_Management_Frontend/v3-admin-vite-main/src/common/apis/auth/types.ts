import type { ApiResponseData } from "@/types/api"

/** 登录请求参数 */
export interface LoginParams {
  username: string
  password: string
}

/** 登录响应数据 */
export interface LoginResponse {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
  user_id: number
  username: string
  role: string
}

/** 登录响应 */
export type LoginResponseData = ApiResponseData<LoginResponse>

/** 当前用户信息 */
export interface CurrentUser {
  id: number
  username: string
  role: string
  is_active: boolean
  last_login: string | null
}

/** 当前用户响应 */
export type CurrentUserResponseData = ApiResponseData<CurrentUser>

/** 刷新令牌请求参数 */
export interface RefreshTokenParams {
  refresh_token: string
}

/** 刷新令牌响应数据 */
export interface RefreshTokenResponse {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
}

export type RefreshTokenResponseData = ApiResponseData<RefreshTokenResponse>

/** 修改密码请求参数 */
export interface ChangePasswordParams {
  old_password: string
  new_password: string
}
