import type * as WebUsers from "./types"
import { request } from "@/http/axios"

/** 获取 Web 用户列表 */
export function getWebUserListApi(params?: WebUsers.WebUserListParams) {
  return request<WebUsers.WebUserListResponseData>({
    url: "web-users",
    method: "get",
    params
  })
}

/** 创建 Web 用户 */
export function createWebUserApi(data: WebUsers.WebUserCreateParams) {
  return request({
    url: "web-users",
    method: "post",
    data
  })
}

/** 获取用户统计数据 */
export function getUserStatisticsApi() {
  return request<WebUsers.StatisticsResponseData>({
    url: "web-users/statistics",
    method: "get"
  })
}

/** 获取 Web 用户详情 */
export function getWebUserDetailApi(id: number) {
  return request<WebUsers.WebUserDetailResponseData>({
    url: `web-users/${id}`,
    method: "get"
  })
}

/** 更新 Web 用户 */
export function updateWebUserApi(id: number, data: WebUsers.WebUserUpdateParams) {
  return request({
    url: `web-users/${id}`,
    method: "put",
    data
  })
}

/** 删除 Web 用户 */
export function deleteWebUserApi(id: number) {
  return request({
    url: `web-users/${id}`,
    method: "delete"
  })
}

/** 获取用户会话列表 */
export function getUserSessionsApi(userId: number, params?: WebUsers.SessionListParams) {
  return request<WebUsers.SessionListResponseData>({
    url: `web-users/${userId}/sessions`,
    method: "get",
    params
  })
}

/** 获取会话详情 */
export function getSessionDetailApi(sessionId: string) {
  return request<WebUsers.SessionDetailResponseData>({
    url: `web-users/sessions/${sessionId}`,
    method: "get"
  })
}
