import type * as Monitor from "./types"
import { request } from "@/http/axios"

/** 获取监控指标 */
export function getMetricsApi() {
  return request<Monitor.MetricsResponseData>({
    url: "monitoring/metrics",
    method: "get"
  })
}

/** 获取告警列表 */
export function getAlertsApi() {
  return request<Monitor.AlertsResponseData>({
    url: "monitoring/alerts",
    method: "get"
  })
}

/** 获取健康检查状态 */
export function getHealthApi() {
  return request<Monitor.HealthResponseData>({
    url: "monitoring/health",
    method: "get"
  })
}
