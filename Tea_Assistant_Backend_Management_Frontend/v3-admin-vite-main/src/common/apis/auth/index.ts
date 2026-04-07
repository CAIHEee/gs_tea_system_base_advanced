import type * as Auth from "./types"
import { request } from "@/http/axios"

/** 用户登录 */
export function loginApi(data: Auth.LoginParams) {
  return request<Auth.LoginResponseData>({
    url: "auth/login",
    method: "post",
    data
  })
}

/** 刷新令牌 */
export function refreshTokenApi(data: Auth.RefreshTokenParams) {
  return request<Auth.RefreshTokenResponseData>({
    url: "auth/refresh",
    method: "post",
    data
  })
}

/** 用户登出 */
export function logoutApi() {
  return request({
    url: "auth/logout",
    method: "post"
  })
}

/** 获取当前登录用户信息 */
export function getCurrentUserApi() {
  return request<Auth.CurrentUserResponseData>({
    url: "auth/me",
    method: "get"
  })
}

/** 修改密码 */
export function changePasswordApi(data: Auth.ChangePasswordParams) {
  return request({
    url: "auth/password",
    method: "put",
    data
  })
}
