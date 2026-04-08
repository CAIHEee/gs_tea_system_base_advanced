export interface ApiResponseData<T = any> {
  code: number
  message: string
  data: T
  request_id?: string
  timestamp?: string
}

export interface PaginatedApiResponseData<T = any> extends ApiResponseData<T[]> {
  total: number
  page: number
  page_size: number
  total_pages: number
}
