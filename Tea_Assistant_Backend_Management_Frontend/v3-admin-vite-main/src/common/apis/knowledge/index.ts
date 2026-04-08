import type * as Knowledge from "./types"
import { request } from "@/http/axios"

/** 获取知识库状态 */
export function getKnowledgeStatusApi() {
  return request<Knowledge.KnowledgeStatusResponseData>({
    url: "knowledge/status",
    method: "get"
  })
}

/** 获取 FAQ 列表 */
export function getFaqListApi(params?: Knowledge.FaqListParams) {
  return request<Knowledge.FaqListResponseData>({
    url: "knowledge/faq",
    method: "get",
    params
  })
}

/** 批量导入 FAQ */
export function importFaqApi(data: Knowledge.FaqImportParams) {
  return request<Knowledge.FaqImportResponseData>({
    url: "knowledge/faq",
    method: "post",
    data
  })
}

/** 更新 FAQ */
export function updateFaqApi(id: string, data: Knowledge.FaqUpdateParams) {
  return request<Knowledge.FaqImportResponseData>({
    url: `knowledge/faq/${id}`,
    method: "put",
    data
  })
}

/** 上传 FAQ 文件 */
export function uploadFaqFileApi(file: File, description?: string) {
  const formData = new FormData()
  formData.append("file", file)
  if (description) {
    formData.append("description", description)
  }
  return request<Knowledge.FaqImportResponseData>({
    url: "knowledge/faq/upload",
    method: "post",
    data: formData,
    timeout: 120000,
    headers: {
      "Content-Type": "multipart/form-data"
    }
  })
}

/** 从日志导入 FAQ */
export function importFaqFromLogsApi(data: Knowledge.FaqFromLogsParams) {
  return request<Knowledge.FaqFromLogsResponseData>({
    url: "knowledge/faq/from-logs",
    method: "post",
    data
  })
}

/** 删除 FAQ */
export function deleteFaqApi(id: string) {
  return request({
    url: `knowledge/faq/${id}`,
    method: "delete"
  })
}

/** 删除文档切片 */
export function deleteDocumentApi(id: string) {
  return request({
    url: `knowledge/documents/${id}`,
    method: "delete"
  })
}

/** 获取文档列表 */
export function getDocumentListApi(params?: Knowledge.DocumentListParams) {
  return request<Knowledge.DocumentListResponseData>({
    url: "knowledge/documents",
    method: "get",
    params
  })
}

/** 上传单个文档 */
export function uploadDocumentApi(file: File, description?: string) {
  const formData = new FormData()
  formData.append("file", file)
  if (description) {
    formData.append("description", description)
  }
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

/** 批量上传文档 */
export function batchUploadDocumentsApi(files: File[], description?: string) {
  const formData = new FormData()
  files.forEach(file => {
    formData.append("files", file)
  })
  if (description) {
    formData.append("description", description)
  }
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

/** 文本导入文档 */
export function importDocumentTextApi(data: Knowledge.DocumentTextParams) {
  return request<Knowledge.FaqImportResponseData>({
    url: "knowledge/documents/text",
    method: "post",
    data
  })
}

/** 获取版本历史 */
export function getVersionsApi(params?: Knowledge.VersionsParams) {
  return request<Knowledge.VersionsResponseData>({
    url: "knowledge/versions",
    method: "get",
    params
  })
}

/** 重建向量库 */
export function rebuildVectorDbApi(data: Knowledge.RebuildParams) {
  return request<Knowledge.RebuildResponseData>({
    url: "knowledge/rebuild",
    method: "post",
    data
  })
}
