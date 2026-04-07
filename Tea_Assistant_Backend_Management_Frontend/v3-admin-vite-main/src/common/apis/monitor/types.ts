import type { ApiResponseData } from "@/types/api"

export interface MetricValue {
  name: string
  type: string
  tags: Record<string, string>
  value: number
  count: number
  sum: number
  min: number
  max: number
  last_updated?: string
}

export interface Alert {
  rule?: string
  level: "info" | "warning" | "error" | "critical"
  message: string
  metric_value?: number
  threshold?: number
  value?: number
  timestamp?: string
}

export interface MetricsSummary {
  metrics_count: number
  metrics: Record<string, MetricValue>
  active_alerts_count: number
  active_alerts: Alert[]
}

export interface Metrics extends MetricsSummary {
  requests_total?: number
  avg_latency_ms?: number
}

export type MetricsResponseData = ApiResponseData<Metrics>

export interface AlertsResponse {
  count: number
  alerts: Alert[]
}

export type AlertsResponseData = ApiResponseData<AlertsResponse>

export interface Health {
  admin_backend: "ok" | "error"
  rag_service: "ok" | "degraded" | "error" | "unknown"
}

export type HealthResponseData = ApiResponseData<Health>

export interface ResourceUsage {
  cpu_percent: number
  memory_percent: number
  disk_percent: number
}

export interface Service {
  name: string
  status: "running" | "stopped" | "error"
  uptime: number
  port?: number
  last_check?: string
}
