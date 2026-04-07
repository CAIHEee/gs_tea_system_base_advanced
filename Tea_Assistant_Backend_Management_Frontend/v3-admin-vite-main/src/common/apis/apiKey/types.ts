import type { ApiResponseData } from "@/types/api"

/** API Key 提供商 */
export type ApiKeyProvider = "tongyi" | "siliconflow"

/** API Key 信息 */
export interface ApiKey {
  id: number
  name: string
  provider: ApiKeyProvider
  is_active: boolean
  created_at: string
  updated_at: string
}

/** API Key 列表请求参数 */
export interface ApiKeyListParams {
  page?: number
  page_size?: number
  provider?: ApiKeyProvider
  is_active?: boolean
}

/** API Key 列表响应 */
export type ApiKeyListResponseData = ApiResponseData<ApiKey[]> & {
  total: number
  page: number
  page_size: number
  total_pages: number
}

/** API Key 详情响应 */
export type ApiKeyDetailResponseData = ApiResponseData<ApiKey>

/** 创建 API Key 请求参数 */
export interface ApiKeyCreateParams {
  name: string
  provider: ApiKeyProvider
  api_key: string
}

/** 更新 API Key 请求参数 */
export interface ApiKeyUpdateParams {
  name?: string
  api_key?: string
  is_active?: boolean
}

/** API Key 测试请求参数 */
export interface ApiKeyTestParams {
  test_query?: string
}

/** API Key 测试响应 */
export interface ApiKeyTestResponse {
  success: boolean
  message: string
  response_time_ms: number
}

export type ApiKeyTestResponseData = ApiResponseData<ApiKeyTestResponse>

/** API Key 提供商选项 */
export const API_KEY_PROVIDERS: { label: string; value: ApiKeyProvider }[] = [
  { label: "通义千问", value: "tongyi" },
  { label: "SiliconFlow", value: "siliconflow" }
]
