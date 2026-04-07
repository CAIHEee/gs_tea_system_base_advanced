import type { ApiResponseData } from "@/types/api"

export interface WebUser {
  id: number
  username: string | null
  nickname: string | null
  avatar_url: string | null
  is_active: boolean
  last_login: string | null
  created_at: string
  updated_at?: string
  session_count: number
  message_count?: number
}

export interface WebUserListParams {
  page?: number
  page_size?: number
  keyword?: string
  is_active?: boolean
}

export interface WebUserListResponseData extends ApiResponseData<WebUser[]> {
  total: number
  page: number
  page_size: number
  total_pages: number
}

export type WebUserDetailResponseData = ApiResponseData<WebUser>

export interface WebUserCreateParams {
  username?: string | null
  nickname?: string | null
  password?: string | null
}

export interface WebUserUpdateParams {
  username?: string | null
  nickname?: string | null
  avatar_url?: string | null
  is_active?: boolean | null
}

export interface Statistics {
  total_users: number
  active_users: number
  total_sessions: number
  total_messages: number
  today_new_users: number
  today_new_sessions: number
}

export type StatisticsResponseData = ApiResponseData<Statistics>

export interface Session {
  id: number
  session_id: string
  user_id: number
  title: string
  summary?: string | null
  source?: string | null
  message_count: number
  turn_count?: number
  last_message_at?: string | null
  last_user_message?: string | null
  last_ai_message?: string | null
  is_archived: boolean
  created_at: string
  updated_at: string
}

export interface SessionListParams {
  page?: number
  page_size?: number
  include_archived?: boolean
}

export type SessionListResponseData = ApiResponseData<{
  list: Session[]
  total: number
  page: number
  page_size: number
  total_pages: number
}>

export interface SessionMessage {
  id: number
  session_id: string
  request_id?: string | null
  sender: string
  role: string
  message_index: number
  content: string
  content_type?: string | null
  strategy?: string | null
  sources: string[] | null
  response_time_ms?: number | null
  token_count?: number | null
  metadata?: Record<string, any> | null
  created_at: string
}

export type SessionDetailResponseData = ApiResponseData<{
  session: Session
  messages: SessionMessage[]
  total: number
  page: number
  page_size: number
}>
