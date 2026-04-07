import type * as Auth from "@@/apis/auth/types"
import { request } from "@/http/axios"

/** 获取当前登录用户详情 */
export function getCurrentUserApi() {
  return request<Auth.CurrentUserResponseData>({
    url: "auth/me",
    method: "get"
  })
}
