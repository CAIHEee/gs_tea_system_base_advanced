import type { ApiResponseData, PaginatedApiResponseData } from "@/types/api"

export interface Faq {
  id: string
  question: string
  answer: string
  source: string
  created_at?: string | null
}

export interface FaqListParams {
  page?: number
  page_size?: number
}

export type FaqListResponseData = PaginatedApiResponseData<Faq>

export interface FaqImportItem {
  question: string
  answer: string
}

export interface FaqImportParams {
  faqs: FaqImportItem[]
  description?: string
}

export interface FaqUpdateParams {
  question: string
  answer: string
  source?: string
  description?: string
}

export interface FaqImportResponse {
  version_id: number
  version: string
  imported_count: number
  total_count: number
  file_path: string | null
}

export type FaqImportResponseData = ApiResponseData<FaqImportResponse>

export interface FaqFromLogsParams {
  log_ids: number[]
  description?: string
}

export interface FaqFromLogsResponse {
  version_id: number
  version: string
  imported_count: number
  total_count: number
  skipped: number
}

export type FaqFromLogsResponseData = ApiResponseData<FaqFromLogsResponse>

export interface KnowledgeStatus {
  faq_count: number
  doc_count: number
  last_faq_update: string | null
  last_doc_update: string | null
}

export type KnowledgeStatusResponseData = ApiResponseData<KnowledgeStatus>

export interface Document {
  id: string
  content: string
  source: string
  created_at: string | null
}

export interface DocumentListParams {
  page?: number
  page_size?: number
}

export type DocumentListResponseData = PaginatedApiResponseData<Document>

export interface DocumentTextParams {
  text: string
  title?: string
  source?: string
  description?: string
}

export interface Version {
  id: number
  version: string
  type: "faq" | "document"
  file_path: string | null
  record_count: number
  operator_id: number
  description: string
  created_at: string
}

export interface VersionsParams {
  type?: "faq" | "document"
  page?: number
  page_size?: number
}

export type VersionsResponseData = PaginatedApiResponseData<Version>

export interface RebuildParams {
  type: "faq" | "document"
}

export interface RebuildResponse {
  version_id: number
  version: string
  message: string
}

export type RebuildResponseData = ApiResponseData<RebuildResponse>
