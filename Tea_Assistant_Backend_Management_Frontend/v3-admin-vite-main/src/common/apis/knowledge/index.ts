import type * as Knowledge from "./types"
import { request } from "@/http/axios"

export function getKnowledgeStatusApi() {
  return request<Knowledge.KnowledgeStatusResponseData>({
    url: "knowledge/status",
    method: "get"
  })
}

export function getKnowledgeBuildsApi(params?: Knowledge.VersionsParams & { type?: "faq" | "document", limit?: number }) {
  return request<Knowledge.KnowledgeBuildListResponseData>({
    url: "knowledge/builds",
    method: "get",
    params
  })
}

export function getFaqListApi(params?: Knowledge.FaqListParams) {
  return request<Knowledge.FaqListResponseData>({
    url: "knowledge/faq",
    method: "get",
    params
  })
}

export function importFaqApi(data: Knowledge.FaqImportParams) {
  return request<Knowledge.FaqImportResponseData>({
    url: "knowledge/faq",
    method: "post",
    data,
    timeout: 180000,
  })
}

export function updateFaqApi(id: string, data: Knowledge.FaqUpdateParams) {
  return request<Knowledge.FaqImportResponseData>({
    url: `knowledge/faq/${id}`,
    method: "put",
    data,
    timeout: 180000,
  })
}

export function uploadFaqFileApi(file: File, description?: string, replaceAll = false) {
  const formData = new FormData()
  formData.append("file", file)
  if (description) {
    formData.append("description", description)
  }
  formData.append("replace_all", String(replaceAll))
  return request<Knowledge.FaqImportResponseData>({
    url: "knowledge/faq/upload",
    method: "post",
    data: formData,
    timeout: 300000,
    headers: {
      "Content-Type": "multipart/form-data"
    }
  })
}

export function exportFaqApi() {
  return request<Knowledge.KnowledgeExportResponseData>({
    url: "knowledge/faq/export",
    method: "get"
  })
}

export function importFaqFromLogsApi(data: Knowledge.FaqFromLogsParams) {
  return request<Knowledge.FaqFromLogsResponseData>({
    url: "knowledge/faq/from-logs",
    method: "post",
    data
  })
}

export function deleteFaqApi(id: string) {
  return request({
    url: `knowledge/faq/${id}`,
    method: "delete",
    timeout: 180000,
  })
}

export function deleteDocumentApi(id: string) {
  return request({
    url: `knowledge/documents/${id}`,
    method: "delete",
    timeout: 180000,
  })
}

export function deleteDocumentBySourceApi(source: string) {
  return request({
    url: "knowledge/documents/by-source",
    method: "delete",
    params: { source },
    timeout: 360000,
  })
}

export function getDocumentListApi(params?: Knowledge.DocumentListParams) {
  return request<Knowledge.DocumentListResponseData>({
    url: "knowledge/documents",
    method: "get",
    params
  })
}

export function exportDocumentsApi() {
  return request<Knowledge.KnowledgeExportResponseData>({
    url: "knowledge/documents/export",
    method: "get"
  })
}

export function uploadDocumentApi(file: File, description?: string, replaceAll = false) {
  const formData = new FormData()
  formData.append("file", file)
  if (description) {
    formData.append("description", description)
  }
  formData.append("replace_all", String(replaceAll))
  return request<Knowledge.FaqImportResponseData>({
    url: "knowledge/documents/upload",
    method: "post",
    data: formData,
    timeout: 120000,
    headers: {
      "Content-Type": "multipart/form-data"
    }
  })
}

export function batchUploadDocumentsApi(files: File[], description?: string, replaceAll = false) {
  const formData = new FormData()
  files.forEach(file => {
    formData.append("files", file)
  })
  if (description) {
    formData.append("description", description)
  }
  formData.append("replace_all", String(replaceAll))
  return request<Knowledge.FaqImportResponseData>({
    url: "knowledge/documents/batch-upload",
    method: "post",
    data: formData,
    timeout: 180000,
    headers: {
      "Content-Type": "multipart/form-data"
    }
  })
}

export function importDocumentTextApi(data: Knowledge.DocumentTextParams) {
  return request<Knowledge.FaqImportResponseData>({
    url: "knowledge/documents/text",
    method: "post",
    data
  })
}

export function getVersionsApi(params?: Knowledge.VersionsParams) {
  return request<Knowledge.VersionsResponseData>({
    url: "knowledge/versions",
    method: "get",
    params
  })
}

export function rebuildVectorDbApi(data: Knowledge.RebuildParams) {
  return request<Knowledge.RebuildResponseData>({
    url: "knowledge/rebuild",
    method: "post",
    data
  })
}
