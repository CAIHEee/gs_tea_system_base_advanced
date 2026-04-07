import type * as ApiKey from "./types"
import { request } from "@/http/axios"

/** 获取 API Key 列表 */
export function getApiKeyListApi(params?: ApiKey.ApiKeyListParams) {
  return request<ApiKey.ApiKeyListResponseData>({
    url: "api-config",
    method: "get",
    params
  })
}

/** 获取 API Key 详情 */
export function getApiKeyDetailApi(id: number) {
  return request<ApiKey.ApiKeyDetailResponseData>({
    url: `api-config/${id}`,
    method: "get"
  })
}

/** 创建 API Key */
export function createApiKeyApi(data: ApiKey.ApiKeyCreateParams) {
  return request({
    url: "api-config",
    method: "post",
    data
  })
}

/** 更新 API Key */
export function updateApiKeyApi(id: number, data: ApiKey.ApiKeyUpdateParams) {
  return request({
    url: `api-config/${id}`,
    method: "put",
    data
  })
}

/** 删除 API Key */
export function deleteApiKeyApi(id: number) {
  return request({
    url: `api-config/${id}`,
    method: "delete"
  })
}

/** 测试 API Key */
export function testApiKeyApi(id: number, data?: ApiKey.ApiKeyTestParams) {
  return request<ApiKey.ApiKeyTestResponseData>({
    url: `api-config/${id}/test`,
    method: "post",
    data
  })
}
