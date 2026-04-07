export interface ApiResponseData<T = any> {
  code: number
  message: string
  data: T
  timestamp?: string
}
