export interface LoginRequestData {
  /** admin 或 editor */
  username: string
  /** 密码 */
  password: string
}

export type CaptchaResponseData = ApiResponseData<string>

export interface LoginResponse {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
  user_id: number
  username: string
  role: string
}

export type LoginResponseData = ApiResponseData<LoginResponse>
