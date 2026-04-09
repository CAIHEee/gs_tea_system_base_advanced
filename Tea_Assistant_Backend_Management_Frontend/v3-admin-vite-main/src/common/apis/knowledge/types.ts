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
  replace_all?: boolean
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
  faq_active_version?: string | null
  document_active_version?: string | null
  recent_builds?: {
    faq?: KnowledgeBuildTask[]
    document?: KnowledgeBuildTask[]
  }
}

export type KnowledgeStatusResponseData = ApiResponseData<KnowledgeStatus>

export interface KnowledgeBuildTask {
  task_id: string
  knowledge_type: "faq" | "document"
  operation: string
  description?: string | null
  status: "queued" | "building" | "activating" | "completed" | "failed"
  created_at: string
  started_at?: string | null
  completed_at?: string | null
  error?: string | null
  reused?: boolean
  reused_reason?: string
}

export interface KnowledgeBuildListResponse {
  items: KnowledgeBuildTask[]
}

export type KnowledgeBuildListResponseData = ApiResponseData<KnowledgeBuildListResponse>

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
  replace_all?: boolean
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

export interface KnowledgeExportItem {
  id: string
  source?: string | null
  created_at?: string | null
  question?: string | null
  answer?: string | null
  content?: string | null
  metadata?: Record<string, unknown> | null
}

export interface KnowledgeExportResponse {
  type: "faq" | "document"
  exported_at: string
  total_count: number
  items: KnowledgeExportItem[]
}

export type KnowledgeExportResponseData = ApiResponseData<KnowledgeExportResponse>
