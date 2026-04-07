export type CurrentUserResponseData = ApiResponseData<{
  id: number
  username: string
  role: string
  is_active: boolean
  last_login: string | null
}>
