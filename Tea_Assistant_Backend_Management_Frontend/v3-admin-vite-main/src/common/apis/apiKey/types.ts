import type { ApiResponseData, PaginatedApiResponseData } from "@/types/api"

export type ApiKeyProvider = "tongyi" | "siliconflow"

export interface ApiKey {
  id: number
  name: string
  provider: ApiKeyProvider
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface ApiKeyListParams {
  page?: number
  page_size?: number
  provider?: ApiKeyProvider
  is_active?: boolean
}

export type ApiKeyListResponseData = PaginatedApiResponseData<ApiKey>

export type ApiKeyDetailResponseData = ApiResponseData<ApiKey>

export interface ApiKeyCreateParams {
  name: string
  provider: ApiKeyProvider
  api_key: string
}

export interface ApiKeyUpdateParams {
  name?: string
  api_key?: string
  is_active?: boolean
}

export interface ApiKeyTestParams {
  test_query?: string
}

export interface ApiKeyTestResponse {
  success: boolean
  message: string
  response_time_ms: number
}

export type ApiKeyTestResponseData = ApiResponseData<ApiKeyTestResponse>

export const API_KEY_PROVIDERS: { label: string; value: ApiKeyProvider }[] = [
  { label: "通义千问", value: "tongyi" },
  { label: "SiliconFlow", value: "siliconflow" }
]
