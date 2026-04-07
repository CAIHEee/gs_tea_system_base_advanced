import type * as User from "./types"
import { request } from "@/http/axios"

/** 获取用户列表 */
export function getUserListApi(params?: User.UserListParams) {
  return request<User.UserListResponseData>({
    url: "users",
    method: "get",
    params
  })
}

/** 获取用户详情 */
export function getUserDetailApi(id: number) {
  return request<User.UserDetailResponseData>({
    url: `users/${id}`,
    method: "get"
  })
}

/** 创建用户 */
export function createUserApi(data: User.UserCreateParams) {
  return request({
    url: "users",
    method: "post",
    data
  })
}

/** 更新用户 */
export function updateUserApi(id: number, data: User.UserUpdateParams) {
  return request({
    url: `users/${id}`,
    method: "put",
    data
  })
}

/** 删除用户 */
export function deleteUserApi(id: number) {
  return request({
    url: `users/${id}`,
    method: "delete"
  })
}
